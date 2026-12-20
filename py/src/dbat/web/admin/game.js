// The game's tables: help entries, socials and assemblies, listed and each edited in its form, with its history; made
// new and deleted. A help entry is known by its first keyword (in lowercase), a social by its command, an assembly by
// the object it makes. The text pages are listed and edited the same way, but neither made nor deleted; the game's
// configuration, which is one, is a form of its own. So are the objects in the game, each by its id, as iedit edits one.

import { addViews, call, goTo, h, json, trying } from "./core.js";
import { documentForm, editableMark, liveHistory, load } from "./forms.js";

// What differs between the kinds: the API's name, the views', the key of a row, its columns, what a document is
// headed with, and a new one's document from what's asked for it.
const KINDS = {
  help: {
    title: "Help entry", plural: "Help", view: "helpentry", history: "help", key: (r) => r.key,
    columns: ["Keywords", "Min level"], cells: (r) => [r.keywords, String(r.min_level)],
    heading: (d) => d.keywords,
    ask: "The new help entry's keywords (the first names it):",
    blank: (asked) => ({ keywords: asked.toUpperCase(), text: "This help entry is unfinished.\n" }),
  },
  socials: {
    title: "Social", plural: "Socials", view: "social", history: "social", key: (r) => r.command,
    columns: ["Sorted as", "Min level"], cells: (r) => [r.sort_as, String(r.min_level)],
    heading: (d) => d.command,
    ask: "The new social's command:",
    blank: (asked) => ({ command: asked.toLowerCase(), sort_as: asked.toLowerCase() }),
  },
  assemblies: {
    title: "Assembly", plural: "Assemblies", view: "assembly", history: "assembly", key: (r) => String(r.number),
    columns: ["Product", "Type", "Components"], cells: (r) => [r.name, r.type, String(r.components)],
    heading: (d) => `object ${d.product}`,
    ask: "The number of the object it makes:",
    blank: (asked) => ({ product: Number(asked), type: "make", components: [] }),
  },
  texts: {
    title: "Text page", plural: "Text pages", view: "text", history: "text", key: (r) => r.name,
    columns: ["File", "Longest"], cells: (r) => [r.file, String(r.longest)],
    heading: () => "", fixed: true,
  },
  live_objects: {
    title: "Object in the game", plural: "Objects in the game", view: "live", history: "live_object",
    key: (r) => String(r.number), columns: ["Name", "Prototype", "Where"],
    cells: (r) => [r.name, r.prototype === -1 ? "" : String(r.prototype), r.where],
    heading: (d) => d.short_description, fixed: true,
  },
};

const historyKey = (kind, key) => (kind === "assemblies" ? `#O${key}`
  : kind === "live_objects" ? `#I${key}` : `${KINDS[kind].history}:${key}`);
const link = (k, key) => `#/${k.view}/${encodeURIComponent(key)}`;

function listView(kind) {
  const k = KINDS[kind];
  return async () => {
    const all = await json("GET", `/admin/${kind}?limit=100000`);
    const body = h("tbody");
    const search = h("input", { type: "search", placeholder: "Search", class: "search" });
    const fill = () => {
      const q = search.value.trim().toLowerCase();
      body.replaceChildren(...all
        .filter((r) => !q || [k.key(r), ...k.cells(r)].some((t) => t.toLowerCase().includes(q)))
        .slice(0, 1000)
        .map((r) => h("tr", {},
          h("td", {}, h("a", { href: link(k, k.key(r)) }, k.key(r))),
          ...k.cells(r).map((c) => h("td", {}, c)),
          h("td", {}, editableMark(r.editable)))));
    };
    search.addEventListener("input", fill);
    fill();
    setTimeout(() => search.focus());
    return [
      h("h1", {}, `${k.plural} (${all.length})`),
      h("div", { class: "actions" }, search,
        k.fixed ? "" : h("button", { type: "button", onclick: () => make(kind) }, `New ${k.title.toLowerCase()}`)),
      h("table", {}, h("thead", {}, h("tr", {},
        h("th", {}, k.title === "Assembly" || kind === "live_objects" ? "Number" : "Name"), ...k.columns.map((c) => h("th", {}, c)),
        h("th", {}, "You may edit"))), body),
    ];
  };
}

async function make(kind) {
  const k = KINDS[kind];
  const asked = prompt(k.ask)?.trim();
  if (!asked) return;
  await trying(async () => {
    const r = await call("POST", `/admin/${kind}`, { body: k.blank(asked) });
    const key = decodeURIComponent(r.headers.get("Location").split("/").pop()); // (as the game keys it)
    goTo(link(k, key), `${k.title} ${key} made.`);
  });
}

function oneView(kind) {
  const k = KINDS[kind];
  return async (key) => {
    const doc = await load(kind, key);
    const history = await liveHistory(k.history, historyKey(kind, key));
    return [
      h("p", {}, h("a", { href: `#/${kind}` }, `← ${k.plural}`)),
      h("h1", {}, `${k.title} ${key}` + (k.heading(doc.value) ? `: ${k.heading(doc.value)}` : "")),
      await documentForm(doc, {
        deletable: !k.fixed, afterDelete: `#/${kind}`, onSaved: history.refresh, singular: k.title.toLowerCase(),
      }),
      history.element,
    ];
  };
}

// The configuration: cedit's options, each with its file's comment as help.
async function configView() {
  const doc = await load("config", "game");
  const history = await liveHistory("config", "config");
  return [
    h("h1", {}, "The game's configuration"),
    h("p", {}, "Saved to etc/config if OLC saves itself (Operation options); otherwise by saveall."),
    await documentForm(doc, { deletable: false, onSaved: history.refresh, singular: "configuration" }),
    history.element,
  ];
}

addViews({
  ...Object.fromEntries(Object.entries(KINDS).flatMap(([kind, k]) => [
    [kind, listView(kind)],
    [k.view, oneView(kind)],
  ])),
  config: configView,
});
