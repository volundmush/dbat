// The admin page (PYTHON_PORT.md, "Admin mode"): zones, rooms, Areas, Structures and Vehicles and their prototypes,
// read and changed through /api/v1/admin, with forms drawn by json-editor from each kind's schema. No build step: a module the browser runs as it is.
//
// The account's tokens are kept in the tab (sessionStorage), the access token refreshed when it runs out. Everything
// the game sends is put in the page as text, never as HTML.

import { AreaMap } from "./map.js";

const API = "/api/v1";
const TOKENS = "dbat.admin.tokens";

// ---- talking to the API ----

class Problem extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

let tokens = JSON.parse(sessionStorage.getItem(TOKENS) || "null");

function keepTokens(pair) {
  tokens = pair;
  if (pair) sessionStorage.setItem(TOKENS, JSON.stringify(pair));
  else sessionStorage.removeItem(TOKENS);
}

async function refresh() {
  if (!tokens) return false;
  const r = await fetch(`${API}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: tokens.refresh_token }),
  });
  if (!r.ok) return false;
  keepTokens(await r.json());
  return true;
}

// A request; its Response, or a Problem as the API explained it.
async function call(method, path, { body, etag } = {}) {
  for (let attempt = 0; ; attempt++) {
    const headers = { Accept: "application/json" };
    if (tokens) headers.Authorization = `Bearer ${tokens.access_token}`;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (etag) headers["If-Match"] = etag;
    const r = await fetch(API + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    if (r.status === 401 && attempt === 0 && (await refresh())) continue;
    if (r.ok) return r;
    const said = await r.json().catch(() => ({ error: "http", message: r.statusText }));
    if (r.status === 401) keepTokens(null);
    throw new Problem(r.status, said.error, said.message);
  }
}

async function json(method, path, options) {
  const r = await call(method, path, options);
  return r.status === 204 ? null : r.json();
}

const schemas = {};

async function schemaOf(kind) {
  schemas[kind] ??= await json("GET", `/admin/${kind}/schema`);
  return schemas[kind];
}

// ---- the page ----

const view = document.getElementById("view");
const notice = document.getElementById("notice");
let me = null;

// An element, with attributes (on* as listeners) and children (strings as text).
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === false || value == null) continue;
    if (name.startsWith("on")) el.addEventListener(name.slice(2), value);
    else el.setAttribute(name, value === true ? "" : value);
  }
  el.append(...children.flat().filter((c) => c != null && c !== false));
  return el;
}

function say(text, kind = "good") {
  notice.textContent = text;
  notice.className = kind;
  notice.hidden = !text;
}

function show(...children) {
  view.replaceChildren(...children);
}

function when(seconds) {
  return new Date(seconds * 1000).toLocaleString();
}

function problemText(e) {
  if (!(e instanceof Problem)) return String(e);
  if (e.code === "changed") return `${e.message} (Someone else saved it since you opened it.)`;
  return e.message;
}

// Runs work, saying what went wrong if it does. (A view's work returns what it shows.)
async function trying(work) {
  try {
    return await work();
  } catch (e) {
    if (e instanceof Problem && e.status === 401) return route();
    say(problemText(e), "bad");
    return undefined;
  }
}

// ---- signing in ----

function signInView(message) {
  document.getElementById("nav").hidden = true;
  const name = h("input", { type: "text", name: "name", autocomplete: "username", required: true });
  const password = h("input", { type: "password", name: "password", autocomplete: "current-password", required: true });
  const form = h(
    "form",
    { class: "login" },
    h("label", {}, "Account", name),
    h("label", {}, "Password", password),
    h("button", { type: "submit", class: "primary" }, "Sign in"),
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      keepTokens(await json("POST", "/auth/login", { body: { name: name.value, password: password.value } }));
      say("");
      route();
    } catch (e) {
      say(problemText(e), "bad");
    }
  });
  show(h("h1", {}, "Sign in"), message ? h("p", {}, message) : null, form);
  name.focus();
}

async function signOut() {
  if (tokens) await fetch(`${API}/auth/logout`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: tokens.refresh_token }),
  }).catch(() => {});
  keepTokens(null);
  me = null;
  location.hash = "#/";
  route();
}

document.getElementById("sign-out").addEventListener("click", signOut);

// ---- the history ----

// What a change changed: the fields whose values differ.
function changedFields(before, after) {
  if (!before || !after) return "";
  const keys = new Set([...Object.keys(before), ...Object.keys(after)]);
  return [...keys].filter((k) => JSON.stringify(before[k]) !== JSON.stringify(after[k])).join(", ");
}

function historyList(changes, then) {
  if (!changes.length) return h("p", { class: "muted" }, "No changes yet.");
  return h(
    "ul",
    { class: "history" },
    changes.map((c) =>
      h(
        "li",
        {},
        `${when(c.time)} — ${c.account} — ${c.action} ${c.kind} ${c.key} `,
        h("span", { class: "what" }, changedFields(c.before, c.after)),
        " ",
        c.kind === "account" ? null : h("button", {
          type: "button",
          onclick: () => trying(async () => {
            await json("POST", `/admin/history/${c.id}/undo`);
            say(`Undone: ${c.action} of ${c.kind} ${c.key}.`);
            then();
          }),
        }, "Undo"),
      ),
    ),
  );
}

async function historySection(kind, key, then) {
  const changes = await json("GET", `/admin/history?${new URLSearchParams({ kind, key, limit: 50 })}`);
  return [h("h2", {}, "History"), historyList(changes, then)];
}

async function historyView() {
  const changes = await json("GET", "/admin/history?limit=200");
  return [h("h1", {}, "History"), historyList(changes, route)];
}

// ---- zones ----

function editableMark(editable) {
  return editable ? "yes" : h("span", { class: "muted" }, "no");
}

async function zonesView() {
  const zones = await json("GET", "/admin/zones");
  const body = h("tbody");
  const search = h("input", { type: "search", placeholder: "Search by name or number", class: "search" });
  const fill = () => {
    const q = search.value.trim().toLowerCase();
    body.replaceChildren(...zones
      .filter((z) => !q || z.name.toLowerCase().includes(q) || String(z.number) === q)
      .map((z) => h("tr", {},
        h("td", { class: "number" }, h("a", { href: `#/zone/${z.number}` }, String(z.number))),
        h("td", {}, h("a", { href: `#/zone/${z.number}` }, z.name)),
        h("td", {}, z.builders),
        h("td", { class: "number" }, String(z.rooms)),
        h("td", { class: "number" }, String(z.areas)),
        h("td", {}, editableMark(z.editable)))));
  };
  search.addEventListener("input", fill);
  fill();
  const making = me.level.level >= 6 ? h("button", { type: "button", onclick: newZone }, "New zone") : null;
  setTimeout(() => search.focus());
  return [
    h("h1", {}, "Zones"),
    h("div", { class: "actions" }, search, making),
    h("table", {}, h("thead", {}, h("tr", {},
      h("th", {}, "Number"), h("th", {}, "Name"), h("th", {}, "Builders"), h("th", {}, "Rooms"), h("th", {}, "Areas"),
      h("th", {}, "You may edit"))), body),
  ];
}

async function newZone() {
  const number = Number(prompt("The new zone's number:"));
  if (!Number.isInteger(number) || number < 0) return;
  const lowest = Number(prompt("Its lowest number (rooms, mobs, objects…):", String(number * 100)));
  const highest = Number(prompt("Its highest number:", String(number * 100 + 99)));
  if (!Number.isInteger(lowest) || !Number.isInteger(highest)) return;
  await trying(async () => {
    await json("POST", "/admin/zones", { body: {
      format: 1, number, name: "New Zone", builders: "None", lowest, highest, lifespan: 30, reset_mode: 2,
    } });
    say(`Zone ${number} made.`);
    location.hash = `#/zone/${number}`;
  });
}

function exitsText(exits) {
  return Object.entries(exits).map(([way, to]) => `${way} → ${to}`).join(", ");
}

async function zoneView(number) {
  const [doc, rooms, areas, history] = await Promise.all([
    load("zones", number),
    json("GET", `/admin/rooms?zone=${number}&limit=100000`),
    json("GET", `/admin/areas?zone=${number}`),
    liveHistory("zone", String(number)),
  ]);
  const roomRows = rooms.map((r) => h("tr", {},
    h("td", { class: "number" }, h("a", { href: `#/room/${r.number}` }, String(r.number))),
    h("td", {}, h("a", { href: `#/room/${r.number}` }, r.name)),
    h("td", {}, r.sector),
    h("td", {}, exitsText(r.exits))));
  const areaRows = areas.map((a) => h("li", {},
    h("a", { href: `#/area/${a.number}` }, `#A${a.number} ${a.name}`),
    h("span", { class: "muted" }, ` — ${a.shapes} shapes, ${a.overrides} overrides`)));
  return [
    h("h1", {}, `Zone ${number}: ${doc.value.name}`),
    await documentForm(doc, { onSaved: history.refresh }),
    h("h2", {}, `Rooms (${rooms.length})`),
    h("div", { class: "actions" }, h("button", { type: "button", onclick: () => newRoom(number) }, "New room")),
    h("table", {}, h("thead", {}, h("tr", {},
      h("th", {}, "Number"), h("th", {}, "Name"), h("th", {}, "Sector"), h("th", {}, "Exits"))), h("tbody", {}, roomRows)),
    h("h2", {}, `Areas (${areas.length})`),
    h("div", { class: "actions" }, h("button", { type: "button", onclick: () => newArea(number) }, "New Area")),
    areaRows.length ? h("ul", {}, areaRows) : h("p", { class: "muted" }, "None."),
    history.element,
  ];
}

async function newRoom(zone) {
  const number = Number(prompt("The new room's number:"));
  if (!Number.isInteger(number) || number < 0) return;
  await trying(async () => {
    await json("POST", "/admin/rooms", { body: {
      number, zone, name: "An unfinished room", description: "You are in an unfinished room.\n", sector: "inside",
    } });
    say(`Room ${number} made.`);
    location.hash = `#/room/${number}`;
  });
}

async function newArea(zone) {
  await trying(async () => {
    const made = await json("POST", "/admin/areas", { body: { format: 1, number: 0, name: "A new Area", zone } });
    say(`Area ${made.number} made.`);
    location.hash = `#/area/${made.number}`;
  });
}

// ---- one document: its form, saving, deleting ----

// A zone's, room's or Area's document as last read or saved, with its ETag.
async function load(kind, number) {
  const r = await call("GET", `/admin/${kind}/${number}`);
  return { kind, number, etag: r.headers.get("ETag"), value: await r.json() };
}

// Saves a document's new value (if it hasn't changed since it was read: If-Match), keeping what the game made of it.
async function put(doc, value) {
  const r = await call("PUT", `/admin/${doc.kind}/${doc.number}`, { body: value, etag: doc.etag });
  doc.etag = r.headers.get("ETag");
  doc.value = await r.json();
}

function without(value, omit) {
  return Object.fromEntries(Object.entries(value).filter(([k]) => !omit.includes(k)));
}

function makeEditor(holder, schema, startval, root = "root") {
  return new window.JSONEditor(holder, {
    schema,
    startval,
    form_name_root: root,
    theme: "html",
    disable_edit_json: true,
    disable_properties: true,
    disable_array_delete_all_rows: true,
    disable_array_delete_last_row: true,
    prompt_before_delete: false,
    show_errors: "interaction",
  });
}

// The form of a document, with its Save (and Delete) buttons. The fields in `omit` aren't in the form, and are saved as
// they are in `doc` (an Area's overrides, changed from its map); `onSaved` is called after each save.
async function documentForm(doc, { deletable = false, afterDelete = "#/", omit = [], onSaved, warning = "" } = {}) {
  const schema = structuredClone(await schemaOf(doc.kind));
  for (const name of omit) delete schema.properties[name];
  if (schema.required) schema.required = schema.required.filter((name) => !omit.includes(name));
  const holder = h("div", { class: "form" });
  const editor = makeEditor(holder, schema, without(doc.value, omit));
  const singular = doc.kind.slice(0, -1);
  // (The form marks what its schema doesn't allow, but the game decides: it lets be what a thing already has, a
  // description longer than redit allows, say, so as not to refuse a thing as it was loaded.)
  const save = async () => {
    await trying(async () => {
      const kept = Object.fromEntries(omit.filter((name) => name in doc.value).map((name) => [name, doc.value[name]]));
      await put(doc, { ...editor.getValue(), ...kept });
      editor.setValue(without(doc.value, omit));
      say("Saved.");
      onSaved?.();
    });
  };
  const remove = async () => {
    if (!confirm(`Delete ${singular} ${doc.number}? ${warning || "(It can be undone from the history.)"}`)) return;
    await trying(async () => {
      await call("DELETE", `/admin/${doc.kind}/${doc.number}`, { etag: doc.etag });
      say(`Deleted ${singular} ${doc.number}.`);
      location.hash = afterDelete;
    });
  };
  return h("section", {},
    holder,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "primary", onclick: save }, "Save"),
      h("button", { type: "button", onclick: route }, "Reload"),
      deletable ? h("button", { type: "button", class: "danger", onclick: remove }, "Delete") : null));
}

// The history of one document, shown again after each save.
async function liveHistory(kind, key) {
  const holder = h("div", {});
  const fill = async () => holder.replaceChildren(...(await historySection(kind, key, route)));
  await fill();
  return { element: holder, refresh: () => trying(fill) };
}

async function roomView(number) {
  const doc = await load("rooms", number);
  const history = await liveHistory("room", `#R${number}`);
  const zone = doc.value.zone;
  return [
    h("p", {}, h("a", { href: `#/zone/${zone}` }, `← Zone ${zone}`)),
    h("h1", {}, `Room ${number}: ${doc.value.name}`),
    await documentForm(doc, { deletable: true, afterDelete: `#/zone/${zone}`, onSaved: history.refresh }),
    h("div", { class: "actions" }, h("button", { type: "button", class: "copy", onclick: () => copyRoom(doc) },
      "Copy to a new room")),
    history.element,
  ];
}

// A new room like this one (as saved), with another number: redit's "Copy Room", which it has turned off. Not its
// resets: the copy would load its mobs and objects a second time.
async function copyRoom(doc) {
  const number = Number(prompt(`Copy room ${doc.number} to the number:`));
  if (!Number.isInteger(number) || number < 0) return;
  await trying(async () => {
    await json("POST", "/admin/rooms", { body: { ...doc.value, number, resets: [] } });
    say(`Room ${doc.number} copied to ${number} (without its resets).`);
    location.hash = `#/room/${number}`;
  });
}

// ---- an Area or a prototype: its form, its map, and the override of the tile picked on it ----

// What differs between the kinds that have a map.
const LAYOUTS = {
  areas: { title: "Area", history: "area", key: (n) => `#A${n}`, omit: ["overrides", "old_rooms"], whole: "the Area" },
  structure_prototypes: {
    title: "Structure prototype", history: "prototype", key: (n) => `#SP${n}`, omit: ["overrides"], whole: "the prototype",
  },
  vehicle_prototypes: {
    title: "Vehicle prototype", history: "prototype", key: (n) => `#VP${n}`, omit: ["overrides"], whole: "the prototype",
  },
};

async function areaView(number) {
  return layoutView("areas", number);
}

async function layoutView(kind, number) {
  const about = LAYOUTS[kind];
  const [doc, schema] = await Promise.all([load(kind, number), schemaOf(kind)]);
  const history = await liveHistory(about.history, about.key(number));
  const sectorChoice = schema.definitions.ShapeFile.properties.sector;
  const sectorTitles = Object.fromEntries(sectorChoice.enum.map((name, i) => [name, sectorChoice.options.enum_titles[i]]));
  const tile = h("section", { class: "tile" }, h("p", { class: "muted" }, "Click a tile to see its override, or make one."));
  const map = new AreaMap({ sectorTitles, onPick: (x, y, z) => pick([x, y, z]) });
  const saved = () => {
    map.setDocument(doc.value);
    history.refresh();
  };
  // The override at a tile: its form, or a button to make one.
  const pick = (at) => {
    const index = doc.value.overrides.findIndex((o) => o.at.every((v, i) => v === at[i]));
    const heading = h("h3", {}, `Tile ${at.join(", ")}: ${map.describe(...at)}`);
    if (index < 0) {
      tile.replaceChildren(heading, h("p", {}, `No override: it is as its Shape or ${about.whole} makes it.`),
        h("div", { class: "actions" }, h("button", { type: "button", onclick: () => overrideForm(at, heading, null) },
          "Make an override here")));
      return;
    }
    overrideForm(at, heading, doc.value.overrides[index]);
  };
  const overrideForm = (at, heading, override) => {
    const holder = h("div", { class: "form" });
    const of = structuredClone(schema.definitions.OverrideFile);
    of.properties.at.options = { hidden: true }; // (the heading says where)
    const editor = makeEditor(holder, { ...of, definitions: schema.definitions }, override ?? { at }, "override");
    const same = (o) => o.at.every((v, i) => v === at[i]);
    const change = (overrides, done) => trying(async () => {
      await put(doc, { ...doc.value, overrides });
      say(done);
      saved();
      pick(at);
    });
    const save = () => {
      const others = doc.value.overrides.filter((o) => !same(o));
      change([...others, { ...editor.getValue(), at }], `Saved the override at ${at.join(", ")}.`);
    };
    const remove = () => change(doc.value.overrides.filter((o) => !same(o)), `Removed the override at ${at.join(", ")}.`);
    tile.replaceChildren(heading, holder, h("div", { class: "actions" },
      h("button", { type: "button", class: "primary", onclick: save }, override ? "Save override" : "Make it"),
      override ? h("button", { type: "button", class: "danger", onclick: remove }, "Remove override")
        : h("button", { type: "button", onclick: () => pick(at) }, "Cancel")));
  };
  map.setDocument(doc.value);
  const zone = doc.value.zone;
  const back = kind !== "areas" ? "#/prototypes" : zone == null ? "#/" : `#/zone/${zone}`;
  return [
    kind !== "areas" ? h("p", {}, h("a", { href: back }, "← Prototypes"))
      : zone == null ? null : h("p", {}, h("a", { href: back }, `← Zone ${zone}`)),
    h("h1", {}, `${about.title} ${number}: ${doc.value.name}`),
    h("h2", {}, "Map"),
    h("div", { class: "map-and-tile" }, map.element, tile),
    h("h2", {}, `The ${about.title.toLowerCase()}`),
    await documentForm(doc, { deletable: true, afterDelete: back, omit: about.omit, onSaved: saved }),
    history.element,
  ];
}

// ---- prototypes ----

async function prototypesView() {
  const [structures, vehicles] = await Promise.all([
    json("GET", "/admin/structure_prototypes"),
    json("GET", "/admin/vehicle_prototypes"),
  ]);
  const section = (kind, title, list) => [
    h("h2", {}, `${title}s (${list.length})`),
    me.edits_prototypes ? h("div", { class: "actions" },
      h("button", { type: "button", onclick: () => newPrototype(kind, title) }, `New ${title.toLowerCase()}`)) : null,
    list.length ? h("ul", {}, list.map((p) => h("li", {},
      h("a", { href: `#/${kind.slice(0, -1)}/${p.number}` }, `${p.number}: ${p.name}`),
      h("span", { class: "muted" }, ` — ${p.keywords || "no keywords"}; ${p.shapes} shapes, ${p.overrides} overrides`))))
      : h("p", { class: "muted" }, "None."),
  ];
  return [
    h("h1", {}, "Prototypes"),
    h("p", {}, "What Structures and Vehicles are made from: each shares its prototype's tiles."),
    ...section("structure_prototypes", "Structure prototype", structures),
    ...section("vehicle_prototypes", "Vehicle prototype", vehicles),
  ];
}

// A new prototype: one tile, where it is entered (a Vehicle's controls there too).
async function newPrototype(kind, title) {
  await trying(async () => {
    const body = {
      format: 1, number: 0, name: `A new ${title.toLowerCase()}`, keywords: "new",
      shapes: [{ kind: "box", sector: "inside", name: "Inside" }],
    };
    if (kind === "vehicle_prototypes") body.controls = [0, 0, 0];
    const made = await json("POST", `/admin/${kind}`, { body });
    say(`${title} ${made.number} made.`);
    location.hash = `#/${kind.slice(0, -1)}/${made.number}`;
  });
}

// ---- Structures and Vehicles ----

async function structuresView() {
  const [structures, vehicles] = await Promise.all([json("GET", "/admin/structures"), json("GET", "/admin/vehicles")]);
  const section = (kind, title, list) => [
    h("h2", {}, `${title}s (${list.length})`),
    me.edits_prototypes ? h("div", { class: "actions" },
      h("button", { type: "button", onclick: () => newStructure(kind, title) }, `New ${title.toLowerCase()}`)) : null,
    list.length ? h("ul", {}, list.map((s) => h("li", {},
      h("a", { href: `#/${kind.slice(0, -1)}/${s.number}` }, `${s.number}: ${s.short}`),
      h("span", { class: "muted" },
        ` — prototype ${s.prototype}${s.special ? " (special)" : ""}, at ${s.standing}, owned by ${s.owner || "nobody"}`))))
      : h("p", { class: "muted" }, "None."),
  ];
  return [
    h("h1", {}, "Structures and Vehicles"),
    h("p", {}, "Houses and ships: each stands in a place, is entered by its hatch, and lets in, locked, only its owner "
      + "and those authorized."),
    ...section("structures", "Structure", structures),
    ...section("vehicles", "Vehicle", vehicles),
  ];
}

// A new one: of which prototype, and where it stands. (Its owner and the rest are set in its form.)
async function newStructure(kind, title) {
  const prototype = Number(prompt(`Make a ${title.toLowerCase()} of the prototype numbered:`));
  if (!Number.isInteger(prototype) || prototype <= 0) return;
  const where = prompt('Standing where (a room\'s number, or a place such as "#A2:1:0:0")?', "300");
  if (!where) return;
  const standing = /^\d+$/.test(where.trim()) ? Number(where.trim()) : where.trim();
  await trying(async () => {
    const made = await json("POST", `/admin/${kind}`, { body: { number: 0, prototype, standing } });
    say(`${title} ${made.number} made.`);
    location.hash = `#/${kind.slice(0, -1)}/${made.number}`;
  });
}

async function structureView(kind, number) {
  const doc = await load(kind, number);
  const letter = kind === "vehicles" ? "V" : "S";
  const title = kind === "vehicles" ? "Vehicle" : "Structure";
  const history = await liveHistory(kind.slice(0, -1), `#${letter}${number}`);
  return [
    h("p", {}, h("a", { href: "#/structures" }, "← Structures and Vehicles")),
    h("h1", {}, `${title} ${number} (#${letter}${number})`),
    h("p", { class: "muted" }, "What lies inside it isn't shown here."),
    await documentForm(doc, {
      deletable: me.edits_prototypes, afterDelete: "#/structures", onSaved: history.refresh,
      warning: "Whoever is inside comes out where it stood, and what lies inside is gone: an undo makes it again empty.",
    }),
    history.element,
  ];
}

// ---- finding the way ----

let routed = 0; // the routes begun: a view is shown only if no other was begun while it was being made

async function route() {
  const mine = ++routed;
  if (!tokens) return signInView();
  try {
    me ??= await json("GET", "/admin/me");
  } catch (e) {
    me = null;
    if (e instanceof Problem && e.code === "not_staff") {
      keepTokens(null);
      return signInView("That account isn't staff: the admin page is for staff only.");
    }
    if (!tokens) return signInView();
    say(problemText(e), "bad");
    return undefined;
  }
  document.getElementById("nav").hidden = false;
  document.getElementById("who").textContent = `${me.name} (${me.level.name})`;
  const [, what, number] = location.hash.match(/^#\/(\w+)?\/?(\d+)?/) || [];
  const views = {
    zone: zoneView,
    room: roomView,
    area: areaView,
    prototypes: prototypesView,
    structure_prototype: (n) => layoutView("structure_prototypes", n),
    vehicle_prototype: (n) => layoutView("vehicle_prototypes", n),
    structures: structuresView,
    structure: (n) => structureView("structures", n),
    vehicle: (n) => structureView("vehicles", n),
    history: historyView,
  };
  const chosen = views[what] ?? zonesView;
  return trying(async () => {
    const made = await chosen(number === undefined ? undefined : Number(number));
    if (mine === routed) show(...made);
  });
}

window.addEventListener("hashchange", async () => {
  say("");
  await route();
  window.scrollTo(0, 0); // (a new page starts at its top)
});
route();
