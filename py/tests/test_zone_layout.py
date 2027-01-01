"""The zone layout (dbat/migrate/layout.py): read and checked, and where it puts every room and Area, on documents
made by hand.

The world: old zone 1 (planet "earth") has the Dojo's rooms 10-12 in a row east, 13 east of 12 (unnamed), 14 east of
13 through a door, and 15 east of 14; old zone 2 (in 1) has the Shop's rooms 20-21, 22 east of 21 (unnamed), and
23 northeast of 13 and north of 22 (unnamed: two steps from each place); old zone 3 (in 1) has room 30, whose one-way
exit up leads to 15; zone 4 has no rooms. Area "The Yard" is zone 1's, Area "Empty" zone 4's."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest
from zone_world import room, world, zone

from dbat.migrate.layout import Layout, LayoutError, LayoutZone, PlacePick, plan, read_layout
from dbat.migrate.zones import study, zones_text
from dbat.storage.content_json import MobPrototypeFile, TriggerPrototypeFile
from dbat.storage.world_json import ExitFile, MobFile, ZoneFile


def _layout(text: str, tmp_path: Path) -> Layout:
    path = tmp_path / "zones.toml"
    path.write_text(text, encoding="utf-8")
    return read_layout(path)


LAYOUT = """
leftovers = 500

[[zone]]
number = 100
name = "Earth"
planet = "earth"

  [[zone.zone]]
  number = 110
  name = "The Dojo"
  places = ["The Dojo"]
  connected = true
  areas = ["The Yard"]

  [[zone.zone]]
  number = 120
  name = "The Shop"
  places = ["the shop"]
  connected = true
"""


def test_rooms_go_by_place_then_by_connection_then_by_old_zone(tmp_path: Path) -> None:
    done = plan(_layout(LAYOUT, tmp_path), world())
    assert done, done.problems
    assert {n: (done.zone_of[n], done.how[n]) for n in (10, 11, 12, 20, 21)} == {
        10: (110, "place"),
        11: (110, "place"),
        12: (110, "place"),
        20: (120, "place"),
        21: (120, "place"),
    }  # (colour codes and case aside)
    assert (done.zone_of[13], done.how[13]) == (110, "connection")
    assert (done.zone_of[22], done.how[22]) == (120, "connection")
    assert done.zone_of[23] == 110  # (two steps from each: the first in the file)
    assert done.how[14] == done.how[15] == "leftover" and done.zone_of[14] == done.zone_of[15]  # (the door stops it)
    assert done.how[30] == "leftover" and done.zone_of[30] != done.zone_of[14]  # (by old zone)
    names = {z.number: z.name for z in done.leftovers}
    assert (
        names[done.zone_of[14]] == "Unsorted: Earth: Dojo and more" and names[done.zone_of[30]] == "Unsorted: Hermitage"
    )
    assert min(names) == 500 and done.leftover_parent[done.zone_of[30]] == 100  # (under its old planet's zone)
    assert done.area_zone == {1: 110, 2: next(n for n, name in names.items() if name == "Unsorted: Nothing")}
    assert done.moved()[1] == {110: 4, done.zone_of[14]: 2}


def test_no_layout_is_an_empty_one(tmp_path: Path) -> None:
    assert read_layout(tmp_path / "none.toml") == Layout()


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("[[zone]]\nnumber = 1\nname = 'A'\n[[zone]]\nnumber = 1\nname = 'B'\n", "number 1 is A's too"),
        (
            "[[zone]]\nnumber = 1\nname = 'A'\nnumbers = [10, 19]\n"
            "[[zone]]\nnumber = 2\nname = 'B'\nnumbers = [15, 30]\n",
            "its numbers 15-30 overlap zone 1 (A)'s 10-19",
        ),
        ("[[zone]]\nnumber = 1\nname = 'A'\nnumbers = [19, 10]\n", "its numbers 19-10 run backwards"),
        ("[[zone]]\nnumber = 1\nname = 'A'\nplace = ['x']\n", "zone.0.place: Extra inputs are not permitted"),
        ("[[zone]\n", "zones.toml: "),
        (
            "[[zone]]\nnumber = 1\nname = 'A'\nrooms = ['10-12']\n[[zone]]\nnumber = 2\nname = 'B'\nrooms = [11]\n",
            "zone 2 (B): room 11 is zone 1's too",
        ),
        ("[[zone]]\nnumber = 1\nname = 'A'\nrooms = ['12-10', 'x']\n", "'12-10' in its rooms is neither"),
    ],
)
def test_a_layout_wrong_by_itself_is_refused(tmp_path: Path, text: str, problem: str) -> None:
    with pytest.raises(LayoutError) as e:
        _layout(text, tmp_path)
    assert any(problem in p for p in e.value.problems), e.value.problems


def test_rooms_by_hand_go_first() -> None:
    dojo = LayoutZone(number=110, name="The Dojo", places=["The Dojo"])
    shed = LayoutZone(number=120, name="The Shed", rooms=[11, "14-15"], places=[PlacePick(place="The Dojo", room=12)])
    done = plan(Layout(zone=[dojo, shed]), world())
    assert done, done.problems  # (the pick's group holds 11, by hand: not the Shed's twice; the Dojo's name takes none)
    assert {n: (done.zone_of[n], done.how[n]) for n in (10, 11, 12, 14, 15)} == {
        10: (120, "place"),
        11: (120, "hand"),
        12: (120, "place"),
        14: (120, "hand"),
        15: (120, "hand"),
    }


def test_a_room_by_hand_that_isnt_in_the_world_is_refused() -> None:
    layout = Layout(zone=[LayoutZone(number=1, name="A", rooms=[10, "40-42", 44])])
    assert plan(layout, world()).problems == ["zone 1 (A): rooms 40-42, 44 aren't in the world"]


def test_a_layout_wrong_for_the_world_is_refused() -> None:
    layout = Layout(
        zone=[
            LayoutZone(number=1, name="A", planet="pluto", places=["The Dojo", "Atlantis"], areas=["Nowhere"]),
            LayoutZone(number=2, name="B", places=["the dojo"]),
        ]
    )
    problems = plan(layout, world()).problems
    assert "zone 1 (A): there is no planet 'pluto'" in problems
    assert "zone 1 (A): no room is of place 'Atlantis'" in problems
    assert "zone 2 (B): place 'the dojo' is zone 1's too" in problems
    assert "there is no Area 'nowhere'" in problems


def test_what_the_move_changes_is_listed() -> None:
    """The Dojo and the Shop made one zone: a message echoed once into each old zone is now heard twice in one; a
    STAY_ZONE mob reset in the Dojo has a bigger zone; an echo from a computed room is where it runs."""
    made = world()
    zones = cast("list[ZoneFile]", made["zones"])
    dojo = next(r for r in zones[0].rooms if r.number == 10)
    dojo.resets = [MobFile.model_construct(do="load_mob", mob=7)]
    made["triggers"] = [TriggerPrototypeFile(number=5, name="@YCrier@n", attach="object", script=(
        "wzoneecho 10 @RThe market opens!@n\nwzoneecho 20 The market opens!\n%zoneecho% %self.vnum% Hi"))]  # fmt: skip
    made["mobs"] = [MobPrototypeFile.model_construct(number=7, flags=["stay_zone"])]
    town = LayoutZone(number=110, name="Town", places=["The Dojo", "The Shop"], grows=True, lifespan=9)
    layout = Layout(zone=[LayoutZone(number=100, name="Earth", planet="earth", zone=[town])])
    done = study(layout, made)
    assert done, done.planned.problems
    assert done.repeated == [
        "trigger 5 (Crier): 'The market opens!', heard 2 times in zone 110 (Town), once from each of zones 1, 2"
    ]
    assert any(e.endswith(": where it runs") for e in done.echoes)
    assert any("zone 1 (Earth: Dojo and more, 6 rooms) -> zone 110 (Town, " in e for e in done.echoes)
    assert len(done.stay_zone) == 1 and done.stay_zone[0].startswith("zone 110 (Town, ")
    assert done.retimed[10].startswith("room 10's resets ran every 5 minutes, reset mode 2; zone 110's run every 9")
    text = "\n".join(zones_text(done))
    assert "Messages now heard more than once in one zone" in text and "      110 Town: " in text


def test_connection_never_crosses_a_planets_edge() -> None:
    """Room 13, beside the Dojo, made Vegeta's: the Dojo (its rooms on Earth) doesn't grow into it, nor through it to
    23."""
    made = world()
    zones = cast("list[ZoneFile]", made["zones"])
    lane = next(r for r in zones[0].rooms if r.number == 13)
    zones[0].rooms.remove(lane)
    zones.append(zone(5, "Vegeta", [lane], planet="vegeta"))
    dojo = LayoutZone(number=110, name="The Dojo", places=["The Dojo"], grows=True)
    done = plan(Layout(zone=[LayoutZone(number=100, name="Earth", planet="earth", zone=[dojo])]), made)
    assert done, done.problems
    assert done.how[13] == "leftover" and done.how[23] == "leftover"


def test_a_place_in_separate_groups_is_picked_by_a_room() -> None:
    """Rooms 30 and 31 (old zone 3) named the Dojo's too, joined to each other by a door but to none of its rooms: a
    second group. The pick by room 31 takes it, the plain name the rest; the try lists the place's two groups."""
    made = world()
    zones = cast("list[ZoneFile]", made["zones"])
    hut = zones[2].rooms[0]
    hut.name = "The Dojo: Annex"
    annex = room(31, "The Dojo: Back Annex")
    hut.exits["north"] = ExitFile(to=31, door=True)  # (a door still joins a group)
    zones[2].rooms.append(annex)
    annexe = LayoutZone(number=130, name="The Old Dojo", places=[PlacePick(place="the dojo", room=31)])
    dojo = LayoutZone(number=110, name="The Dojo", places=["The Dojo"])
    done = plan(Layout(zone=[LayoutZone(number=100, name="Earth", planet="earth", zone=[dojo, annexe])]), made)
    assert done, done.problems
    assert {n: done.zone_of[n] for n in (10, 11, 12, 30, 31)} == {10: 110, 11: 110, 12: 110, 30: 130, 31: 130}
    split = study(Layout(zone=[LayoutZone(number=100, name="Earth", planet="earth", zone=[dojo])]), made).split
    assert split == ["The Dojo: 2 groups: rooms 10-12 (3) -> zone 110; rooms 30-31 (2) -> zone 110"]


def test_a_pick_wrong_for_the_world_is_refused() -> None:
    picks = [PlacePick(place="The Dojo", room=20), PlacePick(place="The Dojo", room=10)]
    twice = LayoutZone(number=2, name="B", places=[PlacePick(place="The Dojo", room=11)])
    problems = plan(Layout(zone=[LayoutZone(number=1, name="A", places=list(picks)), twice]), world()).problems
    assert problems == [
        "zone 1 (A): room 20 isn't of place 'The Dojo'",
        "zone 2 (B): place 'The Dojo''s group of room 11 is zone 1's too",
    ]
