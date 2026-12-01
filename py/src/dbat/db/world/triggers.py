"""The trigger files, world/trg/<zone>.trg, as libs/dbat/src/db/world/triggers.cpp: one record per trigger.

#<vnum>
<name>~
<attach type> <trigger flags> <numeric argument>
<argument>~
<script, a command to a line>
~
...
$~
"""

from __future__ import annotations

from dbat.consts import ADMLVL_GOD, LOG_BRF, STRING_TERMINATOR, TRG_PREFIX
from dbat.db.world.boot import read_records
from dbat.dg.diagnostics import report_compile_errors
from dbat.dg.language import find_trigger
from dbat.dg.program import lex
from dbat.entities import Zone
from dbat.io.reader import ascii_flags, fields, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import flag_letters
from dbat.olc.genzon import create_world_index
from dbat.structs import GameWorld, Trigger, trig_index_data
from dbat.util.cint import int8, uint32
from dbat.util.log import mud_log, mudlog
from dbat.vnum import trig_vnum

__all__ = ["read_trigger_file", "save_triggers"]

_TERMINATOR = chr(STRING_TERMINATOR)


def _read_trigger(g: GameWorld, reader: text_reader, vnum: trig_vnum) -> None:
    what = f"trig vnum {vnum.value:d}"
    name = reader.tilde_string(what)

    line = reader.line()
    if line is None:
        raise reader.fail(f"trigger #{vnum.value:d}: the file ends before its attach type and flags")
    f = fields(line)
    attach_type = f.number(0)
    flags = f.word("", 255)
    narg = f.number(0)
    if f.count < 2:
        raise reader.fail(f"trigger #{vnum.value:d}: expected its attach type and flags, got '{line}'")

    arglist = reader.tilde_string(what)
    script = reader.tilde_string(what)

    if g.trig_index.find(vnum) is not None:
        mud_log("SYSERR: trigger #{:d} is defined twice; ignoring the second one.", vnum.value)
        return

    trig = Trigger()
    index = trig_index_data(vnum=vnum, proto=trig)
    trig.index = index
    trig.name = name
    trig.attach_type = int8(attach_type) & 0xFF  # an int8_t cast, stored in a uint8_t
    trig.trigger_type = uint32(ascii_flags(flags, 0, "asciiflag_conv"))
    trig.narg = narg if f.count == 3 else 0
    trig.arglist = arglist
    trig.program = lex(script, "* Empty script")  # an empty script gets a placeholder
    g.trig_index.insert(vnum, index)

    report_compile_errors(g, trig)


def read_trigger_file(g: GameWorld, reader: text_reader) -> None:
    read_records(reader, "trg", lambda r, vnum: _read_trigger(g, r, trig_vnum(vnum)))


def save_triggers(g: GameWorld, in_zone: Zone) -> bool:
    """Writes every trigger of the zone to <zone>.trg; False, having logged why, if it couldn't."""
    zone = in_zone.number
    out = text_writer(f"{TRG_PREFIX}{zone.value:d}.trg")
    for i in range(in_zone.bot, in_zone.top + 1):
        rnum = find_trigger(g, trig_vnum(i))
        if rnum is None or rnum.proto is None:
            continue
        trig = rnum.proto
        out.print("#{:d}\n", i)
        out.write(
            f"{trig.name or 'unknown trigger'}{_TERMINATOR}\n"
            f"{trig.attach_type:d} {flag_letters(trig.trigger_type)} {trig.narg:d}\n"
            f"{trig.arglist}{_TERMINATOR}\n"
        )
        # the script, one line per command
        if trig.program is None:
            out.write("* Empty script")
        else:
            for ln in trig.program.lines:
                out.write(f"{ln.text}\n")
        out.write(f"{_TERMINATOR}\n")
    out.write(f"${_TERMINATOR}\n")

    if not out.commit():
        mudlog(g, LOG_BRF, ADMLVL_GOD, True, 'SYSERR: OLC: Can\'t write trig file "{}"', out.path)
        return False
    create_world_index(g, zone, "trg")
    return True
