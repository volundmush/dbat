"""The trigger files, world/trg/<zone>.trg, as libs/dbat/src/db/world/triggers.cpp: one record per trigger; and the
"T <vnum>" lines of the room, mob and object files that attach one.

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

from dbat.consts import STRING_TERMINATOR, AdminLevel, LogLevel, ScriptType
from dbat.dg.diagnostics import report_compile_errors
from dbat.dg.program import lex
from dbat.dg.triggers import TriggerPrototype, owner_type
from dbat.dg.wizard import type_family
from dbat.entities import Character, ObjectTemplate, Room, Zone
from dbat.flags import flag_letters
from dbat.game_enum import member_or
from dbat.legacy.text import TextReader, ascii_flags, scanf
from dbat.structs import GameWorld
from dbat.util.log import mud_log, mudlog
from dbat.vnum import trig_vnum

__all__ = ["dumps", "loads", "read_trigger_line"]

_TERMINATOR = chr(STRING_TERMINATOR)


def _read_trigger(g: GameWorld, reader: TextReader, vnum: trig_vnum) -> None:
    what = f"trig vnum {vnum.value:d}"
    name = reader.tilde_string(what)

    line = reader.line()
    if line is None:
        raise reader.fail(f"trigger #{vnum.value:d}: the file ends before its attach type and flags")
    s = scanf(line, "%d %255s %d")
    if s.read < 2:
        raise reader.fail(f"trigger #{vnum.value:d}: expected its attach type and flags, got '{line}'")
    attach_type, flags, narg = s

    arglist = reader.tilde_string(what)
    script = reader.tilde_string(what)

    if g.trigger_prototypes.find(vnum) is not None:
        mud_log(f"SYSERR: trigger #{vnum.value} is defined twice; ignoring the second one.")
        return

    trig = TriggerPrototype(vnum=vnum)
    trig.name = name
    trig.attach_type = member_or(ScriptType, attach_type, ScriptType.MOB, what)
    family = type_family(trig.attach_type)
    trig.trigger_type = reader.flags(family, [ascii_flags(flags, 0, "asciiflag_conv")], what).word(0)
    trig.narg = narg if s.read == 3 else 0
    trig.arglist = arglist
    trig.program = lex(script, "* Empty script")  # an empty script gets a placeholder
    g.trigger_prototypes.insert(vnum, trig)

    report_compile_errors(trig)


def loads(g: GameWorld, reader: TextReader) -> None:
    """A trigger file's triggers, into g.trigger_prototypes; LoadError if it can't be read."""
    for vnum in reader.records("trg"):
        _read_trigger(g, reader, trig_vnum(vnum))


def dumps(zone: Zone) -> str:
    """The zone's trigger file: every trigger in its range."""
    g = zone.world
    out: list[str] = []
    for i in range(zone.bot, zone.top + 1):
        trig = g.trigger_prototypes.find(trig_vnum(i))
        if trig is None:
            continue
        out.append(
            f"#{i:d}\n{trig.name or 'unknown trigger'}{_TERMINATOR}\n"
            f"{trig.attach_type.id:d} {flag_letters(trig.trigger_type)} {trig.narg:d}\n"
            f"{trig.arglist}{_TERMINATOR}\n"
        )
        # the script, one line per command
        out.append("* Empty script" if trig.program is None else "".join(f"{ln.text}\n" for ln in trig.program.lines))
        out.append(f"{_TERMINATOR}\n")
    out.append(f"${_TERMINATOR}\n")
    return "".join(out)


def read_trigger_line(line: str, proto: Character | ObjectTemplate | Room) -> None:
    """A prototype's "T <vnum>" line: the trigger added to its proto_script, and a room's attached at once."""
    g = proto.world
    s = scanf(line, "%7s %d")
    if s.read != 2:
        if owner_type(proto) == ScriptType.OBJECT:
            mudlog(
                g,
                LogLevel.BRIEF,
                AdminLevel.BUILDER,
                True,
                f"SYSERR: dg_obj_trigger() : Error assigning trigger! - Line was:\n  {line}",
            )
        else:
            mudlog(
                g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"SYSERR: Error assigning trigger! - Line was\n  {line}"
            )
        return
    vnum = trig_vnum(s[1])
    trigger = g.trigger_prototypes.find(vnum)
    if trigger is None:
        proto.log_missing_prototype_trigger(vnum)
        return
    proto.proto_script.append(vnum)
    proto.take_prototype_trigger(trigger)
