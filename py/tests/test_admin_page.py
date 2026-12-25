"""The admin page (web/admin/), served at /admin/ by the web port with its security policy and the json-editor it
vendors; and the request bodies it may send, larger than the rest of the API's."""

from __future__ import annotations

import hashlib
import json
import re

import httpx
from admin_serving import AdminSite, admin_site_fixture, bearer_for

from dbat.net import web
from dbat.storage import world_json

_FIXTURES = (admin_site_fixture,)

VENDOR = web.ADMIN_PAGE / "vendor"


def test_the_page_names_what_it_vendors() -> None:
    page = (web.ADMIN_PAGE / "index.html").read_text()
    scripts = re.findall(r'src="([^"]+)"', page)
    assert scripts == ["vendor/json-editor-2.17.4/jsoneditor.js", "admin.js"]
    for script in scripts:
        assert (web.ADMIN_PAGE / script).is_file(), script
    kept = VENDOR / "json-editor-2.17.4"
    assert sorted(p.name for p in kept.iterdir()) == ["LICENSE", "jsoneditor.js", "jsoneditor.js.LICENSE.txt"]
    assert "MIT License" in (kept / "LICENSE").read_text()
    assert '@version "2.17.4"' in (kept / "jsoneditor.js.LICENSE.txt").read_text()
    assert "2.17.4" in (VENDOR / "README.md").read_text()
    # nothing from outside: every script and style is the page's own
    for name in ("index.html", "admin.js", "map.js", "rooms_map.js", "admin.css"):
        assert not re.search(r"https?://", (web.ADMIN_PAGE / name).read_text().replace("http://json-schema.org", "")), (
            name
        )


def test_the_vendored_script_is_the_release() -> None:
    """(As fetched from npm, its tarball checked against the integrity npm gives: see vendor/README.md.)"""
    script = VENDOR / "json-editor-2.17.4" / "jsoneditor.js"
    digest = hashlib.sha256(script.read_bytes()).hexdigest()
    assert digest == "5f712c52b1ca0299c509576aa65ea70f9176e17f5d4da9290670d1d9b97199d7"
    assert digest in (VENDOR / "README.md").read_text()


def test_serving_the_page_and_large_documents(admin_site: AdminSite) -> None:
    g = admin_site.served.g
    big = {"format": 1, "number": 2, "name": "Big", "zone": 4, "sector": "field",
           "overrides": [{"at": [x, 0, 0], "name": f"Tile {x}", "description": "A long way.\n" * 4}
                         for x in range(400)]}  # fmt: skip
    world_json.area_loads(g, "areas/2.json", json.dumps(big | {"overrides": []}))

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        page = c.get(f"{root}/admin/")
        assert page.status_code == 200 and "<title>DBAT admin</title>" in page.text
        policy = page.headers["content-security-policy"]
        assert "default-src 'self'" in policy and "script-src" not in policy  # (only its own scripts)
        assert page.headers["x-content-type-options"] == "nosniff"
        script = c.get(f"{root}/admin/admin.js")
        assert script.status_code == 200 and "javascript" in script.headers["content-type"]
        vendored = c.get(f"{root}/admin/vendor/json-editor-2.17.4/jsoneditor.js")
        assert vendored.status_code == 200 and len(vendored.content) > 500_000
        assert c.get(f"{root}/admin/nosuch.js").status_code == 404

        # the rest of the API keeps its small limit; the admin API takes a whole Area
        assert c.post("/accounts", content=b"x" * 20_000).status_code == 413
        boss = bearer_for(c, "Boss")
        two = c.get("/admin/areas/2", headers=boss)
        body = json.dumps(big).encode()
        assert len(body) > web.MAX_BODY
        put = c.put("/admin/areas/2", headers=boss | {"If-Match": two.headers["etag"],
                    "Content-Type": "application/json"}, content=body)  # fmt: skip
        assert put.status_code == 200, put.text
        assert len(put.json()["overrides"]) == 400

    admin_site.run(client)
    assert len(g.areas[2].overrides) == 400
