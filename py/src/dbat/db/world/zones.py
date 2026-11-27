"""The zone files, world/zon/<zone>.zon, as libs/dbat/src/db/world/zones.cpp: a zone's header and its reset
commands. (Saving comes with mobs, objects and rooms, which the saved comments name: P2e.)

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

from dbat.io.reader import ascii_flags, fields, scan_ints, text_reader
from dbat.structs import GameWorld, reset_com, zone_data
from dbat.util.args import skip_spaces
from dbat.util.formatting import Char
from dbat.util.log import mud_log
from dbat.vnum import zone_vnum

__all__ = ["read_zone_file"]

_LONG_COMMANDS = "MOEPDTVG"  # the letters of the commands that take more than four numbers


def _count_commands(reader: text_reader) -> int:
    """How many commands a zone file holds, its "S" included, by the rule they are counted by before they are read:
    the lines after the first three that start with a command's letter and a space, or are just "S". (quirk:
    commands are read by a looser rule, passing over spaces before the letter, so an indented one is a count
    mismatch.)"""
    ahead = reader.copy()  # the count reads ahead
    for _ in range(3):
        ahead.line()
    count = 0
    while (line := ahead.line()) is not None:
        if (len(line) >= 2 and line[0] in "MOPGERDTV" and line[1] == " ") or line == "S":
            count += 1
    return count


def _up_to_tilde(line: str) -> str:
    """A string field of the header, which may end in a "~"."""
    end = line.find("~")
    return line if end == -1 else line[:end]


def read_zone_file(g: GameWorld, reader: text_reader) -> None:
    expected = _count_commands(reader)
    if expected == 0:
        raise reader.fail("the file holds no zone commands, not even the 'S' that ends them")

    zone = zone_data()
    version = 1

    line = reader.line()
    if line is not None and line.startswith("@"):
        f = fields(line[9:])
        version = f.number(version)
        if not line.startswith("@Version:") or not f.count:
            raise reader.fail(f"expected \"@Version: <number>\", got '{line}'")
        line = reader.line()
    if line is None or not line.startswith("#"):
        raise reader.fail("expected the zone's #<number>")
    f = fields(line[1:])
    zone.number = f.number_vnum(zone_vnum, zone.number)
    if not f.count:
        raise reader.fail("expected the zone's #<number>")
    n = zone.number.value

    if (line := reader.line()) is None:
        raise reader.fail(f"zone #{n:d}: the file ends before its builders")
    zone.builders = _up_to_tilde(line)
    if (line := reader.line()) is None:
        raise reader.fail(f"zone #{n:d}: the file ends before its name")
    zone.name = _up_to_tilde(line)
    if (line := reader.line()) is None:
        raise reader.fail(f"zone #{n:d}: the file ends before its numbers")

    # A version 1 zone with no builders line has its numbers where its name should be, and its first command where
    # its numbers should be: the commands then start with that line.
    first_command: str | None = None
    line_offset = 0
    if version >= 2:
        f = fields(line)
        zone.bot = f.number(zone.bot)
        zone.top = f.number(zone.top)
        zone.lifespan = f.number(zone.lifespan)
        zone.reset_mode = f.number(zone.reset_mode)
        flags = [f.word("") for _ in range(4)]
        zone.min_level = f.number(zone.min_level)
        zone.max_level = f.number(zone.max_level)
        if f.count != 10:
            raise reader.fail(
                f"zone #{n:d}: expected 10 numbers and flags (bottom, top, lifespan, reset mode, 4 flags, min and max "
                f"level), got {f.count:d}"
            )
        for i in range(4):
            zone.zone_flags.set_word(i, ascii_flags(flags[i], 0, "asciiflag_conv"))
    else:
        numbers = [0, 0, 0, 0]
        if scan_ints(line, numbers) != 4:
            mud_log("SYSERR: Format error in numeric constant line of {}, attempting to fix.", reader.name)
            if scan_ints(zone.name, numbers) != 4:
                raise reader.fail(
                    f"zone #{n:d}: expected 4 numbers (bottom, top, lifespan, reset mode), and there were none on "
                    "the line before either"
                )
            zone.name = zone.builders
            zone.builders = "None."
            first_command = line
            line_offset = 3  # quirk: the old count was off by three from here on
        zone.bot, zone.top, zone.lifespan, zone.reset_mode = numbers
    if zone.bot > zone.top:
        raise reader.fail(f"zone #{n:d}: its bottom ({zone.bot:d}) is above its top ({zone.top:d})")

    zone.cmd = [reset_com() for _ in range(expected)]
    read = 0
    while True:
        if first_command is not None:
            text = first_command
            first_command = None
        elif (nxt := reader.line()) is not None:
            text = nxt
        else:
            raise reader.fail(f"zone #{n:d}: the file ends before the 'S' that ends its commands")

        rest = skip_spaces(text)
        letter = rest[:1] or "\0"
        if letter != "*" and read >= expected:
            raise reader.fail(f"zone #{n:d}: more commands than the {expected:d} counted (is one indented?)")
        if letter == "*":
            continue

        cmd = zone.cmd[read]
        if letter in ("S", "$"):
            cmd.command = Char.of("S")
            break
        cmd.command = Char.of(letter)
        rest = rest[1:]

        f = fields(rest)
        if_flag = f.number(0)
        cmd.arg1 = f.number(cmd.arg1)
        cmd.arg2 = f.number(cmd.arg2)
        cmd.arg3 = f.number(cmd.arg3)
        if letter == "\0" or letter not in _LONG_COMMANDS:  # 4 numbers, as R
            ok = f.count == 4
        elif letter == "V":  # 6 numbers and 2 words
            cmd.arg4 = f.number(cmd.arg4)
            cmd.arg5 = f.number(cmd.arg5)
            name = f.word("", 79)
            value = f.until("", "\f\n\r\t\v", 79)
            ok = f.count == 8
            if ok:
                cmd.sarg1 = name
                cmd.sarg2 = value
        else:  # 6 numbers, or 5 with no percentage
            cmd.arg4 = f.number(cmd.arg4)
            cmd.arg5 = f.number(cmd.arg5)
            ok = f.count in (5, 6)
            if f.count == 5:
                cmd.arg5 = 0
        if not ok:
            raise reader.fail(f"zone #{n:d}: can't read the command '{text}'")
        cmd.if_flag = bool(if_flag)
        cmd.line = reader.line_number + line_offset
        read += 1

    if expected != read + 1:
        raise reader.fail(f"zone #{n:d}: {expected:d} commands were counted, but {read + 1:d} read")
    if g.zones.find(zone.number) is not None:
        raise reader.fail(f"zone #{n:d} is defined twice")
    g.zones.insert(zone.number, zone)
