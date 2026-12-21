"""The admin page in a browser: headless Firefox, driven through geckodriver's WebDriver API (plain HTTP, so nothing
more to install). Signing in, the zones, a zone, a room changed and saved, its history and undo, an Area's form and
map (an override changed, made and removed from its tile), the whole history, and an account that isn't staff turned
away; and that the map (map.js) puts the same tiles where the game does. Skipped where Firefox or geckodriver isn't
installed.

Screenshots of each step are left in the test's own temporary directory."""

from __future__ import annotations

import base64
import contextlib
import json
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from admin_serving import PASSWORD, AdminSite, admin_site_fixture

from dbat.consts import VAL_DRINKCON_LIQUID, ItemType, Liquid
from dbat.entities.areas import Coordinates
from dbat.entities.location import GridKind
from dbat.storage import world_json
from dbat.storage.game_keys import help_entry
from dbat.util.asserts import nn
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, room_vnum, trig_vnum

_FIXTURES = (admin_site_fixture,)
EL = "element-6066-11e4-a52e-4f735466cecf"  # (WebDriver's key for an element)

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(not (shutil.which("geckodriver") and shutil.which("firefox")), reason="no Firefox to drive"),
]

AREA = {"format": 1, "number": 2, "name": "The Test Plains", "zone": 4, "destination": [1, 1, 0],
        "shapes": [{"kind": "round", "centre": [0, 1, 0], "reach": {"north": 3, "east": 2}, "sector": "forest"}],
        "overrides": [{"at": [1, 1, 0], "name": "A rock", "exits": {"north": None}}]}  # fmt: skip


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Browser:
    def __init__(self, shots: Path) -> None:
        self.shots = shots
        self.port = _free_port()
        self.driver = subprocess.Popen(
            ["geckodriver", "--port", str(self.port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{self.port}", timeout=60, trust_env=False)
        for _ in range(100):
            try:
                self.http.get("/status")
                break
            except httpx.HTTPError:
                time.sleep(0.1)
        made = self.http.post(
            "/session",
            json={
                "capabilities": {
                    "alwaysMatch": {"moz:firefoxOptions": {"args": ["-headless", "-width", "1280", "-height", "1000"]}}
                }
            },
        ).json()
        self.session = made["value"]["sessionId"]

    def cmd(self, method: str, path: str, body: Any = None) -> Any:
        r = self.http.request(method, f"/session/{self.session}{path}", json=body)
        value = r.json()["value"]
        if r.status_code != 200:
            raise RuntimeError(f"{path}: {value}")
        return value

    def go(self, url: str) -> None:
        self.cmd("POST", "/url", {"url": url})

    def find(self, css: str, wait: float = 10) -> str:
        until = time.time() + wait
        while True:
            try:
                v = self.cmd("POST", "/element", {"using": "css selector", "value": css})
                return v[EL]
            except RuntimeError:
                if time.time() > until:
                    raise
                time.sleep(0.2)

    def type(self, css: str, text: str) -> None:
        self.cmd("POST", f"/element/{self.find(css)}/value", {"text": text})

    def click(self, css: str) -> None:
        self.cmd("POST", f"/element/{self.find(css)}/click", {})

    def js(self, script: str, *args: Any) -> Any:
        return self.cmd("POST", "/execute/sync", {"script": script, "args": list(args)})

    def js_async(self, script: str, *args: Any) -> Any:
        return self.cmd("POST", "/execute/async", {"script": script, "args": list(args)})

    def click_at(self, css: str, dx: int, dy: int) -> None:
        """A click (dx, dy) pixels from the middle of an element."""
        here = {"type": "pointerMove", "origin": {EL: self.find(css)}, "x": dx, "y": dy}
        presses = [here, {"type": "pointerDown", "button": 0}, {"type": "pointerUp", "button": 0}]
        mouse = {"type": "pointer", "id": "mouse", "parameters": {"pointerType": "mouse"}, "actions": presses}
        self.cmd("POST", "/actions", {"actions": [mouse]})

    def text_of(self, css: str) -> str:
        return self.js("const e = document.querySelector(arguments[0]); return e ? e.textContent : null;", css)

    def wait_text(self, css: str, want: str, wait: float = 10) -> str:
        until = time.time() + wait
        while True:
            got = self.text_of(css) or ""
            if want in got or time.time() > until:
                return got
            time.sleep(0.2)

    def shot(self, name: str) -> None:
        (self.shots / f"{name}.png").write_bytes(base64.b64decode(self.cmd("GET", "/screenshot")))

    def close(self) -> None:
        try:
            self.http.delete(f"/session/{self.session}")
        finally:
            with contextlib.suppress(OSError):
                self.driver.terminate()
            with contextlib.suppress(Exception):
                self.driver.wait(10)


def _click_tile(b: Browser, x: int, y: int) -> None:
    """A click on the map, in the middle of the tile at (x, y) of the level shown."""
    b.js("document.querySelector('canvas.area-map').scrollIntoView({block: 'center'})")
    view = b.js("const c = document.querySelector('canvas.area-map');"
                "return {...c.dataset, shown: c.getBoundingClientRect().width / c.width}")  # fmt: skip
    pixels = float(view["scale"]) * view["shown"]  # (a tile's width, as shown)
    b.click_at("canvas.area-map", round((x - float(view["cx"])) * pixels),
               round((float(view["cy"]) - y) * pixels))  # fmt: skip


def _sign_in(b: Browser, root: str, name: str) -> None:
    b.go(f"{root}/admin/")
    b.type("input[name=name]", name)
    b.type("input[name=password]", PASSWORD)
    b.click("button[type=submit]")
    assert b.wait_text("main h1", "Zones") == "Zones"


def test_the_page_in_firefox(admin_site: AdminSite, tmp_path: Path) -> None:
    g = admin_site.served.g
    world_json.area_loads(g, "areas/2.json", json.dumps(AREA))
    g.next_area = 3
    original = nn(g.room(room_vnum(409))).name

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            b.go(f"{root}/admin/")
            b.type("input[name=name]", "Player")
            b.type("input[name=password]", PASSWORD)
            b.click("button[type=submit]")
            assert "isn't staff" in b.wait_text("main", "isn't staff")

            b.type("input[name=name]", "Boss")
            b.type("input[name=password]", PASSWORD)
            b.click("button[type=submit]")
            assert b.wait_text("main h1", "Zones") == "Zones"
            assert "Fixture Elsewhere" in b.wait_text("main table", "Fixture Elsewhere")
            assert "Boss (Implementor)" in nn(b.text_of("#who"))
            b.shot("1-zones")
            rows = "return [...document.querySelectorAll('main tbody tr')].map((r) => r.cells[0].textContent)"
            numbers = b.js(rows)
            assert numbers.index("6") == numbers.index("5") + 1  # (Fixture Town (Earth) under Earth, the planet)
            assert "planet earth" in b.js("return document.querySelector('main tbody tr:nth-child(4)').textContent")
            b.js(
                "[...document.querySelectorAll('main tbody tr')].find((r) => r.cells[0].textContent === '5')"
                ".querySelector('button.fold').click()"
            )
            assert "6" not in b.js(rows) and "7" in b.js(rows)  # (folded away)
            b.go(f"{root}/admin/#/zone/6")
            assert "Zones \u203a 5 Earth" in b.wait_text("main p", "Zones \u203a 5 Earth")
            b.go(f"{root}/admin/#/zone/5")
            assert "Fixture Town (Earth)" in b.wait_text("main ul", "Fixture Town (Earth)")

            b.go(f"{root}/admin/#/zone/4")
            assert b.wait_text("main h1", "Zone 4").startswith("Zone 4: ")
            b.find("input[name='root[name]']")
            assert "Hard-coded Room 409" in b.wait_text("main", "Hard-coded Room 409")
            b.shot("2-zone")

            b.go(f"{root}/admin/#/room/409")
            assert b.wait_text("main h1", "Room 409").startswith("Room 409: ")
            name = b.find("input[name='root[name]']")
            assert b.js("return document.querySelector(\"textarea[name='root[description]']\") !== null")
            b.cmd("POST", f"/element/{name}/clear", {})
            b.cmd("POST", f"/element/{name}/value", {"text": "Renamed in Firefox"})
            b.js("document.querySelector(\"input[name='root[name]']\").dispatchEvent(new Event('change'))")
            b.shot("3-room")
            b.click("button.primary")
            assert b.wait_text("#notice", "Saved") == "Saved."
            assert nn(g.room(room_vnum(409))).name == "Renamed in Firefox"

            entry = b.wait_text(".history", "change room #R409")  # (shown again after the save)
            assert "Boss — change room #R409 name" in entry  # (only the name: the rest as it was)
            b.click(".history button")
            assert b.wait_text("#notice", "Undone").startswith("Undone")
            assert nn(g.room(room_vnum(409))).name == original

            # copied to a new number (redit's Copy Room), without its resets
            b.click("button.copy")
            b.cmd("POST", "/alert/text", {"text": "450"})
            b.cmd("POST", "/alert/accept", {})
            assert b.wait_text("main h1", "Room 450").startswith("Room 450: ")
            copy = nn(g.room(room_vnum(450)))
            assert (copy.name, copy.resets) == (original, [])

            b.go(f"{root}/admin/#/area/2")
            assert b.wait_text("main h1", "Area 2") == "Area 2: The Test Plains"
            b.find("input[name='root[name]']")
            assert b.js("return document.querySelector(\"[name^='root[overrides]']\") === null")  # (on the map)
            headers = b.js("return [...document.querySelectorAll('.form *')].filter((e) => !e.children.length)"
                           ".map((e) => e.textContent.trim())")  # fmt: skip
            assert "x" in headers and "x 1" not in headers  # (a coordinate's)

            # the destination's tile, 1, 1, 0: its override
            def click_tile(x: int, y: int) -> None:
                _click_tile(b, x, y)

            click_tile(1, 1)
            assert b.wait_text(".tile h3", "Tile 1, 1, 0").startswith("Tile 1, 1, 0: Forest, from Shape 1, overridden")
            rock = b.find(".tile input[name='override[name]']")
            assert b.js("return arguments[0].value", {EL: rock}) == "A rock"
            b.cmd("POST", f"/element/{rock}/clear", {})
            b.cmd("POST", f"/element/{rock}/value", {"text": "A boulder"})
            b.js("arguments[0].dispatchEvent(new Event('change'))", {EL: rock})
            b.shot("4-area")
            b.click(".tile button.primary")
            assert b.wait_text("#notice", "Saved the override") == "Saved the override at 1, 1, 0."
            area = g.areas[2]
            assert nn(area.overrides[Coordinates(1, 1, 0)].name) == "A boulder"
            assert len(area.overrides) == 1

            # the tile to its east: no override, till one is made; then removed
            click_tile(2, 1)
            assert b.wait_text(".tile h3", "Tile 2, 1, 0") == "Tile 2, 1, 0: Forest, from Shape 1"
            b.click(".tile button")
            b.click(".tile button.primary")
            assert b.wait_text("#notice", "Saved the override") == "Saved the override at 2, 1, 0."
            assert Coordinates(2, 1, 0) in g.areas[2].overrides
            assert "overridden" in b.wait_text(".tile h3", "overridden")
            b.click(".tile button.danger")
            assert b.wait_text("#notice", "Removed") == "Removed the override at 2, 1, 0."
            assert list(g.areas[2].overrides) == [Coordinates(1, 1, 0)]
            assert "change area #A2 overrides" in b.wait_text(".history", "#A2 overrides")

            # zooming, and the levels
            scale = float(b.js("return document.querySelector('canvas.area-map').dataset.scale"))
            b.click(".map button[title='Zoom out']")
            assert float(b.js("return document.querySelector('canvas.area-map').dataset.scale")) == scale / 2
            b.click(".map button[title='The level above']")
            assert b.js("return document.querySelector('.map .level').value") == "1"
            b.shot("5-map")

            b.go(f"{root}/admin/#/history")
            assert "undo room #R409" in b.wait_text("main", "undo room")
            assert not b.text_of("#notice")  # nothing went wrong on the way
            b.click("#sign-out")
            assert b.wait_text("main h1", "Sign in") == "Sign in"
        finally:
            b.close()

    admin_site.run(client)


SHAPES = {"format": 1, "number": 3, "name": "Shapes", "zone": 4, "destination": [0, 0, 0],
          "shapes": [{"kind": "round", "centre": [0, 0, 0], "sector": "forest",
                      "reach": {"north": 4, "south": 2, "east": 5, "west": 3, "up": 1, "down": 2}},
                     {"centre": [2, 1, 0], "reach": {"north": 1, "east": 2, "south": 1}, "priority": 1,
                      "sector": "water"},
                     {"centre": [-2, -1, 0], "reach": {"east": 1, "west": 1, "north": 1, "south": 1, "up": 1},
                      "sector": "desert"},
                     {"kind": "round", "centre": [6, 3, -1], "reach": {"east": 3, "west": 3, "south": 2},
                      "sector": "hills"},
                     {"kind": "round", "centre": [0, 6, 0], "sector": "lava"},
                     {"centre": [9, -3, 0], "reach": {"west": 4, "north": 2, "down": 1}, "priority": -1,
                      "sector": "city"}],
          "overrides": [{"at": [0, 0, 0], "sector": "city"}, {"at": [1, 1, 0], "name": "No sector of its own"},
                        {"at": [20, 20, 1], "sector": "shop"}]}  # fmt: skip


def test_the_map_puts_tiles_where_the_game_does(admin_site: AdminSite, tmp_path: Path) -> None:
    """map.js's look() against Area.look and Area.shape_at, for every tile around some Shapes of each kind: reaching
    unevenly, not at all on an axis, overlapping by priority and by order; overrides with and without a sector; and an
    Area where every coordinate is a tile."""
    g = admin_site.served.g
    cases = [SHAPES, SHAPES | {"sector": "space"}]
    want: list[list[list[Any]]] = []
    for document in cases:
        area = world_json.area_from_document(g, world_json.AreaFile.model_validate(document))
        tiles: list[list[Any]] = []
        for z in range(-3, 3):
            for y in range(-6, 23):
                for x in range(-6, 22):
                    at = Coordinates(x, y, z)
                    look, shape = area.look(at), area.shape_at(at)
                    shapes = [i for i, s in enumerate(area.shapes) if s is shape]
                    tiles.append([None if look is None else look.sector.name.lower(), shapes[0] if shapes else -1,
                                  at in area.overrides])  # fmt: skip
        want.append(tiles)

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            b.go(f"{root}/admin/")
            got = b.js_async(
                """const [cases, done] = arguments;
                import("./map.js").then((m) => done(cases.map((area) => {
                  const overrides = m.overridesByKey(area);
                  const tiles = [];
                  for (let z = -3; z < 3; z++) for (let y = -6; y < 23; y++) for (let x = -6; x < 22; x++) {
                    const t = m.look(area, overrides, x, y, z);
                    const shape = m.shapeAt(area.shapes, x, y, z);
                    tiles.push(t ? [t.sector, t.shape, t.override >= 0] : [null, shape, false]);
                  }
                  return tiles;
                })), (e) => done(String(e)));""",
                cases,
            )
            assert isinstance(got, list), got
            for document, mine, theirs in zip(cases, cast("list[list[list[Any]]]", got), want, strict=True):
                wrong = [(i, m, t) for i, (m, t) in enumerate(zip(mine, theirs, strict=True)) if m != t]
                assert not wrong, (document.get("sector"), wrong[:5])
            assert sum(t[0] is not None for t in want[0]) > 100  # (enough tiles to mean something)
        finally:
            b.close()

    admin_site.run(client)


def test_prototypes_in_firefox(admin_site: AdminSite, tmp_path: Path) -> None:
    g = admin_site.served.g

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            _sign_in(b, root, "Probe")  # (a Builder: may look, not change)
            b.go(f"{root}/admin/#/prototypes")
            assert b.wait_text("main h1", "Prototypes") == "Prototypes"
            assert "Vehicle prototypes (0)" in b.wait_text("main", "Vehicle prototypes (0)")
            assert b.js("return document.querySelectorAll('main button').length") == 0
            b.click("#sign-out")

            _sign_in(b, root, "Boss")
            b.click("#nav a[href='#/prototypes']")
            b.wait_text("main h1", "Prototypes")
            b.click("main button:nth-of-type(1)")  # (the first: a new structure prototype)
            assert b.wait_text("main h1", "Structure prototype 1") == "Structure prototype 1: A new structure prototype"
            assert 1 in g.structure_prototypes
            b.go(f"{root}/admin/#/prototypes")
            assert "1: A new structure prototype" in b.wait_text("main ul", "A new structure prototype")
            buttons = b.js("return [...document.querySelectorAll('main button')].map((e) => e.textContent)")
            assert buttons == ["New structure prototype", "New vehicle prototype"]
            b.js("document.querySelectorAll('main button')[1].click()")
            assert b.wait_text("main h1", "Vehicle prototype 1") == "Vehicle prototype 1: A new vehicle prototype"
            assert g.vehicle_prototypes[1].controls == Coordinates(0, 0, 0)
            b.find("input[name='root[keywords]']")
            assert b.js("return document.querySelector(\"[name^='root[fuel]']\") !== null")

            _click_tile(b, 0, 0)
            assert b.wait_text(".tile h3", "Tile 0, 0, 0") == "Tile 0, 0, 0: Inside, from Shape 1"
            assert "as its Shape or the prototype makes it" in nn(b.text_of(".tile p"))
            b.click(".tile button")
            b.click(".tile button.primary")
            assert b.wait_text("#notice", "Saved the override") == "Saved the override at 0, 0, 0."
            assert list(g.vehicle_prototypes[1].overrides) == [Coordinates(0, 0, 0)]
            assert "overridden" in b.wait_text(".tile h3", "overridden")
            assert "change prototype #VP1 overrides" in b.wait_text(".history", "#VP1 overrides")
            b.shot("6-vehicle-prototype")
            assert not b.text_of("#notice") or "Saved" in nn(b.text_of("#notice"))
        finally:
            b.close()

    admin_site.run(client)


def test_structures_in_firefox(admin_site: AdminSite, tmp_path: Path) -> None:
    g = admin_site.served.g
    house = {"format": 1, "number": 1, "name": "A house", "keywords": "house", "short_description": "a little house",
             "shapes": [{"sector": "inside", "name": "A hall"}]}  # fmt: skip
    world_json.prototype_loads(g, GridKind.STRUCTURE, "1.json", json.dumps(house))
    g.structure_prototypes.next = 2

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            _sign_in(b, root, "Boss")
            b.click("#nav a[href='#/structures']")
            assert "Structures (0)" in b.wait_text("main", "Structures (0)")
            b.js("const answers = ['1', '300']; window.prompt = () => answers.shift();")
            b.click("main button:nth-of-type(1)")  # (a new Structure: of prototype 1, at room 300)
            assert b.wait_text("main h1", "Structure 1") == "Structure 1 (#S1)"
            assert g.structures[1].standing == g.at(300)
            b.find("input[name='root[standing]'], select[name='root[standing]']")
            b.js("const hatch = document.querySelector(\"select[name='root[hatch]']\");"
                 "hatch.value = 'open'; hatch.dispatchEvent(new Event('change'));")  # fmt: skip
            b.click("main button.primary")
            assert b.wait_text("#notice", "Saved") == "Saved."
            assert g.structures[1].hatch.value == "open"
            assert "change structure #S1" in b.wait_text(".history", "#S1")
            b.go(f"{root}/admin/#/structures")
            assert "1: a little house" in b.wait_text("main ul", "a little house")
            b.shot("7-structures")
        finally:
            b.close()

    admin_site.run(client)


def test_mobs_and_objects_in_firefox(admin_site: AdminSite, tmp_path: Path) -> None:
    g = admin_site.served.g

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            _sign_in(b, root, "Boss")
            b.go(f"{root}/admin/#/zone/3")
            b.wait_text("main h1", "Zone 3")
            b.click("main a[href='#/mobs/3']")
            assert b.wait_text("main h1", "Zone 3's mobs").startswith("Zone 3's mobs (")
            b.click("main a[href='#/mob/300']")
            assert b.wait_text("main h1", "Mob 300").startswith("Mob 300: ")
            assert (
                b.js("return document.querySelector(\"select[name='root[race]']\").value")
                == nn(g.mob_proto(mob_vnum(300))).race.key
            )
            field = b.find("input[name='root[short_description]']")
            b.cmd("POST", f"/element/{field}/clear", {})
            b.cmd("POST", f"/element/{field}/value", {"text": "a mob renamed in Firefox"})
            b.js("arguments[0].dispatchEvent(new Event('change'))", {EL: field})
            b.click("button.primary")
            assert b.wait_text("#notice", "Saved") == "Saved."
            assert nn(g.mob_proto(mob_vnum(300))).short_descr == "a mob renamed in Firefox"
            assert "Boss — change mob #M300 short_description" in b.wait_text(".history", "#M300")
            b.shot("8-mob")

            b.click("#nav a[href='#/objects']")
            assert b.wait_text("main h1", "Objects").startswith("Objects (")
            b.click("main .actions button")  # New object
            b.cmd("POST", "/alert/text", {"text": "353"})
            b.cmd("POST", "/alert/accept", {})
            assert b.wait_text("main h1", "Object 353") == "Object 353: a new object"
            assert b.wait_text("#notice", "made") == "Object 353 made."
            assert nn(g.obj_proto(obj_vnum(353))).short_description == "a new object"
            b.shot("9-object")
            b.find("input[name='root[values][grade]']")  # (an "other"'s values)
            b.js(
                "const s = document.querySelector(\"select[name='root[type]']\"); s.value = 'drink_container';"
                " s.dispatchEvent(new Event('change'))"
            )
            liquid = b.find("select[name='root[values][liquid]']")  # (made again: a drink container's)
            assert b.js("return document.querySelector(\"input[name='root[values][grade]']\")") is None
            b.js(
                "const s = arguments[0];"
                " const box = s.closest('[data-schemapath]').querySelector('.json-editor-opt-in');"
                " if (box && !box.checked) box.click(); s.value = 'beer'; s.dispatchEvent(new Event('change'))",
                {EL: liquid},
            )
            b.click("button.primary")
            assert b.wait_text("#notice", "Saved") == "Saved."
            made = nn(g.obj_proto(obj_vnum(353)))
            assert made.type_flag == ItemType.DRINK_CONTAINER and made.value[VAL_DRINKCON_LIQUID] == Liquid.BEER.id
            b.js("document.querySelector(\"select[name='root[values][liquid]']\").scrollIntoView()")
            b.shot("9-object-values")
            b.click("button.danger")
            b.cmd("POST", "/alert/accept", {})
            assert b.wait_text("main h1", "Objects (").startswith("Objects (")  # (back to the list)
            assert b.wait_text("#notice", "Deleted") == "Deleted object 353."
            assert g.obj_proto(obj_vnum(353)) is None
        finally:
            b.close()

    admin_site.run(client)


def test_shops_guilds_and_triggers_in_firefox(admin_site: AdminSite, tmp_path: Path) -> None:
    g = admin_site.served.g

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            _sign_in(b, root, "Boss")
            b.go(f"{root}/admin/#/zone/3")
            b.wait_text("main h1", "Zone 3")
            b.click("main a[href='#/triggers/3']")
            assert b.wait_text("main h1", "Zone 3's triggers").startswith("Zone 3's triggers (")
            b.click("main a[href='#/trigger/300']")
            assert b.wait_text("main h1", "Trigger 300").startswith("Trigger 300: ")
            assert b.js("return document.querySelector(\"textarea[name='root[script]']\") !== null")
            field = b.find("input[name='root[name]']")
            b.cmd("POST", f"/element/{field}/clear", {})
            b.cmd("POST", f"/element/{field}/value", {"text": "renamed in Firefox"})
            b.js("arguments[0].dispatchEvent(new Event('change'))", {EL: field})
            b.click("button.primary")
            assert b.wait_text("#notice", "Saved") == "Saved."
            assert nn(g.trigger_prototypes.find(trig_vnum(300))).name == "renamed in Firefox"
            b.shot("10-trigger")

            b.click("#nav a[href='#/shops']")
            b.click("main a[href='#/shop/300']")
            assert b.wait_text("main h1", "Shop 300") == "Shop 300: kept by mob 301"
            b.shot("11-shop")

            b.click("#nav a[href='#/guilds']")
            assert b.wait_text("main h1", "Guilds").startswith("Guilds (")
            b.click("main .actions button")  # New guild
            b.cmd("POST", "/alert/text", {"text": "301"})
            b.cmd("POST", "/alert/accept", {})
            assert b.wait_text("main h1", "Guild 301") == "Guild 301: no master"
            assert nn(g.guild(guild_vnum(301))).charge == 1.0
            b.shot("12-guild")
        finally:
            b.close()

    admin_site.run(client)


def test_help_socials_and_assemblies_in_firefox(admin_site: AdminSite, tmp_path: Path) -> None:
    g = admin_site.served.g

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            _sign_in(b, root, "Boss")
            b.click("#nav a[href='#/help']")
            assert b.wait_text("main h1", "Help (") == "Help (1)"
            b.click("main .actions button")  # New help entry
            b.cmd("POST", "/alert/text", {"text": '"great wyrms" dragons'})
            b.cmd("POST", "/alert/accept", {})
            assert b.wait_text("main h1", "Help entry great wyrms") == 'Help entry great wyrms: "GREAT WYRMS" DRAGONS'
            assert b.wait_text("#notice", "made") == "Help entry great wyrms made."
            text = b.find("textarea[name='root[text]']")
            b.cmd("POST", f"/element/{text}/clear", {})
            b.cmd("POST", f"/element/{text}/value", {"text": "They are large."})
            b.js("arguments[0].dispatchEvent(new Event('change'))", {EL: text})
            b.click("button.primary")
            assert b.wait_text("#notice", "Saved") == "Saved."
            assert "They are large." in nn(help_entry(g, "great wyrms")).entry
            assert "change help help:great wyrms" in b.wait_text(".history", "help:great wyrms")
            b.shot("13-help")

            b.click("#nav a[href='#/socials']")
            b.click("main a[href='#/social/nod']")
            assert b.wait_text("main h1", "Social nod") == "Social nod: nod"
            b.shot("14-social")

            b.click("#nav a[href='#/assemblies']")
            b.click("main a[href='#/assembly/300']")
            assert b.wait_text("main h1", "Assembly 300") == "Assembly 300: object 300"
            b.shot("15-assembly")
        finally:
            b.close()

    admin_site.run(client)


def test_config_and_text_pages_in_firefox(admin_site: AdminSite, tmp_path: Path) -> None:
    g = admin_site.served.g

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            _sign_in(b, root, "Boss")
            b.click("#nav a[href='#/config']")
            assert b.wait_text("main h1", "configuration") == "The game's configuration"
            ok = b.find("input[name='root[ok]']")
            b.cmd("POST", f"/element/{ok}/clear", {})
            b.cmd("POST", f"/element/{ok}/value", {"text": "Very well."})
            b.js("arguments[0].dispatchEvent(new Event('change'))", {EL: ok})
            b.click("button.primary")
            assert b.wait_text("#notice", "Saved") == "Saved."
            assert g.config_info.play.OK == "Very well.\r\n"
            assert "change config config" in b.wait_text(".history", "config")
            b.shot("16-config")

            b.click("#nav a[href='#/texts']")
            assert b.wait_text("main h1", "Text pages (") == "Text pages (9)"
            assert not b.js("return document.querySelector('main .actions button') !== null")  # (none made)
            b.click("main a[href='#/text/motd']")
            assert b.wait_text("main h1", "Text page motd") == "Text page motd"
            text = b.find("textarea[name='root[text]']")
            b.cmd("POST", f"/element/{text}/clear", {})
            b.cmd("POST", f"/element/{text}/value", {"text": "Welcome back."})
            b.js("arguments[0].dispatchEvent(new Event('change'))", {EL: text})
            b.click("button.primary")
            assert b.wait_text("#notice", "Saved") == "Saved."
            assert g.motd == "Welcome back."
            assert not b.js(
                "return [...document.querySelectorAll('main button')].some(x => x.textContent === 'Delete')"
            )
            b.shot("17-text")
        finally:
            b.close()

    admin_site.run(client)


def test_houses_and_live_objects_in_firefox(admin_site: AdminSite, tmp_path: Path) -> None:
    g = admin_site.served.g

    def client(c: httpx.Client) -> None:
        root = str(c.base_url).removesuffix("/api/v1/")
        b = Browser(tmp_path)
        try:
            _sign_in(b, root, "Boss")
            b.click("#nav a[href='#/houses']")
            assert b.wait_text("main h1", "Houses (") == "Houses (0)"
            b.click("main .actions button")  # New house
            b.cmd("POST", "/alert/text", {"text": "300"})
            b.cmd("POST", "/alert/accept", {})
            assert b.wait_text("main h1", "House 300") == "House 300: private, owner nobody"
            assert b.wait_text("#notice", "made") == "House 300 made."
            assert g.house(room_vnum(300)) is not None
            assert not b.js("return document.querySelector('button.copy') !== null")  # (made in its room, not copied)
            assert "null" not in b.js("return document.querySelector('main').innerText")
            b.shot("18-house")

            b.click("#nav a[href='#/live_objects']")
            assert b.wait_text("main h1", "Objects in the game (").startswith("Objects in the game (")
            thing = next(o for o in g.each_object() if o.short_description == "thing number 35")
            b.click(f"main a[href='#/live/{thing.id}']")
            assert b.wait_text("main h1", "Object in the game") == f"Object in the game {thing.id}: thing number 35"
            assert b.js("return document.querySelector(\"input[name='root[number]']\").disabled")
            b.shot("19-live-object")
        finally:
            b.close()

    admin_site.run(client)
