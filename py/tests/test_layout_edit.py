"""Editing the zone layout's file (dbat/migrate/layout_edit.py): each edit keeps what was written by hand, reads back
as the layout it says, gives rooms in the most lasting form, and a wrong one leaves the file as it was. On the world of
tests/zone_world.py, with its room 30 renamed "The Dojo: Hut", so the Dojo comes in two groups (10-12 and 30)."""

from __future__ import annotations

import tomllib
from typing import Any, cast

import pytest
from zone_world import world

from dbat.migrate.layout import LayoutError, PlacePick, parse_layout, plan
from dbat.migrate.layout_edit import EDITS, Known, LayoutDocument, room_runs
from dbat.storage.world_json import ZoneFile

FILE = """# Andrew's layout
leftovers = 500

[[zone]]
number = 100
name = "Earth"  # the planet's zone
planet = "earth"

  [[zone.zone]]
  number = 110
  name = "The Dojo"
  # the dojo, by place
  places = ["The Dojo"]
  connected = true

  [[zone.zone]]
  number = 120
  name = "The Shop"
  places = ["The Shop"]
  rooms = [13, "14-15"]

[[zone]]
number = 200
name = "Elsewhere"
"""


def _documents() -> dict[Any, Any]:
    made = world()
    zones = cast("list[ZoneFile]", made["zones"])
    hermitage = zones[2]
    hut = hermitage.rooms[0].model_copy(update={"name": "The Dojo: Hut"})
    zones[2] = hermitage.model_copy(update={"rooms": [hut]})
    return made


def _known() -> Known:
    return Known.of(cast("list[ZoneFile]", _documents()["zones"]))


def _edit(doc: LayoutDocument, *edits: dict[str, Any]) -> None:
    doc.apply(EDITS.validate_python(list(edits)), _known())


def _zone(doc: LayoutDocument, number: int) -> dict[str, Any]:
    def walk(zones: list[dict[str, Any]]) -> dict[str, Any] | None:
        for z in zones:
            if z["number"] == number:
                return z
            if (inner := walk(z.get("zone", []))) is not None:
                return inner
        return None

    found = walk(tomllib.loads(doc.text()).get("zone", []))
    assert found is not None
    return found


def test_runs() -> None:
    assert room_runs({1, 2, 3, 5, 7, 8, 9, 10}) == ["1-3", 5, "7-10"]
    assert room_runs([4, 5]) == [4, 5]


def test_the_comments_stay_and_it_reads_back() -> None:
    doc = LayoutDocument(FILE)
    _edit(doc, {"do": "set", "zone": 120, "values": {"lifespan": 10, "connected": True}})
    text = doc.text()
    for comment in ("# Andrew's layout", '"Earth"  # the planet\'s zone', "  # the dojo, by place"):
        assert comment in text
    assert parse_layout(text) == doc.layout
    shop = doc.layout.zone[0].zone[1]
    assert (shop.lifespan, shop.grows) == (10, True)
    _edit(doc, {"do": "set", "zone": 120, "values": {"lifespan": None}})
    assert "lifespan" not in _zone(doc, 120)


def test_a_whole_place_moves_plainly() -> None:
    doc = LayoutDocument(FILE)
    _edit(doc, {"do": "give", "rooms": [10, 11, 12, 30], "to": 200})
    assert _zone(doc, 200)["places"] == ["The Dojo"]
    assert "places" not in _zone(doc, 110)
    assert plan(doc.layout, _documents()).zone_of[30] == 200


def test_a_group_of_a_place_is_picked_and_the_rest_by_hand() -> None:
    doc = LayoutDocument(FILE)
    _edit(doc, {"do": "give", "rooms": [30, 14, 22], "to": 200})
    elsewhere = _zone(doc, 200)
    assert elsewhere["places"] == [{"place": "The Dojo", "room": 30}]
    assert elsewhere["rooms"] == [14, 22]
    assert _zone(doc, 120)["rooms"] == [13, 15]  # (taken out of the Shop's)
    done = plan(doc.layout, _documents())
    assert (done.zone_of[30], done.how[30]) == (200, "place")
    assert (done.zone_of[14], done.how[14]) == (200, "hand")
    assert done.zone_of[10] == 110  # (the Dojo's other group stays)
    # given back: the pick goes, and the Dojo's plain name takes it again
    _edit(doc, {"do": "give", "rooms": [30], "to": 110})
    assert "places" not in _zone(doc, 200) and "places" in _zone(doc, 110)
    assert plan(doc.layout, _documents()).zone_of[30] == 110


def test_a_room_a_zone_has_by_place_isnt_written() -> None:
    doc = LayoutDocument(FILE)
    _edit(doc, {"do": "give", "rooms": [20], "to": 120})
    assert _zone(doc, 120)["rooms"] == [13, "14-15"]


def test_new_move_renumber_and_areas() -> None:
    doc = LayoutDocument(FILE)
    _edit(
        doc,
        {"do": "new", "number": 130, "name": "The Lane", "parent": 100, "rooms": [13, 23]},
        {"do": "move", "zone": 120, "parent": 200},
        {"do": "renumber", "zone": 200, "number": 300},
        {"do": "area", "area": "The Yard", "to": 130},
    )
    lane = _zone(doc, 130)
    assert (lane["name"], lane["rooms"], lane["areas"]) == ("The Lane", [13, 23], ["The Yard"])
    assert [z.number for z in doc.layout.zone[0].zone] == [110, 130]
    assert [z.number for z in doc.layout.zone[1].zone] == [120] and doc.layout.zone[1].number == 300
    assert "    [[zone.zone]]" not in doc.text() and "  [[zone.zone]]\n  number = 120" in doc.text()
    assert "\n\n  [[zone.zone]]\n  number = 130" in doc.text()  # (a blank line before each zone)
    done = plan(doc.layout, _documents())
    assert done.zone_of[13] == 130 and done.area_zone[1] == 130


def test_deleting_gives_the_rooms_up_or_frees_them() -> None:
    doc = LayoutDocument(FILE)
    _edit(doc, {"do": "delete", "zone": 120, "rooms": "parent"})
    earth = _zone(doc, 100)
    assert (earth["places"], earth["rooms"], [z["number"] for z in earth["zone"]]) == (
        ["The Shop"],
        ["13-15"],
        [110],
    )
    doc = LayoutDocument(FILE)
    _edit(doc, {"do": "delete", "zone": 100, "rooms": "free"})
    assert [z.number for z in doc.layout.zone] == [110, 120, 200]  # (the zones in it up a level, where it was)
    assert "  [[zone]]" not in doc.text() and "[[zone]]\nnumber = 110" in doc.text()


def test_drop_and_leftovers() -> None:
    doc = LayoutDocument(FILE)
    _edit(doc, {"do": "drop", "rooms": [14]}, {"do": "leftovers", "number": 700})
    assert _zone(doc, 120)["rooms"] == [13, 15] and doc.layout.leftovers == 700


@pytest.mark.parametrize(
    ("edit", "problem"),
    [
        ({"do": "give", "rooms": [10], "to": 999}, "there is no zone 999 in the layout"),
        ({"do": "renumber", "zone": 120, "number": 110}, "number 110 is The Dojo's too"),
        ({"do": "move", "zone": 100, "parent": 110}, "zone 100 can't go into zone 110: that is in it"),
        ({"do": "delete", "zone": 200, "rooms": "parent"}, "zone 200 is at the top"),
        ({"do": "set", "zone": 110, "values": {"colour": "red"}}, "'colour' isn't a setting"),
        ({"do": "set", "zone": 110, "values": {"lifespan": "ten"}}, "lifespan"),
    ],
)
def test_a_wrong_edit_leaves_the_file_alone(edit: dict[str, Any], problem: str) -> None:
    doc = LayoutDocument(FILE)
    with pytest.raises(LayoutError) as e:
        _edit(doc, {"do": "set", "zone": 110, "values": {"lifespan": 3}}, edit)
    assert any(problem in p for p in e.value.problems), e.value.problems
    assert doc.text() == FILE and doc.layout == parse_layout(FILE)


def test_the_pick_isnt_needed_for_the_zone_naming_the_place() -> None:
    doc = LayoutDocument(FILE)
    _edit(doc, {"do": "give", "rooms": [30], "to": 200}, {"do": "give", "rooms": [10, 11, 12], "to": 110})
    assert _zone(doc, 110)["places"] == ["The Dojo"]
    assert plan(doc.layout, _documents()).zone_of[10] == 110
    assert doc.layout.zone[1].places == [PlacePick(place="The Dojo", room=30)]
