// The admin page (PYTHON_PORT.md, "Admin mode"): zones, rooms and Areas, read and changed through /api/v1/admin, with
// forms drawn by json-editor from each kind's schema. No build step: a module the browser runs as it is.
//
// The account's tokens are kept in the tab (sessionStorage), the access token refreshed when it runs out. Everything
// the game sends is put in the page as text, never as HTML.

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
  const [form, rooms, areas] = await Promise.all([
    documentForm("zones", number),
    json("GET", `/admin/rooms?zone=${number}&limit=100000`),
    json("GET", `/admin/areas?zone=${number}`),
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
    h("h1", {}, `Zone ${number}: ${form.document.name}`),
    form.element,
    h("h2", {}, `Rooms (${rooms.length})`),
    h("div", { class: "actions" }, h("button", { type: "button", onclick: () => newRoom(number) }, "New room")),
    h("table", {}, h("thead", {}, h("tr", {},
      h("th", {}, "Number"), h("th", {}, "Name"), h("th", {}, "Sector"), h("th", {}, "Exits"))), h("tbody", {}, roomRows)),
    h("h2", {}, `Areas (${areas.length})`),
    h("div", { class: "actions" }, h("button", { type: "button", onclick: () => newArea(number) }, "New Area")),
    areaRows.length ? h("ul", {}, areaRows) : h("p", { class: "muted" }, "None."),
    ...(await historySection("zone", String(number), route)),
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

// The form of a zone's, room's or Area's document, with its Save (and Delete) buttons.
async function documentForm(kind, number, { deletable = false, afterDelete = "#/" } = {}) {
  const [schema, read] = await Promise.all([schemaOf(kind), call("GET", `/admin/${kind}/${number}`)]);
  let etag = read.headers.get("ETag");
  const document = await read.json();
  const holder = h("div", { class: "form" });
  const editor = new window.JSONEditor(holder, {
    schema,
    startval: document,
    theme: "html",
    disable_edit_json: true,
    disable_properties: true,
    disable_array_delete_all_rows: true,
    disable_array_delete_last_row: true,
    prompt_before_delete: false,
    show_errors: "interaction",
  });
  const save = async () => {
    const errors = editor.validate();
    if (errors.length) {
      say(`Not saved: ${errors.map((e) => `${e.path}: ${e.message}`).join("; ")}`, "bad");
      return;
    }
    await trying(async () => {
      const r = await call("PUT", `/admin/${kind}/${number}`, { body: editor.getValue(), etag });
      etag = r.headers.get("ETag");
      editor.setValue(await r.json());
      say("Saved.");
    });
  };
  const remove = async () => {
    if (!confirm(`Delete ${kind.slice(0, -1)} ${number}? (It can be undone from the history.)`)) return;
    await trying(async () => {
      await call("DELETE", `/admin/${kind}/${number}`, { etag });
      say(`Deleted ${kind.slice(0, -1)} ${number}.`);
      location.hash = afterDelete;
    });
  };
  const element = h("section", {},
    holder,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "primary", onclick: save }, "Save"),
      h("button", { type: "button", onclick: route }, "Reload"),
      deletable ? h("button", { type: "button", class: "danger", onclick: remove }, "Delete") : null));
  return { element, document, editor };
}

async function roomView(number) {
  const form = await documentForm("rooms", number, { deletable: true });
  const zone = form.document.zone;
  return [
    h("p", {}, h("a", { href: `#/zone/${zone}` }, `← Zone ${zone}`)),
    h("h1", {}, `Room ${number}: ${form.document.name}`),
    form.element,
    ...(await historySection("room", `#R${number}`, route)),
  ];
}

async function areaView(number) {
  const form = await documentForm("areas", number, { deletable: true });
  const zone = form.document.zone;
  return [
    zone == null ? null : h("p", {}, h("a", { href: `#/zone/${zone}` }, `← Zone ${zone}`)),
    h("h1", {}, `Area ${number}: ${form.document.name}`),
    form.element,
    ...(await historySection("area", `#A${number}`, route)),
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
  const views = { zone: zoneView, room: roomView, area: areaView, history: historyView };
  const chosen = views[what] ?? zonesView;
  return trying(async () => {
    const made = await chosen(number === undefined ? undefined : Number(number));
    if (mine === routed) show(...made);
  });
}

window.addEventListener("hashchange", () => {
  say("");
  route();
});
route();
