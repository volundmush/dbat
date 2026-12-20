// The admin page (PYTHON_PORT.md, "Admin mode"): zones, rooms, Areas, Structures and Vehicles and their prototypes,
// mobs, objects, shops, guilds and triggers, help, socials and assemblies, read and changed through /api/v1/admin,
// with forms drawn by json-editor from each kind's schema. No build step: modules the browser runs as they are. This
// one starts it: core.js has the API, the page and the way to a view, forms.js a document's form and history, and
// each family of views is a module that adds its own.

import { addViews, start } from "./core.js";
import { historyView } from "./forms.js";
import "./places.js";
import "./content.js";
import "./game.js";

addViews({ history: historyView });
start();
