# Vendored for the admin page

Kept here so that the page needs nothing from outside at run time, and has no build step.

| Library | Version | From | npm integrity |
|---|---|---|---|
| json-editor (`@json-editor/json-editor`), MIT | 2.17.4 | https://registry.npmjs.org/@json-editor/json-editor/-/json-editor-2.17.4.tgz | `sha512-Pq+UPjtde0tXF56b+ObUYXAmXq/W5Cx5R9eEVCFxpTGmN5HEYPPncY7ARc6gSjI1Z2D7/MbCtiVno7KE9cKlzg==` |

Its `dist/jsoneditor.js` has the SHA-256 `5f712c52b1ca0299c509576aa65ea70f9176e17f5d4da9290670d1d9b97199d7`.

Only `dist/jsoneditor.js`, `dist/jsoneditor.js.LICENSE.txt` and `LICENSE` are kept, unchanged. To update it: fetch the
new release's tarball from npm, check it against the integrity npm gives, put those three files in a folder named for
the version, and change the version in `../index.html` and here.
