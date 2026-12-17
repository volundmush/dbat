"""The room files, world/wld/<zone>.wld, as libs/dbat/src/db/world/rooms.cpp: one record per room.

#<vnum>
<name>~
<description>~
<zone> <flags> <flags> <flags> <flags> <sector>     the zone is the file's: the one here isn't looked at
D<direction>                                 an exit, any number of them
<description>~
<keywords>~
<door> <key> <to room> <lock DC> <hide DC> <skill> <move DC> <save type> <save DC> <fail room> <total fail room>
E                                            an extra description, any number of them
<keywords>~
<description>~
S
T <trigger vnum>                             any number of them
...
$~
"""

from __future__ import annotations

from pathlib import PurePath

from dbat.consts import STRING_TERMINATOR, Direction, ExitFlag, RoomFlag, Sector
from dbat.entities import Room, Zone
from dbat.entities.room import Exit
from dbat.flags import flag_letters
from dbat.game_enum import member_or
from dbat.legacy.load_rules import extra_description_ends_a_line, gravity_by_flags, gravity_by_vnum
from dbat.legacy.text import TextReader, ascii_flags, c_atol, scanf
from dbat.legacy.triggers import read_trigger_line
from dbat.skills import Skill
from dbat.structs import ExtraDescription, GameWorld
from dbat.vnum import obj_vnum, raw_or_none, room_vnum, vnum_or_none, zone_vnum

__all__ = ["door_number", "dumps", "loads"]

_TERMINATOR = chr(STRING_TERMINATOR)


def _door_flags(door: int) -> ExitFlag:
    """An exit's door, as its first number gives it."""
    match door:
        case 1:
            return ExitFlag.ISDOOR
        case 2:
            return ExitFlag.ISDOOR | ExitFlag.PICKPROOF
        case 3:
            return ExitFlag.ISDOOR | ExitFlag.SECRET
        case 4:
            return ExitFlag.ISDOOR | ExitFlag.PICKPROOF | ExitFlag.SECRET
        case _:
            return ExitFlag(0)


def door_number(exit_info: ExitFlag) -> int:
    """An exit's door, as a number for the file: the reverse of _door_flags()."""
    if ExitFlag.ISDOOR not in exit_info:
        return 0
    if ExitFlag.SECRET in exit_info and ExitFlag.PICKPROOF in exit_info:
        return 4
    if ExitFlag.SECRET in exit_info:
        return 3
    if ExitFlag.PICKPROOF in exit_info:
        return 2
    return 1


def _read_exit(reader: TextReader, room: Room, vnum: room_vnum, dir_: Direction) -> None:
    what = f"room #{vnum.value:d}, direction D{dir_.id:d}"
    exit_ = Exit()
    room.set_exit(dir_, exit_)
    exit_.general_description = reader.tilde_string(what)
    exit_.keyword = reader.tilde_string(what)

    line = reader.line()
    n = scanf(line or "", "%d " * 11)
    if line is None or n.read != 11:
        raise reader.fail(
            f"room #{vnum.value:d}, exit D{dir_.id:d}: expected 11 numbers (door, key, to room, lock DC, hide DC, "
            "skill, move DC, save type, save DC, fail room, total fail room)"
        )
    exit_.exit_info = _door_flags(n[0])
    exit_.key = None if n[1] == 65535 else vnum_or_none(obj_vnum, n[1])
    exit_.to_room = None if n[2] == 65535 else vnum_or_none(room_vnum, n[2])
    exit_.dclock, exit_.dchide, dcskill, exit_.dcmove, exit_.failsavetype, exit_.dcfailsave = n[3:9]
    exit_.dcskill = Skill.by_id(dcskill)  # (0, or a number that's no skill: none)
    exit_.failroom = vnum_or_none(room_vnum, n[9])
    exit_.totalfailroom = vnum_or_none(room_vnum, n[10])


def _file_zone(g: GameWorld, name: str) -> Zone | None:
    """The zone a room file is for, by its name: .../wld/33.wld is zone 33's."""
    number = PurePath(name).stem
    return g.zone(zone_vnum(int(number))) if number.isdecimal() else None


def _read_room(g: GameWorld, reader: TextReader, vnum: room_vnum, file_zone: Zone | None) -> None:
    what = f"room #{vnum.value:d}"
    zone = file_zone if file_zone is not None else g.zone_holding(vnum)
    if zone is None:
        raise reader.fail(f"room #{vnum.value:d} is outside of any zone")
    if g.rooms.find(vnum) is not None:
        raise reader.fail(f"room #{vnum.value:d} is defined twice")

    room = g.rooms.emplace(vnum)
    room.number = vnum
    room.move_to_zone(zone)
    room.name = reader.tilde_string(what)
    room.description = reader.tilde_string(what)

    line = reader.line()
    if line is None:
        raise reader.fail(f"room #{vnum.value:d}: the file ends before its flags and sector")
    s = scanf(line, "%d %127s %127s %127s %127s %d")
    if s.read != 6:
        raise reader.fail(f"room #{vnum.value:d}: expected its zone, 4 flags and its sector, got '{line}'")
    sector = s[5]
    room.room_flags = reader.flags(RoomFlag, [ascii_flags(word, 0, "asciiflag_conv") for word in s[1:5]], what)
    room.sector_type = member_or(Sector, sector, Sector.INSIDE, f"room #{vnum.value:d}")

    room.func = None
    room.light = 0
    room.timed = -1
    room.dmg = 0
    room.gravity = 0
    gravity_by_flags(room)
    gravity_by_vnum(room, vnum)
    room.exits = {}
    room.ex_description.clear()

    while True:
        line = reader.line()
        if line is None:
            raise reader.fail(f"room #{vnum.value:d}: the file ends before its 'S'")
        match line[:1]:
            case "D":
                number = c_atol(line[1:])
                dir_ = Direction.by_id(number)
                if dir_ is None:
                    raise reader.fail(f"room #{vnum.value:d}: there is no direction D{number:d}")
                _read_exit(reader, room, vnum, dir_)
            case "E":
                descr = ExtraDescription()
                descr.keyword = reader.tilde_string(what)
                descr.description = reader.tilde_string(what)
                extra_description_ends_a_line(descr)
                room.ex_description.append(descr)
            case "S":  # the end of the room, and then its triggers
                while reader.peek_letter() == "T":
                    read_trigger_line(reader.line() or "", room)
                return
            case _:
                raise reader.fail(
                    f"room #{vnum.value:d}: expected D (an exit), E (an extra description) or S (the end), got '{line}'"
                )


def loads(g: GameWorld, reader: TextReader) -> None:
    """A room file's rooms, into g.rooms; LoadError if it can't be read."""
    zone = _file_zone(g, reader.name)
    for vnum in reader.records("world"):
        _read_room(g, reader, room_vnum(vnum), zone)


def dumps(g: GameWorld, zone: Zone) -> str:
    """The zone's room file: every room of it."""
    out: list[str] = []
    for room in zone.rooms():
        description = (room.description or "Empty room.").replace("\r", "")
        flags = " ".join(flag_letters(w) for w in room.room_flags.words())
        out.append(
            f"#{room.number.value:d}\n{room.name or 'Untitled'}{_TERMINATOR}\n{description}{_TERMINATOR}\n"
            f"{zone.number.value:d} {flags} {room.sector_type.id:d}\n"
        )
        for j in Direction:
            exit_ = room.exit(j)
            if exit_ is None:
                continue
            numbers = (
                door_number(exit_.exit_info),
                raw_or_none(exit_.key),
                raw_or_none(exit_.to_room),
                exit_.dclock,
                exit_.dchide,
                exit_.dcskill.id if exit_.dcskill else 0,
                exit_.dcmove,
                exit_.failsavetype,
                exit_.dcfailsave,
                raw_or_none(exit_.failroom),
                raw_or_none(exit_.totalfailroom),
            )
            description = exit_.general_description.replace("\r", "")
            out.append(f"D{j.id:d}\n{description}~\n{exit_.keyword}~\n{' '.join(str(x) for x in numbers)}\n")
        out += [f"E\n{x.keyword}~\n{x.description.replace(chr(13), '')}~\n" for x in room.ex_description]
        out.append("S\n")
        out += [f"T {t.value:d}\n" for t in room.proto_script]
    out.append("$~\n")
    return "".join(out)
