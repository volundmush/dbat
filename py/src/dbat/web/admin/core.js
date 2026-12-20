// The admin page's core: talking to the API, drawing the page, signing in, and finding the way to a view. The views
// are in modules of their own (places.js and the rest), each adding its views with addViews(); admin.js starts it.
//
// The account's tokens are kept in the tab (sessionStorage), the access token refreshed when it runs out. Everything
// the game sends is put in the page as text, never as HTML.

const API = "/api/v1";
const TOKENS = "dbat.admin.tokens";

// ---- talking to the API ----

export class Problem extends Error {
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
export async function call(method, path, { body, etag } = {}) {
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

export async function json(method, path, options) {
  const r = await call(method, path, options);
  return r.status === 204 ? null : r.json();
}

const schemas = {};

export async function schemaOf(kind) {
  schemas[kind] ??= await json("GET", `/admin/${kind}/schema`);
  return schemas[kind];
}

// ---- the page ----

const view = document.getElementById("view");
const notice = document.getElementById("notice");

// The account signed in, as /admin/me has it (null until it's read).
export const session = { me: null };

// An element, with attributes (on* as listeners) and children (strings as text).
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === false || value == null) continue;
    if (name.startsWith("on")) el.addEventListener(name.slice(2), value);
    else el.setAttribute(name, value === true ? "" : value);
  }
  el.append(...children.flat().filter((c) => c != null && c !== false));
  return el;
}

export function say(text, kind = "good") {
  notice.textContent = text;
  notice.className = kind;
  notice.hidden = !text;
}

function show(...children) {
  view.replaceChildren(...children.flat().filter((c) => c != null && c !== false));
}

export function when(seconds) {
  return new Date(seconds * 1000).toLocaleString();
}

export function problemText(e) {
  if (!(e instanceof Problem)) return String(e);
  if (e.code === "changed") return `${e.message} (Someone else saved it since you opened it.)`;
  return e.message;
}

// Runs work, saying what went wrong if it does. (A view's work returns what it shows.)
export async function trying(work) {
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
  session.me = null;
  location.hash = "#/";
  route();
}

// ---- finding the way ----

// The views, by the first part of the page's address: "#/room/300" is views.room("300"), with its key as text
// (decoded); "#/" is views[""](). Each module adds its own.
const views = {};

export function addViews(more) {
  Object.assign(views, more);
}

let routed = 0; // the routes begun: a view is shown only if no other was begun while it was being made

export async function route() {
  const mine = ++routed;
  if (!tokens) return signInView();
  try {
    session.me ??= await json("GET", "/admin/me");
  } catch (e) {
    session.me = null;
    if (e instanceof Problem && e.code === "not_staff") {
      keepTokens(null);
      return signInView("That account isn't staff: the admin page is for staff only.");
    }
    if (!tokens) return signInView();
    say(problemText(e), "bad");
    return undefined;
  }
  const me = session.me;
  document.getElementById("nav").hidden = false;
  document.getElementById("who").textContent = `${me.name} (${me.level.name})`;
  const [, what, key] = location.hash.match(/^#\/(\w+)?\/?(.+)?/) || [];
  const chosen = views[what] ?? views[""];
  return trying(async () => {
    const made = await chosen(key === undefined ? undefined : decodeURIComponent(key));
    if (mine === routed) show(...made);
  });
}

let carried = ""; // what's said of the change that moved to the next view, shown with it

// Goes to another view, saying what was done (a view's change clears what the last one said).
export function goTo(hash, text) {
  carried = text;
  if (location.hash === hash) {
    say(text);
    route();
  } else {
    location.hash = hash;
  }
}

export function start() {
  document.getElementById("sign-out").addEventListener("click", signOut);
  window.addEventListener("hashchange", async () => {
    say(carried);
    carried = "";
    await route();
    window.scrollTo(0, 0); // (a new page starts at its top)
  });
  route();
}
