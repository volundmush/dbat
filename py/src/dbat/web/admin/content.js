// The world's content: mob and object prototypes, listed (all, or a zone's) and each edited in its form, with its
// history; made new, copied to a new number, and deleted (refused while a reset, shop or guild uses it).

import { addViews, goTo, h, json, trying } from "./core.js";
import { documentForm, editableMark, liveHistory, load } from "./forms.js";

// What differs between the kinds. `blank` is a new one's document, which the editors' limits allow.
const KINDS = {
  mobs: {
    title: "Mob", plural: "Mobs", view: "mob", history: "mob", key: (n) => `#M${n}`,
    columns: ["Level"], cells: (m) => [String(m.level)],
    blank: (number) => ({
      number, keywords: "mob new", short_description: "a new mob",
      long_description: "A new mob stands here, unfinished.\n", level: 1, armor: 10,
    }),
  },
  objects: {
    title: "Object", plural: "Objects", view: "object", history: "object", key: (n) => `#O${n}`,
    columns: ["Type"], cells: (o) => [o.type],
    blank: (number) => ({
      number, keywords: "object new", short_description: "a new object",
      long_description: "A new object lies here, unfinished.", type: "other", wear: ["take"],
    }),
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
    const search = h("input", { type: "search", placeholder: "Search by number, name or keywords", class: "search" });
    const fill = () => {
      const q = search.value.trim().toLowerCase();
      body.replaceChildren(...all
        .filter((t) => !q || String(t.number) === q || t.name.toLowerCase().includes(q)
          || t.keywords.toLowerCase().includes(q))
        .slice(0, 1000)
        .map((t) => h("tr", {},
          h("td", { class: "number" }, h("a", { href: `#/${k.view}/${t.number}` }, String(t.number))),
          h("td", {}, h("a", { href: `#/${k.view}/${t.number}` }, t.name)),
          h("td", {}, t.keywords),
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
        h("th", {}, "Number"), h("th", {}, "Name"), h("th", {}, "Keywords"), ...k.columns.map((c) => h("th", {}, c)),
        h("th", {}, "Zone"), h("th", {}, "You may edit"))), body),
    ];
  };
}

// A new one, numbered as asked, from `document(number)`: a blank one, or a copy.
async function make(kind, document, what = "") {
  const k = KINDS[kind];
  const number = Number(prompt(`The new ${k.title.toLowerCase()}'s number${what}:`));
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
      h("h1", {}, `${k.title} ${number}: ${doc.value.short_description}`),
      await documentForm(doc, {
        deletable: true, afterDelete: `#/${kind}`, onSaved: history.refresh, singular: k.title.toLowerCase(),
        warning: "Its copies in the game go too. (It can be made again from the history.)",
      }),
      h("div", { class: "actions" }, h("button", {
        type: "button", class: "copy",
        onclick: () => make(kind, (n) => ({ ...doc.value, number: n }), ` (a copy of ${number})`),
      }, `Copy to a new ${k.title.toLowerCase()}`)),
      history.element,
    ];
  };
}

addViews({
  mobs: listView("mobs"),
  mob: oneView("mobs"),
  objects: listView("objects"),
  object: oneView("objects"),
});
