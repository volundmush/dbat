// The world's content: mob and object prototypes, shops, guilds and triggers, listed (all, or a zone's) and each edited
// in its form, with its history; made new, copied to a new number, and deleted (a mob, object or trigger refused while
// something uses it). The houses too, each by its room (made there, not copied).

import { addViews, goTo, h, json, trying } from "./core.js";
import { documentForm, editableMark, liveHistory, load } from "./forms.js";

// What differs between the kinds: the list's columns after the number and name (with what a search finds besides),
// what a document is headed with, and `blank`, a new one's document, which the editors' limits allow.
const mobOf = (n) => (n === null ? "" : `mob ${n}`);
const KINDS = {
  mobs: {
    title: "Mob", plural: "Mobs", view: "mob", history: "mob", key: (n) => `#M${n}`,
    columns: ["Keywords", "Level"], cells: (m) => [m.keywords, String(m.level)], found: (m) => m.keywords,
    heading: (d) => d.short_description,
    blank: (number) => ({
      number, keywords: "mob new", short_description: "a new mob",
      long_description: "A new mob stands here, unfinished.\n", level: 1, armor: 10,
    }),
  },
  objects: {
    title: "Object", plural: "Objects", view: "object", history: "object", key: (n) => `#O${n}`,
    columns: ["Keywords", "Type"], cells: (o) => [o.keywords, o.type], found: (o) => o.keywords,
    heading: (d) => d.short_description,
    blank: (number) => ({
      number, keywords: "object new", short_description: "a new object",
      long_description: "A new object lies here, unfinished.", type: "other", wear: ["take"],
    }),
  },
  shops: {
    title: "Shop", plural: "Shops", view: "shop", history: "shop", key: (n) => `#SH${n}`,
    columns: ["Keeper"], cells: (s) => [mobOf(s.keeper)], found: (s) => mobOf(s.keeper),
    heading: (d) => (d.keeper === null ? "no keeper" : `kept by mob ${d.keeper}`),
    blank: (number) => ({ number, buy_profit: 1.0, sell_profit: 1.0, close1: 28 }),
  },
  guilds: {
    title: "Guild", plural: "Guilds", view: "guild", history: "guild", key: (n) => `#G${n}`,
    columns: ["Master"], cells: (x) => [mobOf(x.guildmaster)], found: (x) => mobOf(x.guildmaster),
    heading: (d) => (d.guildmaster === null ? "no master" : `mastered by mob ${d.guildmaster}`),
    blank: (number) => ({ number, charge: 1.0, close: 28 }),
  },
  triggers: {
    title: "Trigger", plural: "Triggers", view: "trigger", history: "trigger", key: (n) => `#T${n}`,
    columns: ["For"], cells: (t) => [t.attach], found: (t) => t.attach,
    heading: (d) => d.name,
    blank: (number) => ({
      number, name: "new trigger", attach: "mob", types: ["greet"], narg: 100,
      script: "%echo% This trigger commandlist is not complete!\n",
    }),
  },
  houses: {
    title: "House", plural: "Houses", view: "house", history: "house", key: (n) => `house:${n}`, noCopy: true,
    columns: ["Owner", "Type", "Guests"], cells: (x) => [x.owner, x.type, String(x.guests)], found: (x) => x.owner,
    heading: (d) => `${d.type}, owner ${d.owner || "nobody"}`,
    numberName: "room", blank: (room) => ({ room }),
  },
};

// A kind's list: all of them, or a zone's (#/mobs/3), searched as it's typed.
function listView(kind) {
  const k = KINDS[kind];
  return async (zone) => {
    const params = new URLSearchParams({ limit: 100000 });
    if (zone !== undefined) params.set("zone", zone);
    const all = await json("GET", `/admin/${kind}?${params}`);
    const body = h("tbody");
    const search = h("input", { type: "search", placeholder: "Search by number or name", class: "search" });
    const fill = () => {
      const q = search.value.trim().toLowerCase();
      body.replaceChildren(...all
        .filter((t) => !q || String(t.number) === q || t.name.toLowerCase().includes(q)
          || k.found(t).toLowerCase().includes(q))
        .slice(0, 1000)
        .map((t) => h("tr", {},
          h("td", { class: "number" }, h("a", { href: `#/${k.view}/${t.number}` }, String(t.number))),
          h("td", {}, h("a", { href: `#/${k.view}/${t.number}` }, t.name)),
          ...k.cells(t).map((c) => h("td", {}, c)),
          h("td", { class: "number" }, t.zone === null ? "" : h("a", { href: `#/zone/${t.zone}` }, String(t.zone))),
          h("td", {}, editableMark(t.editable)))));
    };
    search.addEventListener("input", fill);
    fill();
    setTimeout(() => search.focus());
    return [
      zone === undefined ? null : h("p", {}, h("a", { href: `#/zone/${zone}` }, `← Zone ${zone}`)),
      h("h1", {}, zone === undefined ? `${k.plural} (${all.length})`
        : `Zone ${zone}'s ${k.plural.toLowerCase()} (${all.length})`),
      h("div", { class: "actions" }, search,
        h("button", { type: "button", onclick: () => make(kind, k.blank) }, `New ${k.title.toLowerCase()}`)),
      h("table", {}, h("thead", {}, h("tr", {},
        h("th", {}, "Number"), h("th", {}, "Name"), ...k.columns.map((c) => h("th", {}, c)),
        h("th", {}, "Zone"), h("th", {}, "You may edit"))), body),
    ];
  };
}

// A new one, numbered as asked, from `document(number)`: a blank one, or a copy.
async function make(kind, document, what = "") {
  const k = KINDS[kind];
  const number = Number(prompt(`The new ${k.title.toLowerCase()}'s ${k.numberName ?? "number"}${what}:`));
  if (!Number.isInteger(number) || number < 0) return;
  await trying(async () => {
    await json("POST", `/admin/${kind}`, { body: document(number) });
    goTo(`#/${k.view}/${number}`, `${k.title} ${number} made.`);
  });
}

function oneView(kind) {
  const k = KINDS[kind];
  return async (number) => {
    const doc = await load(kind, number);
    const history = await liveHistory(k.history, k.key(number));
    return [
      h("p", {}, h("a", { href: `#/${kind}` }, `← ${k.plural}`)),
      h("h1", {}, `${k.title} ${number}: ${k.heading(doc.value)}`),
      await documentForm(doc, {
        deletable: true, afterDelete: `#/${kind}`, onSaved: history.refresh, singular: k.title.toLowerCase(),
        warning: kind === "mobs" || kind === "objects"
          ? "Its copies in the game go too. (It can be made again from the history.)" : "",
      }),
      k.noCopy ? null : h("div", { class: "actions" }, h("button", {
        type: "button", class: "copy",
        onclick: () => make(kind, (n) => ({ ...doc.value, number: n }), ` (a copy of ${number})`),
      }, `Copy to a new ${k.title.toLowerCase()}`)),
      history.element,
    ];
  };
}

addViews(Object.fromEntries(Object.entries(KINDS).flatMap(([kind, k]) => [
  [kind, listView(kind)],
  [k.view, oneView(kind)],
])));
