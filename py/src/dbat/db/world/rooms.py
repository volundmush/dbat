"""The room files, world/wld/<zone>.wld, as libs/dbat/src/db/world/rooms.cpp: one record per room.

#<vnum>
<name>~
<description>~
<zone> <flags> <flags> <flags> <flags> <sector>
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

from dbat.consts import STRING_TERMINATOR, WLD_PREFIX, Direction, ExitFlag, SaveKind, Sector
from dbat.db.world.boot import read_records
from dbat.db.world.load_rules import extra_description_ends_a_line, gravity_by_flags, gravity_by_vnum
from dbat.dg.triggers import read_trigger_line
from dbat.entities import Room, Zone
from dbat.game_enum import member_or
from dbat.io.reader import ascii_flags, c_atol, fields, scan_ints, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import flag_letters, genolc_zone_bottom, in_save_list, remove_from_save_list
from dbat.olc.genzon import create_world_index, find_zone_by_thing
from dbat.skills import Skill
from dbat.structs import GameWorld, extra_descr_data, room_direction_data
from dbat.util.log import mud_log
from dbat.vnum import obj_vnum, raw_or_none, room_vnum, vnum_or_none

__all__ = ["door_number", "read_room_file", "save_rooms"]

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


def _read_exit(reader: text_reader, room: Room, vnum: room_vnum, dir_: Direction) -> None:
    what = f"room #{vnum.value + 1:d}, direction D{dir_.id:d}"  # quirk: one past the room's vnum
    exit_ = room_direction_data()
    room.set_exit(dir_, exit_)
    exit_.general_description = reader.tilde_string(what)
    exit_.keyword = reader.tilde_string(what)

    line = reader.line()
    n = [0] * 11
    if line is None or scan_ints(line, n) != 11:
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


def _read_room(g: GameWorld, reader: text_reader, vnum: room_vnum) -> None:
    what = f"room #{vnum.value:d}"
    zone = find_zone_by_thing(g, vnum)
    if zone is None:
        raise reader.fail(f"room #{vnum.value:d} is outside of any zone")
    if g.rooms.find(vnum) is not None:
        raise reader.fail(f"room #{vnum.value:d} is defined twice")

    room = g.rooms.emplace(vnum)
    room.zone = zone
    room.number = vnum
    room.name = reader.tilde_string(what)
    room.description = reader.tilde_string(what)

    line = reader.line()
    if line is None:
        raise reader.fail(f"room #{vnum.value:d}: the file ends before its flags and sector")
    f = fields(line)
    f.number(0)
    flags = [f.word("", 127) for _ in range(4)]
    sector = f.number(0)
    if f.count != 6:
        raise reader.fail(f"room #{vnum.value:d}: expected its zone, 4 flags and its sector, got '{line}'")
    for i in range(4):
        room.room_flags = room.room_flags.with_word(i, ascii_flags(flags[i], 0, "asciiflag_conv"))
    room.sector_type = member_or(Sector, sector, Sector.INSIDE, f"room #{vnum.value:d}")

    room.func = None
    room.light = 0
    room.timed = -1
    room.dmg = 0
    room.gravity = 0
    gravity_by_flags(room)
    gravity_by_vnum(room, vnum)
    room.dir_option = [None] * len(Direction)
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
                descr = extra_descr_data()
                descr.keyword = reader.tilde_string(what)
                descr.description = reader.tilde_string(what)
                extra_description_ends_a_line(descr)
                room.ex_description.insert(0, descr)  # push_front: newest first
            case "S":  # the end of the room, and then its triggers
                while reader.peek_letter() == "T":
                    read_trigger_line(g, reader.line() or "", room)
                return
            case _:
                raise reader.fail(
                    f"room #{vnum.value:d}: expected D (an exit), E (an extra description) or S (the end), got '{line}'"
                )


def read_room_file(g: GameWorld, reader: text_reader) -> None:
    read_records(reader, "world", lambda r, vnum: _read_room(g, r, room_vnum(vnum)))


def save_rooms(g: GameWorld, zone_num: Zone | None) -> bool:
    """Writes every room of the zone to <zone>.wld; False, having logged why, if it couldn't."""
    if zone_num is None:
        mud_log("SYSERR: no zone given.")
        return False
    mud_log(
        "GenOLC: save_rooms: Saving rooms in zone #{:d} ({:d}-{:d}).",
        zone_num.number,
        genolc_zone_bottom(g, zone_num),
        zone_num.top,
    )
    out = text_writer(f"{WLD_PREFIX}{zone_num.number.value:d}.wld")
    for n in range(genolc_zone_bottom(g, zone_num), zone_num.top + 1):
        room = g.rooms.find(room_vnum(n))
        if room is None:
            continue
        description = (room.description or "Empty room.").replace("\r", "")
        assert room.zone is not None
        words = room.room_flags.words()
        out.write(
            f"#{room.number.value:d}\n"
            f"{room.name or 'Untitled'}{_TERMINATOR}\n"
            f"{description}{_TERMINATOR}\n"
            f"{room.zone.number.value:d} {flag_letters(words[0])} {flag_letters(words[1])} "
            f"{flag_letters(words[2])} {flag_letters(words[3])} {room.sector_type.id:d}\n"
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
            out.write(
                f"D{j.id:d}\n{exit_.general_description.replace(chr(13), '')}~\n{exit_.keyword}~\n"
                + " ".join(str(x) for x in numbers)
                + "\n"
            )
        for xdesc in room.ex_description:
            out.write(f"E\n{xdesc.keyword}~\n{xdesc.description.replace(chr(13), '')}~\n")
        out.write("S\n")
        for t in room.proto_script:
            out.write(f"T {t.value:d}\n")
    out.write("$~\n")

    if not out.commit():
        mud_log("SYSERR: save_rooms: can't write {}", out.path)
        return False
    if in_save_list(g, zone_num.number, SaveKind.WLD):
        remove_from_save_list(g, zone_num.number, SaveKind.WLD)
        create_world_index(g, zone_num.number, "wld")
        mud_log("GenOLC: save_rooms: Saving rooms '{}'", out.path)
    return True
