"""The same in both (PYTHON_PORT.md, "Places"): one place built twice, as nine rooms and as an Area, played through
with the same commands. A player must be shown the same in each, apart from where staff are told it is.

Each run boots its own world from the same seed, and both worlds hold both versions of the place, so the only
difference is where the player starts: the rooms, or the tiles. The place is a 3 by 3 field; its east middle is "By a
gate", with a door east to room 300 and a sign to read; a stranger who vanishes when greeted (a script) stands north of
the middle, and a training dummy west of it."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

import pytest

from dbat.consts import AdminLevel, Direction, ExitFlag, RoomFlag, Sector
from dbat.entities import Character, Room
from dbat.entities.areas import STEPS, Area, Coordinates, Shape, TileOverride
from dbat.entities.location import Location
from dbat.entities.room import Exit
from dbat.harness import th
from dbat.structs import ExtraDescription, GameWorld
from dbat.util.asserts import nn
from dbat.util.rng import circle_srandom
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, zone_vnum

C = Coordinates
_FIRST = 90000  # rooms 90000-90008 of zone 4, (x, y) at 90000 + (y + 1) * 3 + (x + 1)
_GRID = [C(x, y, 0) for y in (-1, 0, 1) for x in (-1, 0, 1)]
_NAME, _DESCRIPTION = "A grassy field", "Tall grass waves in the wind all around.\r\n"
_GATE_NAME = "By a gate"
_SIGN = ExtraDescription("sign", "The sign reads: Keep the gate closed.\r\n")


def _number(at: Coordinates) -> room_vnum:
    return room_vnum(_FIRST + (at.y + 1) * 3 + (at.x + 1))


def _gate() -> Exit:
    return Exit(keyword="gate", exit_info=ExitFlag.ISDOOR, general_description="A wooden gate.\r\n")


def _build(g: GameWorld) -> None:
    """The place as rooms, and as Area 2."""
    zone = nn(g.zone(zone_vnum(4)))
    for at in _GRID:
        room = Room(g)
        room.number, room.name, room.description = _number(at), _NAME, _DESCRIPTION
        room.sector_type, room.room_flags, room.zone = Sector.FIELD, RoomFlag.NOINSTANT, zone
        g.put_room(room)
    for at in _GRID:
        room = nn(g.room(_number(at)))
        for way in STEPS:
            there = nn(at.step(way))
            if there in _GRID:
                room.set_exit(way, Exit(to_room=g.at(_number(there))))
    by_gate = nn(g.room(_number(C(1, 0, 0))))
    by_gate.name, by_gate.ex_description = _GATE_NAME, [_SIGN]
    by_gate.set_exit(Direction.EAST, _gate())
    nn(by_gate.exit(Direction.EAST)).to_room = g.at(300)

    field = Shape(reach={d: 1 for d in (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)},
                  sector=Sector.FIELD, name=_NAME, description=_DESCRIPTION)  # fmt: skip
    area = Area(g, number=2, name="Test field", zone_number=zone_vnum(4), shapes=[field], flags=RoomFlag.NOINSTANT)
    gate = _gate()
    gate.to_room = g.at(300)
    area.overrides[C(1, 0, 0)] = TileOverride(name=_GATE_NAME, extra_descriptions=[_SIGN], exits={Direction.EAST: gate})
    g.areas[2] = area


type Where = Callable[[GameWorld, Coordinates], Location]


def _in_rooms(g: GameWorld, at: Coordinates) -> Location:
    return g.at(_number(at))


def _in_tiles(g: GameWorld, at: Coordinates) -> Location:
    return g.tile_at(2, at)


@pytest.fixture
def worlds() -> Iterator[Callable[[], GameWorld]]:
    """Boots a world with the place in it (each test boots two)."""
    booted: list[GameWorld] = []

    def boot() -> GameWorld:
        if booted:
            th.th_shutdown(booted.pop())
        g = th.th_boot_at(1_800_000_000)
        _build(g)
        circle_srandom(g, 1234)
        booted.append(g)
        return g

    yield boot
    if booted:
        th.th_shutdown(booted.pop())


def _same_place_words(text: str) -> str:
    """Where staff are told something is, made the same in both: room 90004 and #A2:0:0:0 are <0,0>."""
    text = re.sub(r"#A2:(-?\d+):(-?\d+):0", r"<\1,\2>", text)
    return re.sub(r"\b900(0\d)\b", lambda m: f"<{int(m[1]) % 3 - 1},{int(m[1]) // 3 - 1}>", text)


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return f"> {line}\n{th.th_output(ch)}"


def _play(boot: Callable[[], GameWorld], where: Where, admlevel: AdminLevel,
          lines: Callable[[GameWorld, Character], list[str]]) -> str:  # fmt: skip
    """What a player is shown, typing the lines from the middle of the place, with the stranger and the dummy there."""
    g = boot()
    stranger = nn(g.read_mobile(mob_vnum(302)))
    stranger.put_at(where(g, C(0, 1, 0)))
    dummy = nn(g.read_mobile(mob_vnum(300)))
    dummy.put_at(where(g, C(-1, 0, 0)))
    ch = th.th_player(g, "Rover", admlevel)
    ch.leave()
    ch.put_at(where(g, C(0, 0, 0)))
    th.th_take_output(ch)
    out: list[str] = []
    for line in lines(g, ch):
        if line.startswith("@pulses "):
            th.th_take_output(ch)
            th.th_pulses(g, int(line.split()[1]))
            out.append(f"[{line}]\n{th.th_output(ch)}")
            th.th_take_output(ch)
        else:
            out.append(_typed(ch, line))
    return _same_place_words("".join(out))


def _walk_about(g: GameWorld, ch: Character) -> list[str]:
    thing = nn(g.read_object(obj_vnum(nn(next(iter(g.object_prototypes.vnums())).value))))
    ch.inventory.add(thing)
    word = thing.name.split()[0]
    return [
        "look", "exits", "map", "scan",
        "north",  # the stranger is greeted, and vanishes
        "look", "southeast", "look", "look sign", "look east",
        "close gate", "east", "exits", "map",
        f"drop {word}", "look", f"get {word}", "inventory",
        "west", "west", "look", "punch dummy", "@pulses 40", "look",
        "east", "east", "open gate", "east", "look",
    ]  # fmt: skip


def test_a_player_is_shown_the_same(worlds: Callable[[], GameWorld]) -> None:
    rooms = _play(worlds, _in_rooms, AdminLevel.MORTAL, _walk_about)
    tiles = _play(worlds, _in_tiles, AdminLevel.MORTAL, _walk_about)
    assert tiles == rooms
    assert "Rover" not in rooms and _GATE_NAME in rooms and "Keep the gate closed" in rooms


def _staff(g: GameWorld, ch: Character) -> list[str]:
    return ["look", "stat room", "goto 90002", "where dummy", "goto 90004", "@pulses 4", "look"]


def test_staff_are_shown_the_same_apart_from_where(worlds: Callable[[], GameWorld]) -> None:
    rooms = _play(worlds, _in_rooms, AdminLevel.IMPLEMENTOR, _staff)
    tiles = _play(worlds, _in_tiles, AdminLevel.IMPLEMENTOR, lambda g, ch: [
        s.replace("90002", "#A2:1:-1:0").replace("90004", "#A2:0:0:0") for s in _staff(g, ch)])  # fmt: skip
    assert _without_room_lines(tiles) == _without_room_lines(rooms)


def _without_room_lines(text: str) -> str:
    """stat room's first lines say what a room has and a tile hasn't (its number, its rnum, its id, its spec proc)."""
    text = re.sub(r"(?:Vnum|Place): \[(<-?\d,-?\d>)\] *", r"Where: [\1]", text)  # the look's header
    return re.sub(r"Zone: \[.*\r\n|SpecProc: [A-Za-z]+, ", "", text)


def _scripted_and_back(boot: Callable[[], GameWorld], where: Where, word: Callable[[Coordinates], str]) -> str:
    """A script teleports the player into the place and loads a dummy beside them; they quit there, and come back."""
    g = boot()
    ch = th.th_player(g, "Rover", AdminLevel.MORTAL)
    ch.leave()
    ch.put_at(g.at(300))
    th.th_take_output(ch)
    town = nn(g.at(300).room)
    town.execute_command(f"wteleport rover {word(C(-1, 1, 0))}")
    town.execute_command(f"wload mob 300 {word(C(-1, 1, 0))}")
    out = [th.th_output(ch), _typed(ch, "look")]
    assert ch.location == where(g, C(-1, 1, 0))
    out.append(_typed(ch, "quit"))
    th.th_pulses(g, 1)
    back = nn(th.th_existing_player(g, "Rover"))
    assert back.location == where(g, C(-1, 1, 0))
    out.append(_typed(back, "look"))
    return _same_place_words("".join(out))


def test_scripts_quitting_and_coming_back(worlds: Callable[[], GameWorld]) -> None:
    rooms = _scripted_and_back(worlds, _in_rooms, lambda at: str(_number(at).value))
    tiles = _scripted_and_back(worlds, _in_tiles, lambda at: f"#A2:{at}")
    assert tiles == rooms and rooms.count("A training dummy stands here.") == 2


def test_tiles_are_forgotten_once_empty(worlds: Callable[[], GameWorld]) -> None:
    g = worlds()
    area = g.areas[2]
    ch = th.th_player(g, "Rover", AdminLevel.MORTAL)
    ch.leave()
    ch.put_at(g.tile_at(2, C(0, 0, 0)))
    thing = nn(g.read_object(obj_vnum(nn(next(iter(g.object_prototypes.vnums())).value))))
    ch.inventory.add(thing)
    for line in ("north", "east", "south", f"drop {thing.name.split()[0]}", "west"):
        _typed(ch, line)
    assert thing.location == g.tile_at(2, C(1, 0, 0))
    assert set(area.tiles) >= {C(0, 0, 0), C(0, 1, 0), C(1, 1, 0), C(1, 0, 0)}
    g.sweep_tiles()
    assert set(area.tiles) == {C(0, 0, 0), C(1, 0, 0)}  # where the player is, and what they dropped
    ch.leave()
    g.sweep_tiles()
    assert set(area.tiles) == {C(1, 0, 0)}
