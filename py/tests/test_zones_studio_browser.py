"""The zone studio's page in a browser (headless Firefox through geckodriver, as test_admin_browser.py), on the world of
tests/zone_world.py: the rooms of Earth shown, a box of them made a new zone, a flood added to it, a zone deleted and
the deletion undone, and the file saved. Skipped where Firefox or geckodriver isn't installed.

Screenshots of each step are left in the test's own temporary directory."""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

import httpx
import pytest
from test_admin_browser import EL, Browser, _free_port  # pyright: ignore[reportPrivateUsage]

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(not (shutil.which("geckodriver") and shutil.which("firefox")), reason="no Firefox to drive"),
]

KEY = "browser-key"
LAYOUT = """[[zone]]
number = 100
name = "Earth"
planet = "earth"

  [[zone.zone]]
  number = 120
  name = "The Shop"
  places = ["The Shop"]
"""


def _at(b: Browser, x: int, y: int) -> dict[str, Any]:
    """The WebDriver pointer move to the middle of the room at (x, y) of the level shown."""
    view = b.js("const c = document.querySelector('canvas.rooms-map'); c.scrollIntoView({block: 'center'});"
                "return {...c.dataset, shown: c.getBoundingClientRect().width / c.width}")  # fmt: skip
    pixels = float(view["scale"]) * view["shown"]
    return {"type": "pointerMove", "origin": {EL: b.find("canvas.rooms-map")},
            "x": round((x - float(view["cx"])) * pixels), "y": round((float(view["cy"]) - y) * pixels)}  # fmt: skip


def _shift_box(b: Browser, a: tuple[int, int], z: tuple[int, int]) -> None:
    pointer = [_at(b, *a), {"type": "pointerDown", "button": 0}, {**_at(b, *z), "duration": 200},
               {"type": "pointerUp", "button": 0}, {"type": "pause"}]  # fmt: skip
    keys = [{"type": "keyDown", "value": "\ue008"}, {"type": "pause"}, {"type": "pause"}, {"type": "pause"},
            {"type": "keyUp", "value": "\ue008"}]  # fmt: skip
    b.cmd("POST", "/actions", {"actions": [
        {"type": "key", "id": "keys", "actions": keys},
        {"type": "pointer", "id": "mouse", "parameters": {"pointerType": "mouse"}, "actions": pointer},
    ]})  # fmt: skip


def _click(b: Browser, x: int, y: int) -> None:
    moves = [_at(b, x, y), {"type": "pointerDown", "button": 0}, {"type": "pointerUp", "button": 0}]
    b.cmd("POST", "/actions", {"actions": [{"type": "pointer", "id": "mouse",
                                            "parameters": {"pointerType": "mouse"}, "actions": moves}]})  # fmt: skip


def _state(b: Browser) -> dict[str, Any]:
    return b.js_async("const done = arguments[arguments.length - 1];"
                      "fetch('/api/state', {headers: {'x-studio-key': arguments[0]}}).then(r => r.json()).then(done)",
                      KEY)  # fmt: skip


def _zone_in_tree(b: Browser, name: str) -> str:
    """The CSS for the zone of the tree named name (leftovers' "Unsorted: " left off)."""
    number = b.js("return [...document.querySelectorAll('#tree .zone')].find(e => e.textContent.replace("
                  "/^\\W*\\d+ (Unsorted: )?/, '').startsWith(arguments[0])).dataset.zone", name)  # fmt: skip
    return f'#tree .zone[data-zone="{number}"]'


def _drag(b: Browser, source: str, target: str) -> None:
    """A drag from one element onto another, as the page's events (a WebDriver mouse drag starts one in this Firefox,
    but never drops it, even on a page of two boxes)."""
    b.js("const from = document.querySelector(arguments[0]), onto = document.querySelector(arguments[1]);"
         "const dataTransfer = new DataTransfer();"
         "for (const [e, kind] of [[from, 'dragstart'], [onto, 'dragenter'], [onto, 'dragover'], [onto, 'drop'],"
         "                         [from, 'dragend']])"
         "  e.dispatchEvent(new DragEvent(kind, {bubbles: true, cancelable: true, dataTransfer}));",
         source, target)  # fmt: skip


def _answer(b: Browser, fields: dict[str, str]) -> None:
    for name, value in fields.items():
        b.js("const i = document.querySelector(`dialog [name=${arguments[0]}]`); i.value = arguments[1];", name, value)
    b.click("dialog button[value=ok]")


def test_the_studio_in_firefox(tmp_path: Path) -> None:
    layout = tmp_path / "zones.toml"
    layout.write_text(LAYOUT, encoding="utf-8")
    port = _free_port()
    server = subprocess.Popen([sys.executable, str(Path(__file__).with_name("studio_serving.py")), str(layout),
                               str(port), KEY], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # fmt: skip
    b: Browser | None = None
    try:
        for _ in range(100):
            try:
                httpx.get(f"http://127.0.0.1:{port}/studio/", trust_env=False)
                break
            except httpx.HTTPError:
                time.sleep(0.1)
        b = Browser(tmp_path)
        b.go(f"http://127.0.0.1:{port}/studio/#k={KEY}")
        assert b.wait_text("body", "The new zones")
        until = time.time() + 15
        while b.js("return document.body.dataset.ready") != "yes" and time.time() < until:
            time.sleep(0.2)
        assert "11 rooms" in b.wait_text("#scope-count", "11 rooms")  # (Earth: every room but none)
        b.shot("1-earth")
        # the Dojo's three rooms (0-2, 0), boxed, made a zone
        _shift_box(b, (0, 0), (2, 0))
        assert "3 rooms picked" in b.wait_text("#picked", "3 rooms picked")
        b.click("#new-from")
        _answer(b, {"name": "The Dojo", "number": "110", "parent": "100"})
        assert "110" in b.wait_text("#tree", "The Dojo")
        s = _state(b)
        assert (s["zone_of"]["10"], s["how"]["10"]) == (110, "place") and s["unsaved"]  # (a whole place: by place)
        b.shot("2-made")
        # a flood from the lane (3, 0), stopping at doors: 13 and what it reaches without one (the Dojo, 23, 22 and
        # the Shop's 21, not 14 behind the door), given to the Dojo: 21 a whole group of the Shop (20 isn't joined to
        # it), so a pick of it; the rest by hand
        _click(b, 3, 0)
        b.js("document.querySelector('#pick-mode').value = 'replace'")
        b.click("#flood")
        assert "reached" in b.wait_text("#notice", "reached")
        b.js("document.querySelector('#give-to').value = '110'")
        b.click("#give")
        assert "given to 110" in b.wait_text("#notice", "given to 110")
        s = _state(b)
        assert s["zone_of"]["13"] == 110 and s["how"]["13"] == "hand" and s["zone_of"]["14"] != 110
        # deleted, then undone
        b.js(
            "const z = [...document.querySelectorAll('#tree .zone')].find(e => e.dataset.zone === '110');"
            "if (!z.classList.contains('picked')) z.click();"
        )  # (a click on the zone picked unpicks it)
        b.click("#delete")
        _answer(b, {"rooms": "free"})
        assert "deleted" in b.wait_text("#notice", "deleted")
        assert _state(b)["zone_of"]["10"] != 110
        b.click("#undo")
        until = time.time() + 10
        while _state(b)["zone_of"]["10"] != 110 and time.time() < until:
            time.sleep(0.2)
        assert _state(b)["zone_of"]["10"] == 110
        b.shot("3-undone")
        # the tree: a click on a leftover says what it holds; dragged onto Earth, it is written into the layout there,
        # with its room by number
        hermitage = _zone_in_tree(b, "Hermitage")
        b.js("document.querySelector(arguments[0]).click()", hermitage)
        assert "A leftover" in b.wait_text("#tab-zone", "A leftover") and "1 room" in b.text_of("#tab-zone")
        b.js("document.querySelector(arguments[0]).click()", _zone_in_tree(b, "Earth"))
        assert "Zones in it120 The Shop" in b.wait_text("#tab-zone", "Zones in it")  # (the lists, as elements)
        b.js("document.querySelector(arguments[0]).click()", hermitage)
        _drag(b, hermitage, _zone_in_tree(b, "Earth"))
        assert "is in 100 Earth now" in b.wait_text("#notice", "is in 100 Earth now")
        kept = next(z for z in _state(b)["zones"] if z["name"] == "Hermitage")
        assert (kept["leftover"], kept["parent"], kept["rooms"]) == (False, 100, 1)
        b.shot("4-dragged")
        b.click("#save")
        assert "Saved" in b.wait_text("#notice", "Saved")
        saved = tomllib.loads(layout.read_text(encoding="utf-8"))
        dojo = next(z for z in saved["zone"][0]["zone"] if z["number"] == 110)
        assert dojo["places"] == ["The Dojo", {"place": "The Shop", "room": 21}] and dojo["rooms"] == [13, 22, 23]
        hut = next(z for z in saved["zone"][0]["zone"] if z["name"] == "Hermitage")
        assert hut["rooms"] == [30]
        assert (tmp_path / "zones.toml.bak").read_text(encoding="utf-8") == LAYOUT
    finally:
        if b is not None:
            b.close()
        server.terminate()
        server.wait(10)
