// The places: zones, rooms, Areas, the prototypes of Structures and Vehicles, and Structures and Vehicles.

import { addViews, goTo, h, json, say, schemaOf, session, trying } from "./core.js";
import { documentForm, editableMark, liveHistory, load, makeEditor, put } from "./forms.js";
import { AreaMap } from "./map.js";

// ---- zones ----

// The zones as a tree: each under the zone it is in (one whose parent is missing, at the top), in number order.
function zoneTree(zones) {
  const byNumber = new Map(zones.map((z) => [z.number, z]));
  const children = new Map();
  const roots = [];
  for (const z of zones) {
    if (z.parent != null && byNumber.has(z.parent) && z.parent !== z.number) {
      if (!children.has(z.parent)) children.set(z.parent, []);
      children.get(z.parent).push(z);
    } else roots.push(z);
  }
  return { byNumber, children, roots };
}

// The zone and the zones it is in, from the top (a loop, which saving refuses, ends it).
function ancestry(tree, number) {
  const out = [];
  const seen = new Set();
  for (let z = tree.byNumber.get(number); z && !seen.has(z.number); z = tree.byNumber.get(z.parent)) {
    seen.add(z.number);
    out.unshift(z);
  }
  return out;
}

function zoneLabel(z) {
  return [h("a", { href: `#/zone/${z.number}` }, z.name),
    z.planet != null ? h("span", { class: "badge" }, `planet ${z.planet}`) : null];
}

const closed = new Set(); // the zones whose zones are folded away, while the panel is open

async function zonesView() {
  const zones = await json("GET", "/admin/zones");
  const tree = zoneTree(zones);
  const body = h("tbody");
  const search = h("input", { type: "search", placeholder: "Search by name or number", class: "search" });
  const fill = () => {
    const q = search.value.trim().toLowerCase();
    // Searching shows each zone found with the zones it is in, unfolded.
    const shown = q ? new Set(zones
      .filter((z) => z.name.toLowerCase().includes(q) || String(z.number) === q)
      .flatMap((z) => ancestry(tree, z.number).map((a) => a.number))) : null;
    const rows = [];
    const seen = new Set();
    const walk = (z, depth) => {
      if (seen.has(z.number) || (shown && !shown.has(z.number))) return;
      seen.add(z.number);
      const inside = tree.children.get(z.number) ?? [];
      const folded = !shown && closed.has(z.number);
      const fold = inside.length ? h("button", {
        type: "button", class: "fold", title: folded ? "Show the zones in it" : "Hide the zones in it",
        onclick: () => { if (folded) closed.delete(z.number); else closed.add(z.number); fill(); },
      }, folded ? "▸" : "▾") : h("span", { class: "fold" });
      rows.push(h("tr", {},
        h("td", { class: "number" }, h("a", { href: `#/zone/${z.number}` }, String(z.number))),
        h("td", { style: `padding-left: ${depth * 1.4 + 0.3}rem` }, fold, zoneLabel(z),
          inside.length ? h("span", { class: "muted" }, ` (${inside.length})`) : null),
        h("td", {}, z.numbers),
        h("td", {}, z.builders),
        h("td", { class: "number" }, String(z.rooms)),
        h("td", { class: "number" }, String(z.areas)),
        h("td", {}, editableMark(z.editable))));
      if (!folded) for (const c of inside) walk(c, depth + 1);
    };
    for (const z of tree.roots) walk(z, 0);
    body.replaceChildren(...rows);
  };
  search.addEventListener("input", fill);
  fill();
  const making = session.me.level.level >= 6 ? h("button", { type: "button", onclick: () => newZone() }, "New zone") : null;
  setTimeout(() => search.focus());
  return [
    h("h1", {}, "Zones"),
    h("div", { class: "actions" }, search, making),
    h("table", {}, h("thead", {}, h("tr", {},
      h("th", {}, "Number"), h("th", {}, "Name"), h("th", {}, "Numbers"), h("th", {}, "Builders"), h("th", {}, "Rooms"),
      h("th", {}, "Areas"), h("th", {}, "You may edit"))), body),
  ];
}

// A new zone; inside parent, if given. Its numbers may be left empty, for a zone that only holds others.
async function newZone(parent = null) {
  const number = Number(prompt(parent == null ? "The new zone's number:" : `The number of the new zone in zone ${parent}:`));
  if (!Number.isInteger(number) || number < 0) return;
  const low = prompt("Its lowest number (rooms, mobs, objects…), or nothing for a zone that only holds others:",
    parent == null ? String(number * 100) : "");
  if (low === null) return;
  let lowest = null;
  let highest = null;
  if (low.trim() !== "") {
    const high = prompt("Its highest number:", String(Number(low) + 99));
    if (high === null) return;
    lowest = Number(low);
    highest = Number(high);
    if (!Number.isInteger(lowest) || !Number.isInteger(highest)) return;
  }
  await trying(async () => {
    await json("POST", "/admin/zones", { body: {
      format: 1, number, name: "New Zone", builders: "None", lowest, highest, lifespan: 30, reset_mode: 2, parent,
    } });
    goTo(`#/zone/${number}`, `Zone ${number} made.`);
  });
}

function exitsText(exits) {
  return Object.entries(exits).map(([way, to]) => `${way} → ${to}`).join(", ");
}

async function zoneView(number) {
  const [doc, rooms, areas, history, zones] = await Promise.all([
    load("zones", number),
    json("GET", `/admin/rooms?zone=${number}&limit=100000`),
    json("GET", `/admin/areas?zone=${number}`),
    liveHistory("zone", String(number)),
    json("GET", "/admin/zones"),
  ]);
  const tree = zoneTree(zones);
  const above = ancestry(tree, number).slice(0, -1);
  const inside = tree.children.get(number) ?? [];
  const roomRows = rooms.map((r) => h("tr", {},
    h("td", { class: "number" }, h("a", { href: `#/room/${r.number}` }, String(r.number))),
    h("td", {}, h("a", { href: `#/room/${r.number}` }, r.name)),
    h("td", {}, r.sector),
    h("td", {}, exitsText(r.exits))));
  const areaRows = areas.map((a) => h("li", {},
    h("a", { href: `#/area/${a.number}` }, `#A${a.number} ${a.name}`),
    h("span", { class: "muted" }, ` — ${a.shapes} shapes, ${a.overrides} overrides`)));
  return [
    h("p", {}, h("a", { href: "#/" }, "Zones"),
      above.flatMap((z) => [" › ", h("a", { href: `#/zone/${z.number}` }, `${z.number} ${z.name}`)])),
    h("h1", {}, `Zone ${number}: ${doc.value.name}`),
    await documentForm(doc, { onSaved: history.refresh }),
    h("h2", {}, `Zones in it (${inside.length})`),
    session.me.level.level >= 6
      ? h("div", { class: "actions" }, h("button", { type: "button", onclick: () => newZone(number) }, "New zone in it"))
      : null,
    inside.length
      ? h("ul", {}, inside.map((z) => h("li", {}, `${z.number} `, zoneLabel(z),
        h("span", { class: "muted" }, ` — ${z.rooms} rooms, numbers ${z.numbers}`))))
      : h("p", { class: "muted" }, "None."),
    h("p", {}, "Its ", h("a", { href: `#/mobs/${number}` }, "mobs"), ", ",
      h("a", { href: `#/objects/${number}` }, "objects"), ", ", h("a", { href: `#/shops/${number}` }, "shops"), ", ",
      h("a", { href: `#/guilds/${number}` }, "guilds"), ", ", h("a", { href: `#/triggers/${number}` }, "triggers"),
      " and ", h("a", { href: `#/houses/${number}` }, "houses"), "."),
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
    goTo(`#/room/${number}`, `Room ${number} made.`);
  });
}

async function newArea(zone) {
  await trying(async () => {
    const made = await json("POST", "/admin/areas", { body: { format: 1, number: 0, name: "A new Area", zone } });
    goTo(`#/area/${made.number}`, `Area ${made.number} made.`);
  });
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
    goTo(`#/room/${number}`, `Room ${doc.number} copied to ${number} (without its resets).`);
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
    // (an Area's overrides have resets too: the list's own model, whichever it is)
    const model = schema.properties.overrides.items.$ref.split("/").pop();
    const of = structuredClone(schema.definitions[model]);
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
    session.me.edits_prototypes ? h("div", { class: "actions" },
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
    goTo(`#/${kind.slice(0, -1)}/${made.number}`, `${title} ${made.number} made.`);
  });
}

// ---- Structures and Vehicles ----

async function structuresView() {
  const [structures, vehicles] = await Promise.all([json("GET", "/admin/structures"), json("GET", "/admin/vehicles")]);
  const section = (kind, title, list) => [
    h("h2", {}, `${title}s (${list.length})`),
    session.me.edits_prototypes ? h("div", { class: "actions" },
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
    goTo(`#/${kind.slice(0, -1)}/${made.number}`, `${title} ${made.number} made.`);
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
      deletable: session.me.edits_prototypes, afterDelete: "#/structures", onSaved: history.refresh,
      warning: "Whoever is inside comes out where it stood, and what lies inside is gone: an undo makes it again empty.",
    }),
    history.element,
  ];
}

addViews({
  "": zonesView,
  zone: (key) => zoneView(Number(key)),
  room: (key) => roomView(Number(key)),
  area: (key) => areaView(Number(key)),
  prototypes: prototypesView,
  structure_prototype: (key) => layoutView("structure_prototypes", Number(key)),
  vehicle_prototype: (key) => layoutView("vehicle_prototypes", Number(key)),
  structures: structuresView,
  structure: (key) => structureView("structures", Number(key)),
  vehicle: (key) => structureView("vehicles", Number(key)),
});
