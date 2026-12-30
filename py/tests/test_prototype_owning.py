"""Prototypes belong to no zone (the regions plan's W2): a Builder or higher may edit any mob, object, trigger, shop or
guild; each is saved by itself, listed as unsaved by its number; their files come out a hundred numbers a file; a zone
counts its rooms and Areas. And (Andrew's watch item) a zone that holds only an Area still ages and resets its tiles,
as a zone of rooms does."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from dbat.consts import AdminLevel, ConnectionState, PrefFlag, Sector
from dbat.entities import Character
from dbat.entities.areas import Coordinates, TileOverride
from dbat.entities.flags import set_flag
from dbat.entities.resets import LoadMob
from dbat.harness import th
from dbat.storage import world_json
from dbat.storage.content_json import MobPrototypeFile
from dbat.structs import GameWorld
from dbat.systems.zone_reset import zone_update
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, vnum_range, zone_vnum

C = Coordinates
WILDS, EMPTY = 90, 91  # (zones the fixture hasn't)


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def _builder(g: GameWorld, name: str, level: AdminLevel, own: int | None = None) -> Character:
    ch = th.th_player(g, name, level)
    ch.olc_zone = None if own is None else zone_vnum(own)
    ch.leave()
    ch.put_at(g.at(300))
    th.th_take_output(ch)
    return ch


def _type(ch: Character, *lines: str) -> str:
    th.th_take_output(ch)
    for line in lines:
        th.th_type(ch, line)
    return th.th_output(ch)


def _stored_alignment(g: GameWorld, n: int) -> int:
    doc = g.world_store.get("mobs", n)
    assert isinstance(doc, MobPrototypeFile)
    return doc.alignment


def test_a_builder_edits_any_prototype_but_only_their_own_zones_rooms(world: GameWorld) -> None:
    g = world
    ch = _builder(g, "Mason", AdminLevel.BUILDER, own=4)  # (zone 3 holds 300: not theirs)
    assert not ch.can_edit_zone(g.zone(zone_vnum(3)))
    before = nn(g.mob_proto(mob_vnum(300))).alignment
    _type(ch, "medit 300", "7", str(before + 10), "q", "y")
    assert nn(g.mob_proto(mob_vnum(300))).alignment == before + 10
    for line in ("oedit 301", "trigedit 300", "sedit 300", "gedit 300"):
        _type(ch, line)
        assert nn(ch.desc).state is not ConnectionState.PLAYING, line
        while nn(ch.desc).state is not ConnectionState.PLAYING:  # (out again, saving nothing)
            th.th_type(ch, "q")
            th.th_type(ch, "n")
    assert "You do not have permission to edit zone 3." in _type(ch, "redit 300")


def test_one_below_builder_is_refused(world: GameWorld) -> None:
    g = world
    ch = _builder(g, "Watcher", AdminLevel.IMMORTAL)
    assert not ch.can_edit_prototype()
    out = _type(ch, "medit 300")
    assert out == "You do not have permission to edit mobs, objects, triggers, shops or guilds.\r\n"
    assert nn(ch.desc).state is ConnectionState.PLAYING


def test_each_is_saved_by_itself_and_listed_by_its_number(world: GameWorld) -> None:
    g = world
    g.config_info.operation.auto_save_olc = False
    ch = _builder(g, "Mason", AdminLevel.BUILDER)
    stored = _stored_alignment(g, 300)
    assert "Mobile saved to memory." in _type(ch, "medit 300", "7", str(stored + 5), "q", "y")
    assert _stored_alignment(g, 300) == stored  # (not yet)
    assert " - mobile 300." in _type(ch, "olc")
    nn(g.mob_proto(mob_vnum(301))).alignment += 3  # (changed, but not by an editor: not listed, not written)
    other = _stored_alignment(g, 301)
    assert "Saving all unsaved mobiles." in _type(ch, "medit save")
    assert _stored_alignment(g, 300) == stored + 5 and _stored_alignment(g, 301) == other
    assert "All world files are up to date." in _type(ch, "olc")


def test_a_prototype_numbered_in_no_zones_range(world: GameWorld) -> None:
    g = world
    assert g.zone_holding(150000) is None
    ch = _builder(g, "Mason", AdminLevel.BUILDER)
    _type(ch, "medit 150000", "7", "1", "q", "y")
    assert g.mob_proto(mob_vnum(150000)) is not None and g.world_store.get("mobs", 150000) is not None


def test_a_number_too_big_for_any_prototype(world: GameWorld) -> None:
    g = world
    ch = _builder(g, "Builder", AdminLevel.BUILDER)
    for editor in ("medit", "oedit", "sedit", "gedit", "trigedit"):
        assert "That number is too big: the highest is 2147483647." in _type(ch, f"{editor} 2147483648")
        assert ch.desc is not None and ch.desc.olc is None
    assert "too big" not in _type(ch, "medit 2147483647")


def test_the_files_come_out_a_hundred_numbers_a_file(world: GameWorld) -> None:
    g = world
    ch = _builder(g, "Mason", AdminLevel.BUILDER)
    _type(ch, "medit 150000", "7", "1", "q", "y")
    th.th_world_files(g)
    block = json.loads(Path("world/mobs/1500.json").read_text(encoding="utf-8"))
    assert block["zone"] == 1500 and [m["number"] for m in block["mobs"]] == [150000]
    assert 300 in [m["number"] for m in json.loads(Path("world/mobs/3.json").read_text(encoding="utf-8"))["mobs"]]


def test_a_zone_counts_its_rooms_and_areas(world: GameWorld) -> None:
    g = world
    ch = _builder(g, "Mason", AdminLevel.IMPLEMENTOR)
    shown = _type(ch, "game zones 3")
    assert "Rooms:" in shown and "Areas:" in shown and "Mobiles:" not in shown
    listed = _type(ch, "zlist 3")
    assert "Rooms" in listed and "Areas" in listed and "Mobiles" not in listed


# ---- Andrew's watch item: the resets still run ----


def _area_zone(g: GameWorld, mode: int) -> None:
    """Zone 90, no rooms, lifespan 2: an Area of it, whose tile 0:0 loads mob 300."""
    zone = g.zones.emplace(zone_vnum(WILDS))
    zone.number, zone.numbers, zone.name = zone_vnum(WILDS), vnum_range(9000, 9099), "Wilds"
    zone.lifespan, zone.reset_mode, zone.age = 2, mode, 0
    area = world_json.area_loads(
        g, "9.json", json.dumps({"format": 1, "number": 9, "name": "Wilds", "zone": WILDS,
                                 "shapes": [{"reach": {"east": 3}, "sector": "field"}]}),
    )  # fmt: skip
    area.overrides[C(0, 0, 0)] = TileOverride(resets=[LoadMob(mob=mob_vnum(300), limit=5, room_limit=5)])
    assert area.sector is None and Sector.FIELD is area.shapes[0].sector


def _minutes(g: GameWorld, n: int) -> None:
    """n minutes of zone_update(): each the pulse a minute passes at, then the rest of the minute's pulses (each of
    which resets the first zone in the queue that can be)."""
    for _ in range(n):
        g.zone_update_timer = 10**6  # (a minute has passed at the next call)
        zone_update(g)
        for _ in range(59):
            g.zone_update_timer = 0
            zone_update(g)


def _mobs_on(g: GameWorld, at: Coordinates) -> int:
    """Mob 300s in the Area (loaded at `at`: they may wander off it since)."""
    _ = at
    return sum(1 for t in g.areas[9].tiles.values() for m in t.occupants if m.mob_vnum() == mob_vnum(300))


def test_a_zone_holding_only_an_area_resets_its_tiles_every_lifespan(world: GameWorld) -> None:
    g = world
    _area_zone(g, mode=2)
    _minutes(g, 1)
    assert _mobs_on(g, C(0, 0, 0)) == 0 and nn(g.zone(zone_vnum(WILDS))).age == 1
    _minutes(g, 1)
    assert _mobs_on(g, C(0, 0, 0)) == 1 and nn(g.zone(zone_vnum(WILDS))).age == 0
    _minutes(g, 2)
    assert _mobs_on(g, C(0, 0, 0)) == 2


def test_mode_one_waits_for_its_tiles_to_be_empty_of_players(world: GameWorld) -> None:
    g = world
    _area_zone(g, mode=1)
    player = th.th_player(g, "Wanderer", AdminLevel.MORTAL)
    player.leave()
    player.put_at(g.tile_at(9, C(2, 0, 0)))
    _minutes(g, 3)
    assert _mobs_on(g, C(0, 0, 0)) == 0 and zone_vnum(WILDS) in g.reset_q
    player.leave()
    player.put_at(g.at(300))
    _minutes(g, 1)
    assert _mobs_on(g, C(0, 0, 0)) == 1 and zone_vnum(WILDS) not in g.reset_q
    staff = th.th_player(g, "Ghost", AdminLevel.IMMORTAL)  # (one with nohassle doesn't count)
    set_flag(staff, PrefFlag.NOHASSLE, True)
    staff.leave()
    staff.put_at(g.tile_at(9, C(1, 0, 0)))
    _minutes(g, 2)
    assert _mobs_on(g, C(0, 0, 0)) == 2


def _ages(g: GameWorld) -> dict[int, int]:
    return {z.number.value: z.age for z in g.zones.all()}


def test_deleting_an_empty_zone_leaves_the_others_timing_as_it_was(world: GameWorld) -> None:
    g = world
    _area_zone(g, mode=2)
    empty = g.zones.emplace(zone_vnum(EMPTY))
    empty.number, empty.lifespan, empty.reset_mode = zone_vnum(EMPTY), 1, 2
    _minutes(g, 1)
    g.zones.take(zone_vnum(EMPTY))  # (as the migration deletes an empty zone)
    _minutes(g, 3)
    twin = th.th_boot_at(1_800_000_000)  # the same world, never with the empty zone
    try:
        _area_zone(twin, mode=2)
        _minutes(twin, 4)
        assert _ages(g) == _ages(twin) and _mobs_on(g, C(0, 0, 0)) == _mobs_on(twin, C(0, 0, 0)) == 2
    finally:
        th.th_shutdown(twin)
