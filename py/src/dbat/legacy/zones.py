"""The zone files, world/zon/<zone>.zon, as libs/dbat/src/db/world/zones.cpp: a zone's header and its reset
commands.

  @Version: 2
  #<zone>
  <builders>~
  <name>~
  <bottom> <top> <lifespan> <reset mode> <flags> <flags> <flags> <flags> <min level> <max level>
  <command> <if-flag> <arg1> <arg2> <arg3> [<arg4> <arg5>] [<sarg1> <sarg2>]	(comment)
  ...
  S
  $
"""

from __future__ import annotations

from dbat.consts import CUR_ZONE_VERSION, NO_ARG, AdminLevel, LogLevel
from dbat.entities import Zone
from dbat.legacy.text import TextReader, ascii_flags, scanf
from dbat.olc.genolc import flag_letters, genolc_zone_bottom
from dbat.structs import GameWorld, reset_com
from dbat.util.args import skip_spaces
from dbat.util.formatting import Char, str_format
from dbat.util.log import mud_log, mudlog
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, zone_vnum

__all__ = ["dumps", "loads"]

_LONG_COMMANDS = "MOEPDTVG"  # the letters of the commands that take more than four numbers


def _up_to_tilde(line: str) -> str:
    """A string field of the header, which may end in a "~"."""
    return line.split("~", 1)[0]


def _read_header(reader: TextReader, zone: Zone) -> tuple[int, str]:
    """The zone's number, builders and name: its file's version, and the line after them."""
    version = 1
    line = reader.line()
    if line is not None and line.startswith("@"):
        s = scanf(line[9:], "%d")
        version = s.get(0, version)
        if not line.startswith("@Version:") or not s.read:
            raise reader.fail(f"expected \"@Version: <number>\", got '{line}'")
        line = reader.line()
    if line is None or not line.startswith("#"):
        raise reader.fail("expected the zone's #<number>")
    (number,) = scanf(line[1:], "%d")
    if number is None:
        raise reader.fail("expected the zone's #<number>")
    zone.number = zone_vnum(number)
    for what in ("builders", "name", "numbers"):
        if (line := reader.line()) is None:
            raise reader.fail(f"zone #{number:d}: the file ends before its {what}")
        if what != "numbers":
            setattr(zone, what, _up_to_tilde(line))
    assert line is not None
    return version, line


def _read_numbers(reader: TextReader, zone: Zone, version: int, line: str) -> str | None:
    """The zone's range, lifespan, reset mode, flags and levels from line: and the first command, if a version 1 zone
    with no builders line has it there."""
    n = zone.number.value
    if version >= 2:
        s = scanf(line, "%d %d %d %d %s %s %s %s %d %d")
        if s.read != 10:
            raise reader.fail(
                f"zone #{n:d}: expected 10 numbers and flags (bottom, top, lifespan, reset mode, 4 flags, min and max "
                f"level), got {s.read:d}"
            )
        zone.bot, zone.top, zone.lifespan, zone.reset_mode = s[:4]
        zone.min_level, zone.max_level = s[8:]
        for i, word in enumerate(s[4:8]):
            zone.zone_flags = zone.zone_flags.with_word(i, ascii_flags(word, 0, "asciiflag_conv"))
        return None

    # A version 1 zone with no builders line has its numbers where its name should be, and its first command where
    # its numbers should be: the commands then start with that line.
    first_command: str | None = None
    s = scanf(line, "%d %d %d %d")
    if s.read != 4:
        mud_log("SYSERR: Format error in numeric constant line of {}, attempting to fix.", reader.name)
        s = scanf(zone.name, "%d %d %d %d")
        if s.read != 4:
            raise reader.fail(
                f"zone #{n:d}: expected 4 numbers (bottom, top, lifespan, reset mode), and there were none on the line "
                "before either"
            )
        zone.name = zone.builders
        zone.builders = "None."
        first_command = line
    zone.bot, zone.top, zone.lifespan, zone.reset_mode = s
    return first_command


def _read_command(reader: TextReader, n: int, cmd: reset_com, letter: str, rest: str, text: str) -> None:
    """A reset command's numbers (and a V's two words) from rest, the line after its letter."""
    n_args = 4 if letter == "\0" or letter not in _LONG_COMMANDS else 8 if letter == "V" else 6
    s = scanf(rest, ("%d " * min(n_args, 6)) + ("%79s %79[^\f\n\r\t\v]" if letter == "V" else ""))
    cmd.arg1, cmd.arg2, cmd.arg3 = s.get(1, cmd.arg1), s.get(2, cmd.arg2), s.get(3, cmd.arg3)
    if n_args == 4:  # 4 numbers, as R
        ok = s.read == 4
    elif letter == "V":  # 6 numbers and 2 words
        cmd.arg4, cmd.arg5 = s.get(4, cmd.arg4), s.get(5, cmd.arg5)
        ok = s.read == 8
        if ok:
            cmd.sarg1, cmd.sarg2 = s[6], s[7]
    else:  # 6 numbers, or 5 with no percentage
        cmd.arg4, cmd.arg5 = s.get(4, cmd.arg4), s.get(5, cmd.arg5)
        ok = s.read in (5, 6)
        if s.read == 5:
            cmd.arg5 = 0
    if not ok:
        raise reader.fail(f"zone #{n:d}: can't read the command '{text}'")
    cmd.if_flag = bool(s.get(0, 0))


def loads(g: GameWorld, reader: TextReader) -> None:
    """A zone file's zone, into g.zones; load_error if it can't be read."""
    zone = Zone(g)
    version, line = _read_header(reader, zone)
    n = zone.number.value
    first_command = _read_numbers(reader, zone, version, line)
    if zone.bot > zone.top:
        raise reader.fail(f"zone #{n:d}: its bottom ({zone.bot:d}) is above its top ({zone.top:d})")

    zone.cmd = []
    while True:
        if first_command is not None:
            text, first_command = first_command, None
        elif (nxt := reader.line()) is not None:
            text = nxt
        else:
            raise reader.fail(f"zone #{n:d}: the file ends before the 'S' that ends its commands")

        rest = skip_spaces(text)
        letter = rest[:1] or "\0"
        if letter == "*":
            continue
        cmd = reset_com()
        zone.cmd.append(cmd)
        if letter in ("S", "$"):
            cmd.command = Char.of("S")
            break
        cmd.command = Char.of(letter)
        _read_command(reader, n, cmd, letter, rest[1:], text)
        cmd.line = reader.line_number

    if g.zones.find(zone.number) is not None:
        raise reader.fail(f"zone #{n:d} is defined twice")
    g.zones.insert(zone.number, zone)


def _obj(g: GameWorld, n: int) -> tuple[int, str]:
    """An object's vnum and short description, for a saved command (the C++ assumes it exists: renum_zone_table()
    disabled any command whose didn't)."""
    proto = g.object_prototypes.find(obj_vnum(n))
    assert proto is not None
    return proto.vnum.value, proto.short_description


def dumps(g: GameWorld, zone: Zone) -> str:
    """The zone's file: its header and reset commands. (An unknown command is logged and left out.)"""
    words = zone.zone_flags.words()
    out = [
        f"@Version: {CUR_ZONE_VERSION:d}\n",
        str_format(
            "#{:d}\n{}~\n{}~\n{:d} {:d} {:d} {:d} {} {} {} {} {:d} {:d}\n",
            zone.number,
            zone.builders or "None.",
            zone.name or "undefined",
            genolc_zone_bottom(zone),
            zone.top,
            zone.lifespan,
            zone.reset_mode,
            *(flag_letters(w) for w in words),
            zone.min_level,
            zone.max_level,
        ),
    ]
    arg1 = arg2 = arg3 = NO_ARG
    for cmd in zone.cmd:
        letter = str(cmd.command)
        if letter == "S":
            break
        comment = ""
        match letter:
            case "M":
                proto = g.mob_proto(mob_vnum(cmd.arg1))
                assert proto is not None
                arg1, arg2, arg3, arg4, arg5 = proto.vnum.value, cmd.arg2, cmd.arg3, cmd.arg4, cmd.arg5
                comment = proto.short_descr
            case "O":
                arg1, comment = _obj(g, cmd.arg1)
                arg2, arg3, arg4, arg5 = cmd.arg2, cmd.arg3, cmd.arg4, cmd.arg5
            case "G":
                arg1, comment = _obj(g, cmd.arg1)
                arg2, arg3, arg4, arg5 = cmd.arg2, -1, -1, cmd.arg5
            case "E":
                arg1, comment = _obj(g, cmd.arg1)
                arg2, arg3, arg4, arg5 = cmd.arg2, cmd.arg3, -1, cmd.arg5
            case "P":
                arg1, comment = _obj(g, cmd.arg1)
                arg3 = _obj(g, cmd.arg3)[0]
                arg2, arg4, arg5 = cmd.arg2, -1, cmd.arg5
            case "D":
                arg1, arg2, arg3, arg4, arg5 = cmd.arg1, cmd.arg2, cmd.arg3, cmd.arg4, cmd.arg5
                room = g.rooms.find(room_vnum(cmd.arg1))
                comment = room.name if room is not None else ""
            case "R":
                arg1 = cmd.arg1
                arg2, comment = _obj(g, cmd.arg2)
                arg3, arg4, arg5 = -1, cmd.arg4, cmd.arg5
            case "T":
                arg1, arg2, arg3, arg4, arg5 = cmd.arg1, cmd.arg2, cmd.arg3, -1, cmd.arg5  # type, vnum, room
                trig = g.trigger_prototypes.find(trig_vnum(arg2))
                assert trig is not None
                comment = trig.name
            case "V":
                arg1, arg2, arg3, arg4, arg5 = cmd.arg1, cmd.arg2, cmd.arg3, -1, cmd.arg5  # type, context, room
            case "*":  # invalid commands are replaced with "*"
                continue
            case _:
                mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True,
                       "SYSERR: OLC: z_save_to_disk(): Unknown cmd '{:c}' - NOT saving", cmd.command)  # fmt: skip
                continue
        numbers = f"{letter} {int(cmd.if_flag):d} {arg1:d} {arg2:d} {arg3:d} {arg4:d} {arg5:d}"
        out.append(f"{numbers} \t({comment})\n" if letter != "V" else f"{numbers} {cmd.sarg1} {cmd.sarg2}\n")
    out.append("S\n$\n")
    return "".join(out)
