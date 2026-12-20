// One document of any kind: its form (drawn by json-editor from its kind's schema), saving and deleting it, and its
// history, with an Undo for each change.

import { call, goTo, h, json, route, say, schemaOf, trying, when } from "./core.js";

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

export async function historyView() {
  const changes = await json("GET", "/admin/history?limit=200");
  return [h("h1", {}, "History"), historyList(changes, route)];
}

// The history of one document, shown again after each save.
export async function liveHistory(kind, key) {
  const holder = h("div", {});
  const fill = async () => holder.replaceChildren(...(await historySection(kind, key, route)));
  await fill();
  return { element: holder, refresh: () => trying(fill) };
}

export function editableMark(editable) {
  return editable ? "yes" : h("span", { class: "muted" }, "no");
}

// ---- one document: its form, saving, deleting ----

// A document as last read or saved, with its ETag. Its key is its number, or its name for the kinds named.
export async function load(kind, key) {
  const r = await call("GET", `/admin/${kind}/${encodeURIComponent(key)}`);
  return { kind, number: key, etag: r.headers.get("ETag"), value: await r.json() };
}

// Saves a document's new value (if it hasn't changed since it was read: If-Match), keeping what the game made of it.
export async function put(doc, value) {
  const r = await call("PUT", `/admin/${doc.kind}/${encodeURIComponent(doc.number)}`, { body: value, etag: doc.etag });
  doc.etag = r.headers.get("ETag");
  doc.value = await r.json();
}

function without(value, omit) {
  return Object.fromEntries(Object.entries(value).filter(([k]) => !omit.includes(k)));
}

export function makeEditor(holder, schema, startval, root = "root") {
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

// The schema with each property whose fields depend on another's value (an object's values, on its type: "x-by"
// names it) as that value has them.
function shaped(schema, value) {
  const out = structuredClone(schema);
  for (const [name, prop] of Object.entries(out.properties ?? {})) {
    const byType = prop["x-by-type"];
    if (!byType) continue;
    const shape = byType[value?.[prop["x-by"]]] ?? { type: "object" };
    out.properties[name] = { ...shape, title: prop.title, description: prop.description };
  }
  return out;
}

// The names of the properties a schema's shaped ones depend on.
function shapers(schema) {
  return Object.values(schema.properties ?? {}).filter((p) => p["x-by-type"]).map((p) => p["x-by"]);
}

// A form whose shaped properties follow what they depend on: made again, with what it holds, when that changes (an
// object's values as its new type has them, those it hasn't left out).
function followingEditor(holder, schema, startval) {
  const form = { editor: null };
  const make = (value) => {
    form.editor?.destroy();
    const now = shaped(schema, value);
    for (const [name, prop] of Object.entries(schema.properties ?? {})) {
      if (prop["x-by-type"] && value?.[name]) {
        const known = now.properties[name].properties ?? {};
        value = { ...value, [name]: Object.fromEntries(Object.entries(value[name]).filter(([k]) => k in known)) };
      }
    }
    form.editor = makeEditor(holder, now, value);
    const by = shapers(schema);
    if (by.length) {
      const editor = form.editor;
      editor.on("change", () => {
        if (editor !== form.editor) return;
        const v = editor.getValue();
        if (by.some((name) => v[name] !== value?.[name])) make(v);
      });
    }
  };
  make(startval);
  return form;
}

// The form of a document, with its Save (and Delete) buttons. The fields in `omit` aren't in the form, and are saved as
// they are in `doc` (an Area's overrides, changed from its map); `onSaved` is called after each save.
export async function documentForm(doc, { deletable = false, afterDelete = "#/", omit = [], onSaved, warning = "",
                                          singular } = {}) {
  const schema = structuredClone(await schemaOf(doc.kind));
  for (const name of omit) delete schema.properties[name];
  if (schema.required) schema.required = schema.required.filter((name) => !omit.includes(name));
  const holder = h("div", { class: "form" });
  const form = followingEditor(holder, schema, without(doc.value, omit));
  singular ??= doc.kind.slice(0, -1);
  // (The form marks what its schema doesn't allow, but the game decides: it lets be what a thing already has, a
  // description longer than redit allows, say, so as not to refuse a thing as it was loaded.)
  const save = async () => {
    await trying(async () => {
      const kept = Object.fromEntries(omit.filter((name) => name in doc.value).map((name) => [name, doc.value[name]]));
      await put(doc, { ...form.editor.getValue(), ...kept });
      form.editor.setValue(without(doc.value, omit));
      say("Saved.");
      onSaved?.();
    });
  };
  const remove = async () => {
    if (!confirm(`Delete ${singular} ${doc.number}? ${warning || "(It can be undone from the history.)"}`)) return;
    await trying(async () => {
      await call("DELETE", `/admin/${doc.kind}/${encodeURIComponent(doc.number)}`, { etag: doc.etag });
      goTo(afterDelete, `Deleted ${singular} ${doc.number}.`);
    });
  };
  return h("section", {},
    holder,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "primary", onclick: save }, "Save"),
      h("button", { type: "button", onclick: route }, "Reload"),
      deletable ? h("button", { type: "button", class: "danger", onclick: remove }, "Delete") : null));
}
