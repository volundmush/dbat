"""The survey (dbat/migrate/survey.py): a migrated world's clusters of open ground, and its zones, measured as Areas.

The tests' region is 8 by 5 rooms that wrap every way, numbered from the northwest corner, all in zone 4: its southern
row a shore, the rest plain; one room resets a mob, and room 300's way up leads into it. Beside it, a passage: 30
rooms each its own, winding 6 east, 1 north, 6 west... (so each row lies beside the next, not joined), its last room's
way on a door to one more."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from dbat.consts import Direction, ExitFlag, Sector
from dbat.database.engine import DATABASE_FILE
from dbat.entities import Room
from dbat.entities.areas import Coordinates, TileOverride
from dbat.entities.resets import LoadMob
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.migrate.survey import main, needed_for, survey, survey_text
from dbat.storage.world import save_zone
from dbat.structs import GameWorld
from dbat.systems.room_layout import COMPASS
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, room_vnum, zone_vnum

C = Coordinates
W, H = 8, 5
FIRST = 90000


PASSAGE = 90100


def _number(at: Coordinates) -> int:
    return FIRST + (H - 1 - at.y) * W + at.x


def _winding(g: GameWorld) -> None:
    """The passage: rooms PASSAGE to PASSAGE + 29, and PASSAGE + 30 through a door."""
    zone = nn(g.zone(zone_vnum(4)))
    for i in range(31):
        room = Room(g)
        room.number, room.zone = room_vnum(PASSAGE + i), zone
        room.name, room.description = f"A Path, Bend {i}", f"Sand, {i} steps in.\r\n"
        room.sector_type = Sector.DESERT
        g.put_room(room)
    for i in range(30):
        way = Direction.NORTH if i % 6 == 5 else (Direction.EAST if (i // 6) % 2 == 0 else Direction.WEST)
        here, there = nn(g.room(room_vnum(PASSAGE + i))), nn(g.room(room_vnum(PASSAGE + i + 1)))
        here.set_exit(way, Exit(to_room=g.at(PASSAGE + i + 1)))
        there.set_exit(way.reverse(), Exit(to_room=g.at(PASSAGE + i)))
        if i == 29:
            for e in (nn(here.exits.get(way)), nn(there.exits.get(way.reverse()))):
                e.exit_info = ExitFlag.ISDOOR


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    zone = nn(g.zone(zone_vnum(4)))
    places = [C(x, y) for y in range(H) for x in range(W)]
    for at in places:
        room = Room(g)
        room.number, room.zone = room_vnum(_number(at)), zone
        room.name, room.description = ("The Shore", "Sand.\r\n") if at.y == 0 else ("The Plain", "Grass.\r\n")
        room.sector_type = Sector.FIELD
        g.put_room(room)
    for at in places:
        for way in (w for w in COMPASS if w not in (Direction.UP, Direction.DOWN)):
            there = nn(at.step(way))
            nn(g.room(room_vnum(_number(at)))).set_exit(way, Exit(to_room=g.at(_number(C(there.x % W, there.y % H)))))
    nn(g.room(room_vnum(_number(C(3, 2))))).resets = [LoadMob(mob=mob_vnum(300), limit=1, room_limit=1)]
    nn(g.room(room_vnum(300))).set_exit(Direction.UP, Exit(to_room=g.at(_number(C(2, 1)))))
    _winding(g)
    assert save_zone(g, zone)
    assert save_zone(g, nn(g.zone(zone_vnum(3))))
    th.th_stop(g)
    yield g
    th.th_shutdown(g)


def test_a_cluster_is_found_measured_and_ranked(world: GameWorld) -> None:
    done = survey(Path(DATABASE_FILE).resolve())
    first = done.clusters[0]
    assert first.name == f"rooms from {FIRST} (The Plain)"
    assert (first.rooms, first.size, first.wrap, first.zones) == (W * H, (W, H), (W, H), [4])
    assert (first.lattice, first.disagree, first.refused) == (f"east +1, north {-W:+d}", 0, "")
    assert (first.shapes, first.overrides, first.resets, first.exits_in, first.exits_out) == (2, 1, 1, 1, 0)
    four = next(z for z in done.zones if z.name.startswith("zone 4 "))
    assert 1 in four.clusters and four.open_ground >= W * H and four.rooms > four.open_ground
    text = survey_text(done, Path(DATABASE_FILE))
    assert f"   1. rooms from {FIRST} (The Plain): 40 rooms, 8x5, wraps every way; zone 4" in text
    assert "2 Boxes, 1 override (40.0 rooms an override); 1 exits in, 0 out; 1 reset, 0 triggers" in text


def test_a_passage_of_any_look_is_found_and_its_overrides_counted(world: GameWorld) -> None:
    done = survey(Path(DATABASE_FILE).resolve())
    assert not any(m.name.startswith(f"rooms from {PASSAGE} ") for m in done.clusters)  # (no look repeated)
    path = next(m for m in done.passages if m.name.startswith(f"rooms from {PASSAGE} "))
    assert (path.rooms, path.size, path.open_ground, path.disagree, path.refused) == (30, (6, 5), 0, 0, "")
    assert (path.for_contents, path.for_exits, path.for_looks, path.to_block) == (
        0,
        1,
        28,
        1,
    )  # (the Area's own look: only blocked)
    assert path.exits_dropped == 2 * 29 and path.exits_out == 1
    plain = next(m for m in done.passages if m.name.startswith(f"rooms from {FIRST} "))
    assert plain.clusters == [1] and plain.rooms == W * H
    text = survey_text(done, Path(DATABASE_FILE))
    assert "overrides for: 0 what they hold, 1 exits out or doors, 28 looks, 1 only to block; 58 exits dropped" in text


def test_an_override_is_counted_by_what_needs_it() -> None:
    assert needed_for(TileOverride(resets=[LoadMob(mob=mob_vnum(1), limit=1, room_limit=1)], name="x")) == "contents"
    assert needed_for(TileOverride(exits={Direction.UP: Exit()}, name="x")) == "exits"
    assert needed_for(TileOverride(name="x", exits={Direction.NORTH: None})) == "looks"
    assert needed_for(TileOverride(exits={Direction.NORTH: None})) == "block"


def test_the_command_writes_beside_the_database(world: GameWorld, capsys: pytest.CaptureFixture[str]) -> None:
    del world
    assert main([DATABASE_FILE]) == 0
    assert Path("survey.txt").read_text(encoding="utf-8").startswith(f"The survey of {DATABASE_FILE}:")
    assert "surveyed: survey.txt" in capsys.readouterr().out
    assert main(["nowhere.sqlite3"]) == 1
