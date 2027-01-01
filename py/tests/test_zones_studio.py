"""The zone studio's server (dbat/migrate/zones_studio.py), on the world of tests/zone_world.py: what the page reads,
an edit then undone and redone, a wrong edit refused, saving (the last file kept), and the key."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from zone_world import world

from dbat.migrate.zones_studio import KEY_HEADER, Studio, studio_app

KEY = "the-key"
LAYOUT = """# by hand
[[zone]]
number = 100
name = "Earth"
planet = "earth"

  [[zone.zone]]
  number = 110
  name = "The Dojo"
  places = ["The Dojo"]
  connected = true
"""


def _client(studio: Studio, key: str | None = KEY) -> httpx.Client:
    return TestClient(studio_app(studio, KEY), headers={KEY_HEADER: key} if key else {})


@pytest.fixture
def client(tmp_path: Path) -> httpx.Client:
    path = tmp_path / "zones.toml"
    path.write_text(LAYOUT, encoding="utf-8")
    return _client(Studio(world(), path))


def _post(c: httpx.Client, what: str, body: Any = None) -> dict[str, Any]:
    r = c.post(f"/api/{what}", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_the_world_and_where_it_goes(client: httpx.Client) -> None:
    w = client.get("/api/world").json()
    rooms = {r["n"]: r for r in w["rooms"]}
    assert rooms[10]["name"] == "The Dojo: Gate" and rooms[10]["place"] == "the dojo"
    assert (rooms[20]["old"], rooms[20]["planet"], rooms[10]["exits"]["east"]) == (2, "earth", [11, False])
    assert w["places"]["the dojo"] == {"name": "The Dojo", "groups": [[10, 11, 12]]}
    assert w["planets"] == ["earth"] and {a["name"] for a in w["areas"]} == {"The Yard", "Empty"}
    s = client.get("/api/state").json()
    assert (s["zone_of"]["10"], s["how"]["10"], s["zone_of"]["13"], s["how"]["13"]) == (110, "place", 110, "connection")
    tree = {z["number"]: z for z in s["zones"]}
    assert tree[110]["parent"] == 100 and tree[110]["settings"]["connected"] is True
    assert any(z["leftover"] for z in s["zones"]) and not s["unsaved"] and s["problems"] == []
    assert "The zone layout: " in s["report"] and s["text"] == LAYOUT


def test_laid_out_by_scope(client: httpx.Client) -> None:
    earth = client.get("/api/laid", params={"scope": "planet:earth"}).json()
    assert earth["at"]["10"] == [0, 0, 0] and earth["at"]["11"] == [1, 0, 0] and len(earth["at"]) == 11
    assert client.get("/api/laid", params={"scope": "planet:"}).json() == {"at": {}, "pieces": 0}
    assert set(client.get("/api/laid", params={"scope": "new:110"}).json()["at"]) == {
        "10",
        "11",
        "12",
        "13",
        "21",
        "22",
        "23",
    }
    assert set(client.get("/api/laid", params={"scope": "old:2"}).json()["at"]) == {"20", "21", "22", "23"}
    assert set(client.get("/api/laid", params={"scope": "place:The Dojo"}).json()["at"]) == {"10", "11", "12"}
    assert client.get("/api/laid", params={"scope": "nowhere"}).status_code == 422
    assert client.get("/api/area/1").json()["name"] == "The Yard"


def test_an_edit_undone_and_redone(client: httpx.Client) -> None:
    s = _post(client, "edit", {"edits": [{"do": "new", "number": 120, "name": "The Shed", "parent": 100,
                                          "rooms": [14, 15]}]})  # fmt: skip
    assert (s["zone_of"]["14"], s["how"]["14"], s["unsaved"], s["undo"]) == (120, "hand", True, 1)
    assert "rooms = [14, 15]" in s["text"] and s["text"].startswith("# by hand")
    s = _post(client, "undo")
    assert s["text"] == LAYOUT and s["zone_of"]["14"] != 120 and (s["undo"], s["redo"]) == (0, 1)
    s = _post(client, "redo")
    assert s["zone_of"]["14"] == 120 and (s["undo"], s["redo"]) == (1, 0)


def test_a_wrong_edit_is_refused(client: httpx.Client) -> None:
    r = client.post("/api/edit", json={"edits": [{"do": "renumber", "zone": 110, "number": 100}]})
    assert r.status_code == 422 and any("number 100 is Earth's too" in p for p in r.json()["problems"])
    r = client.post("/api/edit", json={"edits": [{"do": "paint", "zone": 110}]})
    assert r.status_code == 422
    assert client.get("/api/state").json()["text"] == LAYOUT


def test_saving_keeps_the_last_file(client: httpx.Client, tmp_path: Path) -> None:
    _post(client, "edit", {"edits": [{"do": "set", "zone": 110, "values": {"lifespan": 12}}]})
    assert not _post(client, "save")["unsaved"]
    assert "lifespan = 12" in (tmp_path / "zones.toml").read_text(encoding="utf-8")
    assert (tmp_path / "zones.toml.bak").read_text(encoding="utf-8") == LAYOUT


def test_a_new_file(tmp_path: Path) -> None:
    c = _client(Studio(world(), tmp_path / "none.toml"))
    assert all(z["leftover"] for z in c.get("/api/state").json()["zones"])
    _post(c, "edit", {"edits": [{"do": "new", "number": 1, "name": "The Shop", "rooms": [20, 21]}]})
    _post(c, "save")
    assert (tmp_path / "none.toml").read_text(encoding="utf-8").startswith('[[zone]]\nnumber = 1\nname = "The Shop"')
    assert not (tmp_path / "none.toml.bak").exists()


def test_the_key(tmp_path: Path) -> None:
    c = _client(Studio(world(), tmp_path / "zones.toml"), None)
    assert c.get("/api/state").status_code == 403
    assert c.get("/api/state", headers={KEY_HEADER: "another"}).status_code == 403
    assert c.post("/api/save", headers={KEY_HEADER: "another"}).status_code == 403
    assert not (tmp_path / "zones.toml").exists()
    page = c.get("/studio/")
    assert page.status_code == 200 and "content-security-policy" in page.headers  # (the page needs no key)
    assert c.get("/admin/rooms_map.js").status_code == 200
