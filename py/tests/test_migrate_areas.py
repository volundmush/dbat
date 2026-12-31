"""dbat.migrate's regions (dbat/migrate/areas.py) and its last steps (dbat/migrate/finish.py): a region's rooms made one
Area, exactly, and everything that named one naming its tile; then the empty zones deleted, and every room's resets
checked to run as they did.

The tests' region is 4 by 3 rooms that wrap every way, numbered from the northwest corner: its west half zone 996's,
its east half zone 995's (left empty, it goes). One room's exit northeast leads to the wrong room (the rule fixes it
to the grid); one resets a mob that stays in its zone; room 300's way up leads into it, and a player is in it."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

from dbat.consts import AdminLevel, Direction, Sector
from dbat.database.engine import DATABASE_FILE
from dbat.entities import Room
from dbat.entities.areas import Coordinates
from dbat.entities.resets import LoadMob
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.migrate.areas import AreaFailed, move_region
from dbat.migrate.finish import clear_marks, finish, resets_of
from dbat.migrate.rules import RegionArea, Rooms
from dbat.storage.content_json import MobPrototypeFile, TriggerPrototypeFile
from dbat.storage.kept_json import SavedRoomDocument
from dbat.storage.world import save_zone
from dbat.storage.world_json import AreaFile, RoomFile, ZoneFile
from dbat.structs import GameWorld
from dbat.systems.room_layout import COMPASS
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, room_vnum, zone_vnum

C = Coordinates
WHEN = 1_800_000_000
W, H = 4, 3
FIRST = 90000
WILDS, EAST = 996, 995
WRONG = C(1, 1)  # its exit northeast leads to 3:2, not 2:2
RESET = C(3, 0)


def _number(at: Coordinates) -> int:
    return FIRST + (H - 1 - at.y) * W + at.x


RULE = RegionArea("Wilds", Rooms(FIRST, FIRST + W * H - 1), zone=WILDS, start=FIRST, at=(0, H - 1), wrap=(W, H),
                  to_grid=[(_number(WRONG), "northeast")])  # fmt: skip


def _zone(number: int, name: str, rooms: list[RoomFile], **fields: object) -> ZoneFile:
    return ZoneFile.model_validate({"format": 1, "number": number, "name": name, "builders": "", "lifespan": 5,
                                    "reset_mode": 2, "rooms": rooms, **fields})  # fmt: skip


def _build(g: GameWorld) -> None:
    zone = nn(g.zone(zone_vnum(4)))
    places = [C(x, y) for y in range(H) for x in range(W)]
    for at in places:
        room = Room(g)
        room.number, room.name, room.description = room_vnum(_number(at)), "The Plain", "Grass.\r\n"
        room.sector_type, room.zone = Sector.FIELD, zone
        g.put_room(room)
    for at in places:
        for way in (w for w in COMPASS if w not in (Direction.UP, Direction.DOWN)):
            there = nn(at.step(way))
            there = C(there.x % W, there.y % H)
            nn(g.room(room_vnum(_number(at)))).set_exit(way, Exit(to_room=g.at(_number(there))))
    nn(g.room(room_vnum(_number(WRONG)))).set_exit(Direction.NORTHEAST, Exit(to_room=g.at(_number(C(3, 2)))))
    nn(g.room(room_vnum(_number(RESET)))).resets = [LoadMob(mob=mob_vnum(300), limit=1, room_limit=1)]
    nn(g.room(room_vnum(300))).set_exit(Direction.UP, Exit(to_room=g.at(_number(C(2, 1)))))
    assert save_zone(g, zone)
    assert save_zone(g, nn(g.zone(zone_vnum(3))))  # (room 300's)


def _split(g: GameWorld) -> None:
    """The region's rooms put in zones of their own: its west half 996's, its east half 995's."""
    store = g.world_store
    four = cast("ZoneFile", store.get("zones", 4))
    region = [r for r in four.rooms if r.number in RULE.rooms]
    four.rooms = [r for r in four.rooms if r not in region]
    west = [r for r in region if (r.number - FIRST) % W < 2]
    store.save("zones", [four, _zone(WILDS, "Wilds", west), _zone(EAST, "East", [r for r in region if r not in west])])


@pytest.fixture
def migrating() -> Iterator[GameWorld]:
    """The world with the region in it, a player in it, a script naming one of its rooms, and its reset's mob one that
    stays in its zone."""
    g = th.th_boot_at(WHEN)
    _build(g)
    th.th_player(g, "Walker", AdminLevel.MORTAL)
    th.th_stop(g)
    store = g.world_store
    _split(g)
    walker = nn(store.get("characters", "walker"))
    setattr(walker, "load_room", str(_number(C(1, 2))))  # noqa: B010
    store.save("characters", [walker])
    trigger = cast("list[TriggerPrototypeFile]", store.all("triggers"))[0]
    trigger.script = f"wait 1\nmgoto {_number(C(3, 2))}"
    store.save("triggers", [trigger])
    mob = cast("MobPrototypeFile", store.get("mobs", 300))
    mob.flags = [*mob.flags, "stay_zone"]
    store.save("mobs", [mob])
    yield g
    th.th_shutdown(g)


def test_a_region_is_one_area_and_what_named_its_rooms_names_its_tiles(migrating: GameWorld) -> None:
    trigger = cast("list[TriggerPrototypeFile]", migrating.world_store.all("triggers"))[0]
    done = move_region(Path.cwd(), Path(DATABASE_FILE), RULE)
    a = done.area
    assert (done.name, done.zone, done.tiles, done.rooms_deleted, done.overrides) == ("Wilds", WILDS, 12, 12, 1)
    assert done.exits_in == 1 and not done.exits_out
    assert done.resets == [f"tile 3:0:0 (room {_number(RESET)}): 1"]
    assert done.fixed == [f"room {_number(WRONG)}'s exit northeast"]
    assert done.stay_zone == [
        "mob 300 (" + nn(migrating.mob_proto(mob_vnum(300))).short_descr + "), reset at tile 3:0:0"
    ]
    assert done.zones_deleted == [EAST] and not done.zones_kept
    assert f"room 300's exit up (to), room {_number(C(2, 1))}, is #A{a}:2:1:0" in done.rewritten.rewritten
    assert done.players_moved == [f"player walker's load room, room {_number(C(1, 2))}, is #A{a}:1:2:0"]
    g = th.th_start_again(WHEN)
    area = g.areas[a]
    assert (area.name, area.zone_number, area.wrap) == ("Wilds", zone_vnum(WILDS), (W, H))
    assert g.room(room_vnum(FIRST)) is None and g.zone(zone_vnum(EAST)) is None
    assert str(nn(nn(g.room(room_vnum(300))).exit(Direction.UP)).to_room) == f"#A{a}:2:1:0"
    assert area.way(WRONG, Direction.NORTHEAST) == C(2, 2)  # (fixed to the grid)
    assert area.way(C(0, 0), Direction.SOUTHWEST) == C(3, 2)  # (it wraps)
    assert nn(area.look(C(3, 2))).name == "The Plain"
    assert area.overrides[RESET].resets == [LoadMob(mob=mob_vnum(300), limit=1, room_limit=1)]
    assert str(nn(th.th_existing_player(g, "Walker")).load_room) == f"#A{a}:1:2:0"
    script = cast("TriggerPrototypeFile", g.world_store.get("triggers", trigger.number)).script
    assert script == f"wait 1\nmgoto #A{a}:3:2:0"


def test_what_stops_a_region(migrating: GameWorld) -> None:
    store = migrating.world_store
    with pytest.raises(AreaFailed, match=f"1 exits disagree with the layout: room {_number(WRONG)}'s exit northeast"):
        move_region(Path.cwd(), Path(DATABASE_FILE), RegionArea("Wilds", RULE.rooms, WILDS, FIRST, (0, 2), (W, H)))
    store.save("saved_rooms", [SavedRoomDocument(room=FIRST + 3)])
    with pytest.raises(AreaFailed, match=f"rooms {FIRST + 3} are Save Rooms in Wilds"):
        move_region(Path.cwd(), Path(DATABASE_FILE), RULE)
    assert store.get("zones", EAST) is not None and not store.all("areas")  # (nothing written)


# ---- the last steps ----------------------------------------------------------------------------------------------


def _room(number: int, *, resets: int = 0, flags: tuple[str, ...] = ()) -> RoomFile:
    reset = {"do": "load_mob", "mob": 300}
    return RoomFile.model_validate({"number": number, "name": "A Room", "description": "", "sector": "inside",
                                    "flags": list(flags), "resets": [reset] * resets})  # fmt: skip


def test_the_search_marks_come_off() -> None:
    zone = _zone(7, "Marked", [_room(1, flags=("dark", "bfs_mark")), _room(2, flags=("bfs_mark",)), _room(3)])
    assert clear_marks({"zones": [zone]}) == 2
    assert [r.flags for r in zone.rooms] == [["dark"], [], []]


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(WHEN)
    th.th_player(g, "Builder", AdminLevel.BUILDER)
    th.th_stop(g)
    yield g
    th.th_shutdown(g)


def test_empty_zones_go_and_resets_run_as_before(world: GameWorld) -> None:
    """A zone with nothing in it goes, and then the zone it was all that was in; one with an Area stays, and its
    tiles' resets are their rooms'. A builder given a zone that goes has none."""
    store = world.world_store
    store.save("zones", [_zone(990, "Holds 991", [], lifespan=30), _zone(991, "Empty", [], parent=990),
                         _zone(992, "Holds an Area", [], lifespan=30)])  # fmt: skip
    store.save(
        "areas",
        [
            AreaFile.model_validate(
                {
                    "format": 1,
                    "number": 60,
                    "name": "A",
                    "zone": 992,
                    "overrides": [{"at": (1, 0, 0), "resets": [{"do": "load_mob", "mob": 300}]}],
                    "old_rooms": {"1:0:0": 80001},
                }
            )
        ],
    )
    builder = nn(store.get("characters", "builder"))
    setattr(builder, "olc_zone", 991)  # noqa: B010
    store.save("characters", [builder])
    kept = cast("ZoneFile", store.get("zones", 3))
    before = resets_of([kept, _zone(993, "Old", [_room(80001, resets=1)], lifespan=30)])
    done = finish(Path(DATABASE_FILE), before, set())
    assert done, done.resets_wrong
    assert done.zones_deleted == ["#991 Empty", "#990 Holds 991"]
    assert store.get("zones", 990) is None and store.get("zones", 992) is not None
    assert done.olc_zones_cleared == 1 and getattr(store.get("characters", "builder"), "olc_zone") is None  # noqa: B009
    assert done.resets_checked == len(before)


def test_resets_not_run_as_before_stop_it(world: GameWorld) -> None:
    store = world.world_store
    three = cast("ZoneFile", store.get("zones", 3))
    reset_room = next(r for r in three.rooms if r.resets)
    before = resets_of([three])
    before[reset_room.number] = (len(reset_room.resets), three.lifespan + 1, three.reset_mode)
    before[80002] = (2, 5, 2)
    done = finish(Path(DATABASE_FILE), before, set())
    assert not done
    assert done.resets_wrong == [
        f"room {reset_room.number}'s resets ran every {three.lifespan + 1} minutes, reset mode {three.reset_mode}: "
        f"room {reset_room.number}'s run every {three.lifespan}, reset mode {three.reset_mode}",
        "room 80002's 2 resets are nowhere now",
    ]
    assert finish(Path(DATABASE_FILE), {80002: (2, 5, 2)}, {80002})  # (a room deleted on purpose)
