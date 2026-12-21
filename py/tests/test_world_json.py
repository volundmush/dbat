"""The zone files (storage/world_json.py), and turning an old world into them (dbat/convert_world.py)."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from dbat import convert_world as convert
from dbat.consts import BootMode, Direction, ExitFlag, RoomFlag, Sector, WearSlot, ZoneFlag
from dbat.convert_world import ConvertFailed, convert_world, differences, main, read_old_world
from dbat.database.engine import DATABASE_FILE, open_database
from dbat.database.world import SqlWorld
from dbat.entities import Room
from dbat.entities.game_world import game_world_create
from dbat.entities.location import NOWHERE
from dbat.entities.resets import (
    AttachTrigger,
    DoorState,
    GiveObject,
    LoadMob,
    LoadObject,
    PutObject,
    RemoveObject,
    SetDoor,
    SetVariable,
    WearObject,
)
from dbat.entities.room import Exit
from dbat.load_error import LoadError
from dbat.net import server
from dbat.skills import Skill
from dbat.storage import world_json
from dbat.storage.world import NOT_CONVERTED, boot_index, load_zone_files, load_zones
from dbat.structs import ExtraDescription, GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, vnum_range, zone_vnum

FIXTURE = Path(__file__).resolve().parents[2] / "libs/dbat/tests/fixtures/world"


def _full() -> GameWorld:
    """A zone whose one room has some of everything a file can hold."""
    g = game_world_create()
    zone = g.zones.emplace(zone_vnum(3))
    zone.number, zone.numbers = zone_vnum(3), vnum_range(300, 399)
    zone.name, zone.builders, zone.lifespan, zone.reset_mode = "A @Rred@n zone", "Al Bo", 7, 1
    zone.zone_flags, zone.min_level, zone.max_level = ZoneFlag.CLOSED | ZoneFlag.NOIMMORT, 2, 50
    room = Room(g)
    room.number, room.zone, room.name = room_vnum(9300), zone, 'Say "héllo"'
    room.description = "One line.\r\n\r\n   Another ~ one.\r\n"
    room.sector_type, room.room_flags, room.timed = Sector.FOREST, RoomFlag.DARK | RoomFlag.PEACEFUL, -1
    room.ex_description = [ExtraDescription("sign post", "It's blank.\r\n"), ExtraDescription("", "Odd.\r\n")]
    room.set_exit(Direction.NORTH, Exit(to_room=g.at(5), failroom=g.at(0), totalfailroom=g.at(0)))
    room.set_exit(
        Direction.INSIDE,
        Exit("A door.\r\n", "door oak", ExitFlag.ISDOOR | ExitFlag.SECRET | ExitFlag.PICKPROOF, None, NOWHERE, 1, 2,
             Skill.BALANCE, 3, 4, 5, NOWHERE, g.at(6)),
    )  # fmt: skip
    room.resets = [
        LoadMob(mob_vnum(1), 5, 2, 30, [
            GiveObject(obj_vnum(2), 3, 10, [PutObject(obj_vnum(3), 4, 5)]),
            WearObject(obj_vnum(4), WearSlot.HEAD, 2, 1),
            LoadMob(mob_vnum(5)),
            GiveObject(obj_vnum(6)),  # after another mob, which the old files couldn't say
            AttachTrigger(trig_vnum(7)),
            SetVariable("mood", "grim and grey", 3),
        ]),
        LoadObject(obj_vnum(8), 1, 1, 0),
        RemoveObject(obj_vnum(9)),
        SetDoor(Direction.INSIDE, DoorState.LOCKED),
    ]  # fmt: skip
    g.put_room(room)
    nn(g.room(room_vnum(9300))).resets = room.resets
    return g


def _text(g: GameWorld) -> str:
    return world_json.dumps(nn(g.zone(zone_vnum(3))))


def test_everything_comes_back() -> None:
    g = _full()
    again = game_world_create()
    world_json.loads(again, "3.json", _text(g))
    assert differences(g, again) == []
    assert _text(again) == _text(g)


def test_a_difference_is_found() -> None:
    g, other = _full(), _full()
    nn(nn(other.room(room_vnum(9300))).exit(Direction.NORTH)).dclock = 1
    assert differences(g, other) == ["room #9300 differs (exit north)"]


def test_a_door_is_saved_without_being_open_or_shut() -> None:
    g = _full()
    e = nn(nn(g.room(room_vnum(9300))).exit(Direction.INSIDE))
    before = _text(g)
    e.exit_info |= ExitFlag.CLOSED | ExitFlag.LOCKED
    assert _text(g) == before


def test_bytes_that_are_not_text_do_not_stop_a_save() -> None:
    g = _full()
    nn(g.room(room_vnum(9300))).name = "Bad \udcff byte"
    assert json.loads(_text(g))["rooms"][0]["name"] == "Bad � byte"


def _change(**zone: Any) -> Callable[[dict[str, Any]], object]:
    return lambda raw: raw.update(zone)


def _room(**room: Any) -> Callable[[dict[str, Any]], object]:
    return lambda raw: raw["rooms"][0].update(room)


def _twice(raw: dict[str, Any]) -> None:
    raw["rooms"].append(raw["rooms"][0])


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (_change(format=2), "format: "),
        (_change(lowst=3), "lowst: "),
        (_change(lowest=400), "its lowest number (400) is above its highest (399)"),
        (_change(flags=["shiny"]), "there is no zone flag 'shiny'"),
        (_room(number="9300"), "room #9300, number: "),
        (_room(sector="lava pit"), "room #9300: there is no sector 'lava pit'"),
        (_room(flags=["DARK"]), "room #9300: there is no room flag 'DARK'"),
        (_room(exits={"nroth": {}}), "room #9300: there is no direction 'nroth'"),
        (_room(resets=[{"do": "dance"}]), "room #9300, resets, 0: "),
        (_twice, "room #9300: it is twice"),
    ],
)
def test_a_mistake_in_a_file_is_told_with_where(change: Callable[[dict[str, Any]], object], says: str) -> None:
    raw = json.loads(_text(_full()))
    change(raw)
    with pytest.raises(LoadError) as caught:
        world_json.loads(game_world_create(), "world/zones/3.json", json.dumps(raw))
    assert caught.value.text().startswith(f"world/zones/3.json: {says}")


def test_a_file_that_is_not_json() -> None:
    with pytest.raises(LoadError):
        world_json.loads(game_world_create(), "3.json", '{"format": 1,')


@pytest.fixture
def old(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    shutil.copytree(FIXTURE, data)
    return data


def _tree(data: Path) -> dict[str, bytes]:
    return {str(p.relative_to(data)): p.read_bytes() for p in data.rglob("*") if p.is_file()}


def test_convert(old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (old / "world/zon/index.mini").write_text("3.zon\n$\n")
    before = _tree(old)
    report = convert_world(old)
    assert (report.zones, report.problems) == (3, [])
    after = _tree(old)
    assert {name: after[name] for name in before} == before
    new = {p.removeprefix("world/zones/") for p in after.keys() - before.keys()}
    assert new == {"0.json", "3.json", "4.json", "index.mini"}
    with pytest.raises(ConvertFailed, match="has been converted"):
        convert_world(old)

    monkeypatch.chdir(old)
    ours, theirs, mini = game_world_create(), game_world_create(), game_world_create()
    read_old_world(ours)
    for g in (theirs, mini):
        boot_index(g, BootMode.TRG)
    load_zone_files(theirs)
    assert differences(ours, theirs) == []
    mini.mini_mud = True
    load_zone_files(mini)
    assert [z.number.value for z in mini.zones.all()] == [3]


def test_nothing_is_left_behind_when_it_fails(
    old: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = _tree(old)
    monkeypatch.setattr(convert, "differences", lambda a, b: ["room #1 differs (name)"])  # pyright: ignore[reportUnknownArgumentType, reportUnknownLambdaType]
    assert main([str(old)]) == 1
    assert "Nothing was converted: 1 things" in capsys.readouterr().err
    assert _tree(old) == before
    (old / "world/wld/3.wld").write_text("#300\nCut short")
    with pytest.raises(ConvertFailed, match=r"3\.wld"):
        convert_world(old)
    assert not (old / "world/zones").exists() and not (old / "world/zones.new").exists()


def test_what_the_old_files_had_wrong_is_told(old: Path, capsys: pytest.CaptureFixture[str]) -> None:
    zon = old / "world/zon/4.zon"
    zon.write_text(zon.read_text().replace("\nS\n", "\nO 0 300 5 99999 1 0\nS\n"))
    assert main([str(old)]) == 0
    assert "In the old files, zone #4's resets: there is no room #99999." in capsys.readouterr().out


def test_the_server_says_to_convert_an_old_world(
    old: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(old)
    g = game_world_create()
    g.world_store = SqlWorld(open_database(DATABASE_FILE))
    with pytest.raises(LoadError) as caught:
        load_zones(g)
    g.world_store.close()
    with pytest.raises(SystemExit) as out:
        server._cant_load(caught.value)  # pyright: ignore[reportPrivateUsage]
    assert out.value.code == 1
    assert NOT_CONVERTED in capsys.readouterr().err


def test_a_zone_file_is_named_by_its_zone(old: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    convert_world(old)
    monkeypatch.chdir(old)
    (old / "world/zones/4.json").rename(old / "world/zones/5.json")
    g = game_world_create()
    boot_index(g, BootMode.TRG)
    with pytest.raises(LoadError, match="must agree"):
        load_zone_files(g)
