// The zone studio's page (dbat/migrate/zones_studio.py serves it, and its API, /api/*): the world's rooms laid out by
// their exits beside the new zones' tree, to lay out the zones by hand. Every change is an edit of the layout's file
// (migrate/layout_edit.py), sent to the server, which answers with where everything now goes; the picking (clicks, a
// box, a flood, the Select panel) happens here, on the world the page loaded.

import { AreaMap, COLOURS } from "../admin/map.js";
import { RoomsMap } from "../admin/rooms_map.js";

const key = new URLSearchParams(location.hash.slice(1)).get("k") ?? "";
const STEP = {
  north: [0, 1, 0], east: [1, 0, 0], south: [0, -1, 0], west: [-1, 0, 0], up: [0, 0, 1], down: [0, 0, -1],
  northwest: [-1, 1, 0], northeast: [1, 1, 0], southeast: [1, -1, 0], southwest: [-1, -1, 0],
};
const BACK = {
  north: "south", south: "north", east: "west", west: "east", up: "down", down: "up",
  northwest: "southeast", southeast: "northwest", northeast: "southwest", southwest: "northeast",
};
const HOW = { hand: "#d63cc9", place: "#2e8b57", connection: "#2a6fdb", leftover: "#9a9a9a" };

class Refused extends Error {
  constructor(problems) {
    super(problems.join("; "));
    this.problems = problems;
  }
}

async function api(method, path, body) {
  const r = await fetch(`/api${path}`, {
    method,
    headers: { "x-studio-key": key, ...(body ? { "content-type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (r.status === 403) throw new Refused(["The key is wrong: open the address the studio printed, with its #k=…"]);
  const answer = await r.json();
  if (r.status === 422) throw new Refused(answer.problems ?? [JSON.stringify(answer.detail)]);
  if (!r.ok) throw new Refused([`${r.status}: ${JSON.stringify(answer)}`]);
  return answer;
}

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

const $ = (id) => document.getElementById(id);
const many = (n, what) => `${n} ${what}${n === 1 ? "" : "s"}`;

function say(text, kind = "good") {
  const notice = $("notice");
  notice.textContent = text;
  notice.className = kind;
  notice.hidden = !text;
}

// Runs work, saying what went wrong if it did.
async function trying(work) {
  try {
    return await work();
  } catch (e) {
    say(e instanceof Refused ? e.problems.join(" · ") : String(e), "bad");
    return undefined;
  }
}

// "700-712, 720" from numbers; numbers from "700-712, 720".
function runs(numbers) {
  const sorted = [...new Set(numbers)].sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < sorted.length;) {
    let j = i;
    while (j + 1 < sorted.length && sorted[j + 1] === sorted[j] + 1) j++;
    out.push(i === j ? `${sorted[i]}` : `${sorted[i]}-${sorted[j]}`);
    i = j + 1;
  }
  return out.join(", ");
}

function numbersOf(text) {
  const out = [];
  for (const part of text.split(/[,\s]+/).filter(Boolean)) {
    const m = part.match(/^(\d+)(?:-(\d+))?$/);
    if (!m) throw new Refused([`${part}: not a number or a run a-b`]);
    const [a, b] = [Number(m[1]), Number(m[2] ?? m[1])];
    for (let n = Math.min(a, b); n <= Math.max(a, b); n++) out.push(n);
  }
  return out;
}

// A colour of its own for each thing (a zone, a place): the golden angle round the hue circle.
function hue(n, saturation = 55, lightness = 55) {
  return `hsl(${(n * 137.508) % 360} ${saturation}% ${lightness}%)`;
}

function hashed(text) {
  let n = 0;
  for (const c of text) n = (n * 31 + c.charCodeAt(0)) | 0;
  return Math.abs(n);
}

// ---- the page's state ----

const S = {
  world: null, // the rooms, old zones, places, Areas, planets (GET /api/world)
  rooms: new Map(), // number: room
  state: null, // where everything goes, the tree, problems, report, file (GET /api/state, and every change's answer)
  zones: new Map(), // the tree's zones by number
  picked: new Set(),
  room: null, // the room clicked last
  zone: null, // the zone picked in the tree
  scope: "",
  laid: new Map(), // scope: its layout (a new zone's is asked again after each change)
  colourBy: "new",
  folded: new Set(),
};

function zoneOf(n) {
  return S.state.zone_of[n];
}

function zoneName(number) {
  const z = S.zones.get(number);
  return z ? `${number} ${z.name}` : String(number);
}

function oldName(number) {
  const z = S.world.old_zones.find((o) => o.number === number);
  return z ? `${number} ${z.name}` : String(number);
}

// ---- the map ----

function paint(r) {
  const room = S.rooms.get(r.number);
  switch (S.colourBy) {
    case "old": return hue(room.old, 50, 55);
    case "sector": return COLOURS[room.sector] ?? "#808080";
    case "place": return room.place ? hue(hashed(room.place), 60, 55) : "#777";
    case "how": return HOW[S.state.how[r.number]] ?? "#777";
    default: {
      const zone = zoneOf(r.number);
      const z = S.zones.get(zone);
      if (z?.leftover) return S.zone === zone ? "#ddd" : "#8a8a8a";
      if (S.zone == null || S.zone === zone) return hue(zone, 60, 55);
      return hue(zone, 20, 40); // (another zone than the one picked: dimmer)
    }
  }
}

const map = new RoomsMap({
  width: 1100,
  height: 720,
  paint,
  isPicked: (r) => S.picked.has(r.number),
  outlines: [],
  describe: (r) => {
    const room = S.rooms.get(r.number);
    return `${r.number} ${room.name} · old ${oldName(room.old)} · now ${zoneName(zoneOf(r.number))}`
      + ` (${S.state.how[r.number]})`;
  },
  onPick: (n, e) => {
    if (e?.shiftKey) {
      if (S.picked.has(n)) S.picked.delete(n);
      else S.picked.add(n);
    } else {
      S.picked = new Set([n]);
    }
    S.room = n;
    showRoom(n);
    picksChanged();
  },
  onBox: (rooms) => {
    for (const r of rooms) S.picked.add(r.number);
    picksChanged();
  },
});

function setOutlines() {
  const outlines = [];
  if ($("outline-old").checked) outlines.push({ of: (r) => S.rooms.get(r.number).old, colour: "#000" });
  if ($("outline-new").checked) outlines.push({ of: (r) => zoneOf(r.number), colour: "#fff" });
  map.outlines = outlines;
  map.draw();
}

// The rooms of the scope laid out as RoomsMap has a layout: each room with where it is, and each exit with how it fits.
function asLayout(laid) {
  const rooms = [];
  const at = new Map();
  for (const [n, where] of Object.entries(laid.at)) {
    const room = S.rooms.get(Number(n));
    rooms.push({ number: room.n, name: room.name, sector: room.sector, at: where, piece: 0 });
    at.set(room.n, where);
  }
  rooms.sort((a, b) => a.number - b.number);
  const exits = [];
  for (const r of rooms) {
    for (const [way, [to]] of Object.entries(S.rooms.get(r.number).exits)) {
      if (typeof to !== "number" || !at.has(to)) {
        exits.push({ room: r.number, way, to: typeof to === "number" ? `#R${to}` : String(to), fit: "out" });
        continue;
      }
      const d = STEP[way];
      const [a, b] = [at.get(r.number), at.get(to)];
      const next = d && a[0] + d[0] === b[0] && a[1] + d[1] === b[1] && a[2] + d[2] === b[2];
      const back = S.rooms.get(to).exits[BACK[way]]?.[0] === r.number;
      exits.push({
        room: r.number, way, to: `#R${to}`,
        fit: !d ? "unplaced" : !next ? "disagrees" : back ? "fits" : "one_way",
      });
    }
  }
  return { rooms, exits };
}

async function showScope({ keepView = false } = {}) {
  const scope = S.scope;
  if (!scope) return;
  let laid = S.laid.get(scope);
  if (!laid) {
    laid = await trying(() => api("GET", `/laid?scope=${encodeURIComponent(scope)}`));
    if (!laid) return;
    if (!scope.startsWith("new:")) S.laid.set(scope, laid);
  }
  const layout = asLayout(laid);
  map.setLayout(layout, { keepView });
  $("scope-count").textContent = `${many(layout.rooms.length, "room")} in ${many(laid.pieces, "piece")}`;
}

function scopeChanged() {
  const kind = $("scope").value;
  const what = $("scope-what");
  what.hidden = !["old", "place"].includes(kind);
  if (kind === "new") {
    if (S.zone == null) {
      say("Pick a zone in the tree first.", "bad");
      return;
    }
    S.scope = `new:${S.zone}`;
  } else if (kind === "old" || kind === "place") {
    if (!what.value.trim()) return;
    S.scope = `${kind}:${what.value.trim()}`;
  } else {
    S.scope = kind;
  }
  showScope();
}

// ---- picking ----

function picksChanged() {
  const onMap = [...S.picked].filter((n) => map.byNumber?.has(n)).length;
  $("picked").textContent = S.picked.size
    ? `${many(S.picked.size, "room")} picked${onMap !== S.picked.size ? ` (${onMap} on this map)` : ""}: `
      + runs([...S.picked]).slice(0, 120)
    : "No rooms picked.";
  map.draw();
}

function combine(found) {
  const mode = $("pick-mode").value;
  if (mode === "replace") S.picked = new Set(found);
  else if (mode === "add") for (const n of found) S.picked.add(n);
  else for (const n of found) S.picked.delete(n);
  picksChanged();
}

// The rooms reached from the room clicked through its exits, stopping as the boxes say.
function flood() {
  const start = S.room;
  if (start == null) return say("Click the room to flood from first.", "bad");
  const [doors, others, planet, oneWay] = ["flood-doors", "flood-zones", "flood-planet", "flood-oneway"]
    .map((id) => $(id).checked);
  const first = S.rooms.get(start);
  const seen = new Set([start]);
  const queue = [start];
  while (queue.length) {
    const n = queue.shift();
    for (const [way, [to, door]] of Object.entries(S.rooms.get(n).exits)) {
      const there = S.rooms.get(to);
      if (typeof to !== "number" || !there || seen.has(to)) continue;
      if (doors && door) continue;
      if (others && zoneOf(to) !== zoneOf(start)) continue;
      if (planet && there.planet !== first.planet) continue;
      if (oneWay && there.exits[BACK[way]]?.[0] !== n) continue;
      seen.add(to);
      queue.push(to);
    }
  }
  combine(seen);
  say(`The flood from ${start} reached ${many(seen.size, "room")}.`);
}

function select() {
  const kind = $("select-kind").value;
  const value = $("select-value").value.trim();
  const rooms = [...S.rooms.values()];
  let found = [];
  switch (kind) {
    case "place": {
      const place = S.world.places[value.toLowerCase()];
      if (!place) return say(`No room is of place "${value}".`, "bad");
      found = place.groups.flat();
      break;
    }
    case "group": {
      const room = S.rooms.get(S.room);
      if (!room?.place) return say("Click a room of the place first.", "bad");
      found = S.world.places[room.place].groups.find((g) => g.includes(room.n));
      break;
    }
    case "old": found = rooms.filter((r) => String(r.old) === value).map((r) => r.n); break;
    case "numbers": found = numbersOf(value).filter((n) => S.rooms.has(n)); break;
    case "sector": found = rooms.filter((r) => r.sector === value.toLowerCase()).map((r) => r.n); break;
    case "flag": found = rooms.filter((r) => r.flags.includes(value.toLowerCase())).map((r) => r.n); break;
    case "zone": found = rooms.filter((r) => String(zoneOf(r.n)) === value).map((r) => r.n); break;
    default: return undefined;
  }
  if ($("select-scope").checked && map.byNumber) found = found.filter((n) => map.byNumber.has(n));
  combine(found);
  return say(`${many(found.length, "room")} found.`);
}

// ---- changing the layout ----

async function change(edits, done) {
  const state = await trying(() => api("POST", "/edit", { edits }));
  if (!state) return false;
  stateChanged(state);
  if (done) say(done);
  return true;
}

async function step(what) {
  const state = await trying(() => api("POST", `/${what}`));
  if (state) stateChanged(state);
}

function stateChanged(state) {
  S.state = state;
  S.zones = new Map(state.zones.map((z) => [z.number, z]));
  if (S.zone != null && !S.zones.has(S.zone)) S.zone = null;
  $("unsaved").hidden = !state.unsaved;
  $("undo").disabled = !state.undo;
  $("redo").disabled = !state.redo;
  drawTree();
  drawGiveTo();
  drawProblems();
  $("report").textContent = state.report;
  $("file-text").textContent = state.text;
  if (S.scope.startsWith("new:")) showScope({ keepView: true });
  else map.draw();
  if (S.room != null) showRoom(S.room, { open: false }); // (redrawn where they are, the tab shown left as it is)
  showZone({ open: false });
}

function give() {
  const to = Number($("give-to").value);
  if (!S.picked.size) return say("Pick some rooms first.", "bad");
  return change([{ do: "give", rooms: [...S.picked], to }], `${many(S.picked.size, "room")} given to ${zoneName(to)}.`);
}

// The next number free after a zone's (by tens in a zone, by thousands at the top).
function freeNumber(parent) {
  const taken = new Set(S.state.zones.filter((z) => !z.leftover).map((z) => z.number));
  let n = parent == null ? 1000 : parent + 10;
  const by = parent == null ? 1000 : 10;
  while (taken.has(n)) n += by;
  return n;
}

function zoneChoices(selected, { top = true, leftovers = false } = {}) {
  const options = top ? [h("option", { value: "" }, "(at the top)")] : [];
  for (const z of S.state.zones) {
    if (z.leftover && !leftovers) continue;
    options.push(h("option", { value: z.number, selected: z.number === selected }, `${z.number} ${z.name}`));
  }
  return options;
}

// A dialog with fields; resolves to their values, or null if cancelled.
function ask(title, fields, { ok = "OK", note = null } = {}) {
  return new Promise((resolve) => {
    const inputs = fields.map((f) => {
      const input = f.choices
        ? h("select", { name: f.name }, f.choices)
        : h("input", {
          name: f.name, type: f.type ?? "text", value: f.value ?? "", checked: f.type === "checkbox" && f.value,
        });
      return [f, input];
    });
    const dialog = h("dialog", { class: "ask" },
      h("form", { method: "dialog" },
        h("h3", {}, title),
        note ? h("p", { class: "muted" }, note) : null,
        inputs.map(([f, input]) => h("label", {}, h("span", {}, f.label), input)),
        h("div", { class: "actions" },
          h("button", { type: "submit", value: "ok", class: "primary" }, ok),
          h("button", { type: "submit", value: "cancel" }, "Cancel"))));
    dialog.addEventListener("close", () => {
      dialog.remove();
      if (dialog.returnValue !== "ok") return resolve(null);
      const out = {};
      for (const [f, input] of inputs) {
        if (f.type === "checkbox") out[f.name] = input.checked;
        else if (f.type === "number") out[f.name] = input.value === "" ? null : Number(input.value);
        else out[f.name] = input.value;
      }
      return resolve(out);
    });
    document.body.append(dialog);
    dialog.showModal();
  });
}

async function newZone({ rooms = [], name = "", parent = S.zone, number = null } = {}) {
  const top = parent != null && S.zones.get(parent)?.leftover ? null : parent;
  const got = await ask(rooms.length ? `A new zone of the ${many(rooms.length, "room")} picked` : "A new zone", [
    { name: "name", label: "Name", value: name },
    { name: "number", label: "Number", type: "number", value: number ?? freeNumber(top) },
    { name: "parent", label: "In", choices: zoneChoices(top) },
  ], { ok: "Make it" });
  if (!got) return;
  const made = await change([{
    do: "new", number: got.number, name: got.name.trim() || `Zone ${got.number}`,
    parent: got.parent === "" ? null : Number(got.parent), rooms,
  }], `Zone ${got.number} made.`);
  if (made) pickZone(got.number);
}

const SETTINGS = [
  ["name", "Name", "text"], ["planet", "Planet (a key: earth, vegeta…)", "text"],
  ["numbers", "Numbers for new rooms (a-b)", "text"], ["lifespan", "Lifespan (minutes)", "number"],
  ["reset_mode", "Reset mode", "number"], ["builders", "Builders", "text"], ["flags", "Flags (with commas)", "text"],
  ["gravity", "Gravity", "number"], ["min_level", "Lowest level", "number"], ["max_level", "Highest level", "number"],
  ["connected", "Grows by connection", "checkbox"],
];

async function settings() {
  const z = S.zones.get(S.zone);
  if (!z) return say("Pick a zone in the tree first.", "bad");
  const now = z.settings;
  const shown = (name) => {
    const v = now[name];
    if (name === "numbers") return v ? v.join("-") : "";
    if (name === "flags") return v ? v.join(", ") : "";
    return v ?? "";
  };
  const got = await ask(`Zone ${z.number}'s settings`, SETTINGS.map(([name, label, type]) => ({
    name, label, type, value: type === "checkbox" ? Boolean(now[name]) : shown(name),
  })), { ok: "Save", note: "An empty one is taken out: the zone takes it from the old zones its rooms came from." });
  if (!got) return undefined;
  const values = {};
  for (const [name, , type] of SETTINGS) {
    let v = got[name];
    if (type === "text") v = v.trim() || null;
    if (name === "numbers" && v) {
      const m = v.match(/^(\d+)\s*-\s*(\d+)$/);
      if (!m) return say("The numbers are a run: 1100-1199.", "bad");
      v = [Number(m[1]), Number(m[2])];
    }
    if (name === "flags" && v) v = v.split(",").map((f) => f.trim()).filter(Boolean);
    if (name === "name" && !v) continue;
    values[name] = v;
  }
  return change([...kept(z.number), { do: "set", zone: z.number, values }], `Zone ${z.number} saved.`);
}

async function renumber() {
  const z = S.zones.get(S.zone);
  if (!z) return say("Pick a zone in the tree first.", "bad");
  const got = await ask(`Zone ${z.number}: a new number`, [{ name: "number", label: "Number", type: "number",
    value: z.number }]);
  if (!got || got.number === z.number) return undefined;
  const done = await change([...kept(z.number), { do: "renumber", zone: z.number, number: got.number }],
    `Zone ${z.number} is ${got.number}.`);
  if (done) pickZone(got.number);
  return undefined;
}

async function remove() {
  const z = S.zones.get(S.zone);
  if (!z) return say("Pick a zone in the tree first.", "bad");
  if (z.leftover) {
    return say(`Zone ${z.number} isn't in the layout to delete: it holds what no zone takes. Give its rooms to a zone `
      + "(Pick its rooms, then Give) and it goes.", "bad");
  }
  const got = await ask(`Delete zone ${z.number} ${z.name}?`, [{
    name: "rooms", label: "Its rooms, places and Areas",
    choices: [
      z.parent != null ? h("option", { value: "parent" }, `go to ${zoneName(z.parent)}, the zone it is in`) : null,
      h("option", { value: "free" }, "are placed by connection and the leftovers"),
    ],
  }], { ok: "Delete", note: "The zones in it go up a level, to where it was." });
  if (!got) return undefined;
  return change([{ do: "delete", zone: z.number, rooms: got.rooms }], `Zone ${z.number} deleted.`);
}

// A leftover zone made a zone of the layout, with its rooms (by number: they are no place's the layout names).
async function keep() {
  const z = S.zones.get(S.zone);
  if (!z?.leftover) return say("Pick a leftover zone (grey) in the tree first.", "bad");
  const rooms = Object.entries(S.state.zone_of).filter(([, zn]) => zn === z.number).map(([n]) => Number(n));
  return newZone({ rooms, name: z.name.replace(/^Unsorted: /, ""), parent: z.parent, number: z.number });
}

async function dropMissing(numbers) {
  return change([{ do: "drop", rooms: numbers }], `${many(numbers.length, "room")} taken out of the layout.`);
}

// ---- the tree ----

function drawTree() {
  const children = new Map();
  for (const z of S.state.zones) {
    const parent = S.zones.has(z.parent) ? z.parent : null;
    if (!children.has(parent)) children.set(parent, []);
    children.get(parent).push(z);
  }
  const item = (z) => {
    const inner = children.get(z.number) ?? [];
    const folded = S.folded.has(z.number);
    const label = h("div", {
      class: `zone${z.leftover ? " leftover" : ""}${S.zone === z.number ? " picked" : ""}`,
      draggable: "true", "data-zone": z.number, title: "Click: what it holds; double-click: show it on the map",
      onclick: () => pickZone(S.zone === z.number ? null : z.number),
      ondblclick: () => { pickZone(z.number); showZoneOnMap(); },
      ondragstart: (e) => {
        e.dataTransfer.setData("text/plain", `zone:${z.number}`);
        e.dataTransfer.effectAllowed = "move";
      },
      ondragover: (e) => {
        e.preventDefault();
        e.currentTarget.classList.add("drop-here");
      },
      ondragleave: (e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.classList.remove("drop-here");
      },
      ondrop: (e) => {
        e.currentTarget.classList.remove("drop-here");
        dropped(e, z.number);
      },
    },
    h("button", { type: "button", class: "fold", onclick: (e) => {
      e.stopPropagation();
      if (folded) S.folded.delete(z.number);
      else S.folded.add(z.number);
      drawTree();
    } }, inner.length || z.areas.length ? (folded ? "▸" : "▾") : ""),
    h("i", { style: `background:${z.leftover ? "#8a8a8a" : hue(z.number, 60, 55)}` }),
    h("span", { class: "number" }, String(z.number)), " ", z.name,
    z.planet ? h("span", { class: "badge" }, z.planet) : null,
    h("span", { class: "muted" }, ` ${z.rooms}${z.by_hand ? ` (${z.by_hand} by hand)` : ""}`));
    const areas = folded ? [] : z.areas.map((a) => h("div", {
      class: "area", draggable: "true",
      ondragstart: (e) => e.dataTransfer.setData("text/plain", `area:${a}`),
      onclick: () => showArea(a),
    }, "▣ ", a));
    return h("li", {}, label, areas, inner.length && !folded ? h("ul", {}, inner.map(item)) : null);
  };
  $("tree").replaceChildren(h("ul", {}, (children.get(null) ?? []).map(item)));
}

// The rooms a zone has as the layout stands.
function roomsOf(number) {
  return Object.entries(S.state.zone_of).filter(([, zn]) => zn === number).map(([n]) => Number(n));
}

// The edit that makes a leftover zone (grey) a zone of the layout, with its rooms by number, where it is in the tree:
// put before an edit that needs the zone in the file (its settings, a new number, a zone or Area dragged onto it, it
// dragged). Nothing for a zone the layout has already.
function kept(number) {
  const z = S.zones.get(number);
  if (!z?.leftover) return [];
  const parent = z.parent != null && S.zones.get(z.parent)?.leftover === false ? z.parent : null;
  return [{ do: "new", number, name: z.name.replace(/^Unsorted: /, ""), parent, rooms: roomsOf(number) }];
}

function dropped(e, onto) {
  e.preventDefault();
  e.stopPropagation();
  const [kind, what] = e.dataTransfer.getData("text/plain").split(/:(.*)/s);
  if (kind === "zone" && Number(what) !== onto) {
    const zone = Number(what);
    change([...kept(onto), ...kept(zone), { do: "move", zone, parent: onto }],
      `Zone ${what} is in ${zoneName(onto)} now.`);
  } else if (kind === "area") {
    change([...kept(onto), { do: "area", area: what, to: onto }], `Area ${what} is ${zoneName(onto)}'s now.`);
  }
}

// A zone picked in the tree (or none): what it holds shown, the Give list set to it, the map's colours (and the map,
// if it shows the zone picked) redrawn.
function pickZone(number) {
  S.zone = number;
  if (number != null && !S.zones.get(number)?.leftover) $("give-to").value = number;
  drawTree();
  showZone();
  if ($("scope").value === "new" && S.zone != null) scopeChanged();
  else map.draw();
}

function showZoneOnMap() {
  if (S.zone == null) return say("Pick a zone in the tree first.", "bad");
  $("scope").value = "new";
  return scopeChanged();
}

function showZone({ open = true } = {}) {
  const z = S.zones.get(S.zone);
  if (!z) {
    $("tab-zone").replaceChildren(h("p", { class: "muted" }, "Click a zone in the tree."));
    return;
  }
  const button = (text, onclick, kind = null) => h("button", { type: "button", class: kind, onclick }, text);
  const inside = S.state.zones.filter((c) => c.parent === z.number);
  const place = (p) => (typeof p === "string" ? p : `${p.place} (the group with room ${p.room})`);
  const shown = (name, v) => (Array.isArray(v) ? v.join(name === "numbers" ? "-" : ", ") : String(v));
  const values = Object.entries(z.settings)
    .filter(([name, v]) => !["name", "number"].includes(name) && v != null && v !== false
      && !(Array.isArray(v) && !v.length));
  const lists = [
    ["Places", z.places.map(place)],
    ["Zones in it", inside.map((c) => `${c.number} ${c.name}`)],
    ["Areas", z.areas],
    ["Settings", values.map(([name, v]) => `${name}: ${shown(name, v)}`)],
  ].filter(([, items]) => items.length);
  $("tab-zone").replaceChildren(
    h("h3", {}, `${z.number} ${z.name}`),
    h("p", {}, z.leftover
      ? "A leftover: the rooms no zone of the layout takes, kept together by old zone. Change it (its settings, a "
        + "new number, drag it, or drag a zone or Area onto it) and it is written into the layout first, with these "
        + "rooms by number."
      : `In ${z.parent != null ? zoneName(z.parent) : "no zone (at the top)"}.`),
    h("p", {}, `${many(z.rooms, "room")}${z.by_hand ? `, ${z.by_hand} of them by hand` : ""}.`),
    ...lists.flatMap(([title, items]) => [h("h4", {}, title), h("ul", {}, items.map((i) => h("li", {}, i)))]),
    h("div", { class: "actions" },
      button("Show it on the map", showZoneOnMap, "primary"),
      button("Pick its rooms", () => {
        S.picked = new Set(roomsOf(z.number));
        picksChanged();
      }),
      button("Settings", settings),
      button("Renumber", renumber),
      z.leftover ? button("Keep", keep) : button("Delete", remove, "danger")));
  if (open) tab("zone");
}

function drawGiveTo() {
  const select = $("give-to");
  const was = select.value;
  select.replaceChildren(...zoneChoices(null, { top: false }));
  if (S.zones.has(Number(was)) && !S.zones.get(Number(was)).leftover) select.value = was;
}

// ---- the tabs on the right ----

function tab(name) {
  for (const b of document.querySelectorAll("#tabs button")) b.classList.toggle("on", b.dataset.tab === name);
  for (const p of document.querySelectorAll(".tab")) p.hidden = p.id !== `tab-${name}`;
}

function showRoom(n, { open = true } = {}) {
  const room = S.rooms.get(n);
  if (!room) return;
  const where = (to) => {
    if (typeof to !== "number") return String(to ?? "nowhere");
    const there = S.rooms.get(to);
    return there ? `${to} ${there.name} (${zoneName(zoneOf(to))})` : `${to} (not in the world)`;
  };
  $("tab-room").replaceChildren(
    h("h3", {}, `${room.n} ${room.name}`),
    h("p", {}, `Place: ${room.place ? S.world.places[room.place].name : "none"} · sector ${room.sector}`
      + (room.flags.length ? ` · ${room.flags.join(", ")}` : "")),
    h("p", {}, `Old zone ${oldName(room.old)}${room.planet ? `, on ${room.planet}` : ""}.`),
    h("p", {}, `Now zone ${zoneName(zoneOf(n))}, by ${S.state.how[n]}.`),
    h("h4", {}, "Exits"),
    h("ul", {}, Object.entries(room.exits).map(([way, [to, door]]) => h("li", {},
      `${way}${door ? " (a door)" : ""}: `,
      typeof to === "number" && S.rooms.has(to)
        ? h("a", { href: "#", onclick: (e) => { e.preventDefault(); map.onPick(to); map.show(to); } }, where(to))
        : where(to)))));
  if (open) tab("room");
}

async function showArea(name) {
  const a = S.world.areas.find((x) => x.name === name);
  if (!a) return;
  const doc = await trying(() => api("GET", `/area/${a.number}`));
  if (!doc) return;
  const areaMap = new AreaMap({ onPick: () => {} });
  areaMap.canvas.width = 560;
  areaMap.canvas.height = 420;
  areaMap.setDocument(doc);
  $("tab-area").replaceChildren(h("h3", {}, `#A${a.number} ${a.name}`),
    h("p", {}, `Old zone ${a.old ?? "none"}; now ${zoneName(S.state.area_zone[a.number])}. Drag it onto a zone in `
      + "the tree to move it."), areaMap.element);
  tab("area");
}

function drawProblems() {
  const problems = S.state.problems;
  $("problem-count").textContent = problems.length ? ` (${problems.length})` : "";
  $("tab-problems").replaceChildren(problems.length
    ? h("ul", {}, problems.map((p) => {
      const missing = p.match(/rooms (.+) aren't in the world/);
      const zone = p.match(/^zone (\d+)/);
      return h("li", {},
        zone ? h("a", { href: "#", onclick: (e) => {
          e.preventDefault();
          pickZone(Number(zone[1]));
        } }, p) : p,
        missing
          ? h("button", { type: "button", onclick: () => dropMissing(numbersOf(missing[1])) }, "Drop them")
          : null);
    }))
    : h("p", { class: "muted" }, "Nothing is wrong with the layout."));
  if (problems.length) $("tabs").querySelector("[data-tab=problems]").classList.add("warn");
  else $("tabs").querySelector("[data-tab=problems]").classList.remove("warn");
}

// ---- the page ----

function build() {
  const w = S.world;
  $("file").textContent = w.file;
  $("scope").replaceChildren(
    ...w.planets.map((p) => h("option", { value: `planet:${p}` }, `Planet: ${p}`)),
    h("option", { value: "planet:" }, "On no planet"),
    h("option", { value: "new" }, "The zone picked in the tree"),
    h("option", { value: "old" }, "An old zone…"),
    h("option", { value: "place" }, "A place…"),
    h("option", { value: "all" }, "Everything"));
  $("places").replaceChildren(...Object.values(w.places).map((p) => h("option", { value: p.name })));
  $("map").replaceChildren(map.element);
  for (const [id, on] of [["scope", "change"], ["scope-what", "change"]]) $(id).addEventListener(on, scopeChanged);
  $("colour-by").addEventListener("change", () => { S.colourBy = $("colour-by").value; map.draw(); });
  $("outline-old").addEventListener("change", setOutlines);
  $("outline-new").addEventListener("change", setOutlines);
  $("flood").addEventListener("click", flood);
  $("select").addEventListener("click", () => trying(async () => select()));
  $("clear").addEventListener("click", () => { S.picked.clear(); picksChanged(); });
  $("give").addEventListener("click", give);
  $("new-from").addEventListener("click", () => {
    if (!S.picked.size) return say("Pick some rooms first.", "bad");
    return newZone({ rooms: [...S.picked] });
  });
  $("new-zone").addEventListener("click", () => newZone());
  $("settings").addEventListener("click", settings);
  $("renumber").addEventListener("click", renumber);
  $("delete").addEventListener("click", remove);
  $("keep").addEventListener("click", keep);
  $("undo").addEventListener("click", () => step("undo"));
  $("redo").addEventListener("click", () => step("redo"));
  $("save").addEventListener("click", async () => {
    const state = await trying(() => api("POST", "/save"));
    if (state) {
      stateChanged(state);
      say(`Saved ${w.file} (the last one kept as .bak).`);
    }
  });
  const top = $("tree-top");
  top.addEventListener("dragover", (e) => { e.preventDefault(); top.classList.add("drop-here"); });
  top.addEventListener("dragleave", () => top.classList.remove("drop-here"));
  top.addEventListener("drop", (e) => {
    e.preventDefault();
    top.classList.remove("drop-here");
    const [kind, what] = e.dataTransfer.getData("text/plain").split(/:(.*)/s);
    const zone = Number(what);
    if (kind === "zone") change([...kept(zone), { do: "move", zone, parent: null }], `Zone ${what} is at the top now.`);
  });
  for (const b of document.querySelectorAll("#tabs button")) b.addEventListener("click", () => tab(b.dataset.tab));
  window.addEventListener("beforeunload", (e) => { if (S.state?.unsaved) e.preventDefault(); });
  window.addEventListener("keydown", (e) => {
    if (e.target.closest("input, select, textarea, dialog")) return;
    if (e.key === "Escape") { S.picked.clear(); picksChanged(); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
      e.preventDefault();
      step(e.shiftKey ? "redo" : "undo");
    }
  });
}

async function start() {
  if (!key) {
    say("Open the address the studio printed, with its #k=…", "bad");
    return;
  }
  const [world, state] = await Promise.all([api("GET", "/world"), api("GET", "/state")]).catch((e) => {
    say(e instanceof Refused ? e.problems.join(" · ") : String(e), "bad");
    return [null, null];
  });
  if (!world) return;
  S.world = world;
  S.rooms = new Map(world.rooms.map((r) => [r.n, r]));
  build();
  stateChanged(state);
  tab("problems");
  picksChanged();
  $("scope").value = world.planets.includes("earth") ? "planet:earth" : "all";
  scopeChanged();
  document.body.dataset.ready = "yes"; // (for the tests)
}

start();
