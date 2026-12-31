"""The survey (dbat/migrate/survey.py): a migrated world's clusters of open ground, and its zones, measured as Areas.

The tests' region is 8 by 5 rooms that wrap every way, numbered from the northwest corner, all in zone 4: its southern
row a shore, the rest plain; one room resets a mob, and room 300's way up leads into it."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from dbat.consts import Direction, Sector
from dbat.database.engine import DATABASE_FILE
from dbat.entities import Room
from dbat.entities.areas import Coordinates
from dbat.entities.resets import LoadMob
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.migrate.survey import main, survey, survey_text
from dbat.storage.world import save_zone
from dbat.structs import GameWorld
from dbat.systems.room_layout import COMPASS
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, room_vnum, zone_vnum

C = Coordinates
W, H = 8, 5
FIRST = 90000


def _number(at: Coordinates) -> int:
    return FIRST + (H - 1 - at.y) * W + at.x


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


def test_the_command_writes_beside_the_database(world: GameWorld, capsys: pytest.CaptureFixture[str]) -> None:
    del world
    assert main([DATABASE_FILE]) == 0
    assert Path("survey.txt").read_text(encoding="utf-8").startswith(f"The survey of {DATABASE_FILE}:")
    assert "surveyed: survey.txt" in capsys.readouterr().out
    assert main(["nowhere.sqlite3"]) == 1
