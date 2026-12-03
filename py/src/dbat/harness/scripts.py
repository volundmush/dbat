"""Every trigger in a world, each run on its own, as libs/dbat/tests/test_scripts.cpp runs them, and compared with its
transcript (PYTHON_PORT.md §9.1, P4):

    python -m dbat.harness.scripts SET [--record] [VNUM-PREFIX]
    python -m dbat.harness.scripts TRANSCRIPT [--world DIR | --synthetic] [--stubbed] [VNUM-PREFIX]

SET is fixture, synthetic (the reference in py/tests/reference/scripts) or real (the world DBAT_REAL_DATA names, its
reference beside it); --record writes what ran as the new reference. A TRANSCRIPT (what `dbat_test_scripts
--transcript FILE` wrote, with the same options) is only compared with; --stubbed is for one that tools/scripts_ref.sh
made, with every script run as if it were empty (dbat.dg.interpreter.stubbed). Each case is run in a process of its own
(forked after the boot, as the C++ forks), and is the same, different, or pending: it reached something the port
doesn't have (NotImplementedError). The report gives the counts and each different case's first different line; it
exits 0 if none is different.

What a case does is the C++ driver's, line for line: the trigger goes on a stand-in owner of its kind with every other
trigger taken off, where players called Actor and Witness stand; each of its types is fired through the game's own
dispatcher, with Actor doing it; the script queue runs after each; and the record has what each dispatcher returned,
what the players saw and saved, the owner's state, the stage room, how many characters and objects there are, and what
the game logged.
"""

from __future__ import annotations

import os
import re
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from dbat.commands.objects import find_eq_pos
from dbat.consts import (
    ALIAS_FILE,
    MAX_INPUT_LENGTH,
    NEW_OBJ_FILES,
    PASSES_PER_SEC,
    PLR_FILE,
    SCRIPT_VARS_FILE,
    SECS_PER_MUD_DAY,
    AdminLevel,
    Direction,
    MobTrig,
    ObjTrig,
    OcmdWhere,
    ScriptType,
    WearSlot,
    WldTrig,
)
from dbat.db.fileop import player_path
from dbat.db.players.script_vars import save_char_vars
from dbat.dg import dispatch as T
from dbat.dg import interpreter as dg_run
from dbat.dg.language import check_hour_triggers, check_random_triggers
from dbat.entities import Character, Object
from dbat.entities.characters import read_mobile
from dbat.entities.objects import read_object
from dbat.entities.relocate import char_to_room, obj_to_room
from dbat.entities.room_utils import room_of
from dbat.harness import th
from dbat.harness.cases import REFERENCE, Outcome, Tally, read_transcripts, write_transcript
from dbat.io.reader import ascii_flags
from dbat.structs import GameWorld
from dbat.systems.fight import set_fighting
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import circle_srandom
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = ["main", "run"]

TRANSCRIPT_TIME = 1700000000  # the clock, stopped
CAST_SPELL = 1
SYNTHETIC = th.FIXTURE.parents[1] / "scripts"


def _bit(t: MobTrig | ObjTrig | WldTrig | OcmdWhere) -> int:
    return t.word(0)  # pyright: ignore[reportArgumentType]


@dataclass(slots=True)
class trigger:
    """A trigger as its file has it."""

    vnum: int = 0
    attach: ScriptType = ScriptType.MOB
    types: int = 0
    narg: int = 0
    arglist: str = ""


def _lines_of(text: str) -> list[str]:
    lines: list[str] = []
    at = 0
    while at < len(text):
        eol = text.find("\n", at)
        lines.append(text[at:eol] if eol != -1 else text[at:])
        at = len(text) if eol == -1 else eol + 1
    return lines


def read_triggers() -> list[trigger]:
    """The triggers in the booted world's trigger files, in file order. Each is "#vnum", its name up to a ~, a line
    "attach-type flags narg", its argument list up to a ~, and its script up to a ~."""
    found: list[trigger] = []
    names = sorted(n for n in os.listdir("world/trg") if ".trg" in n) if os.path.isdir("world/trg") else []
    for name in names:
        lines = _lines_of(th.th_file_text("world/trg/" + name))
        i = 0
        while i < len(lines):
            if len(lines[i]) < 2 or lines[i][0] != "#" or not lines[i][1].isdigit():
                i += 1
                continue
            t = trigger(vnum=int(re.match(r"\d+", lines[i][1:])[0]))  # type: ignore[index]
            j = i + 1
            while j < len(lines) and "~" not in lines[j]:  # the name
                j += 1
            j += 1
            if j >= len(lines):
                break
            m = re.match(r"\s*(-?\d+)\s+(\S{1,127})(?:\s+(-?\d+))?", lines[j])
            if m is None:
                i += 1
                continue
            t.attach = nn(ScriptType.by_id(int(m[1])))
            t.narg = int(m[3]) if m[3] is not None else 0
            t.types = ascii_flags(m[2], 0, "asciiflag_conv")
            args = ""
            j += 1
            while j < len(lines):  # the argument list
                tilde = lines[j].find("~")
                args += ("" if not args else " ") + (lines[j][:tilde] if tilde != -1 else lines[j])
                if tilde != -1:
                    break
                j += 1
            t.arglist = args.strip()
            found.append(t)
            i = j + 1
    return found


def strip_zone_commands() -> None:
    """So that only the trigger being tested runs: the zones load nothing at boot."""
    if not os.path.isdir("world/zon"):
        return
    for name in os.listdir("world/zon"):
        if ".zon" not in name:
            continue
        path = "world/zon/" + name
        text = th.th_file_text(path)
        out = ""
        at = 0
        tildes = 0  # the header: #vnum, name~, builders~, then one line of numbers
        header = True
        while at < len(text):
            eol = text.find("\n", at)
            line = text[at : eol + 1] if eol != -1 else text[at:]
            at = len(text) if eol == -1 else eol + 1
            if header:
                out += line
                if "~" in line:
                    tildes += 1
                    if tildes == 2:  # the numbers line follows
                        nxt = text.find("\n", at)
                        out += text[at : nxt + 1] if nxt != -1 else text[at:]
                        at = len(text) if nxt == -1 else nxt + 1
                        header = False
                continue
            if line[:1] in ("S", "$"):  # the end of the zone's commands, and what follows
                out += line + text[at:]
                break
        from dbat.io.files import encode, write_bytes

        write_bytes(path, encode(out))


def add_synthetic_triggers() -> None:
    """--synthetic: the triggers in tests/scripts join the fixture's, in the trigger index."""
    from dbat.io.files import encode, write_bytes

    strip_zone_commands()
    index = th.th_file_text("world/trg/index")
    if index.endswith("$\n"):
        index = index[:-2]
    for name in sorted(n for n in os.listdir(SYNTHETIC) if ".trg" in n):
        write_bytes("world/trg/" + name, encode(th.th_file_text(str(SYNTHETIC / name))))
        index += name + "\n"
    index += "$\n"
    write_bytes("world/trg/index", encode(index))


# ---- The stage ----------------------------------------------------------------------------------------------------


def _first_room_from(g: GameWorld, lo: int, hi: int) -> int:
    for v in range(lo, hi + 1):
        if g.rooms.find(room_vnum(v)) is not None:
            return v
    return -1


def _first_mob_from(g: GameWorld, lo: int, hi: int) -> int:
    for n in range(lo, hi + 1):
        if g.mob_prototypes.find(mob_vnum(n)) is not None:
            return n
    return -1


def _first_obj_from(g: GameWorld, lo: int, hi: int) -> int:
    for v in range(lo, hi + 1):
        if g.object_prototypes.find(obj_vnum(v)) is not None:
            return v
    return -1


synthetic_zone = -1  # --synthetic: its triggers all play in the fixture's own zone
saved_variables = False  # --synthetic: Actor comes into the game with saved script variables, which it reads


def _in_zone_or_world(g: GameWorld, vnum: int, first: object) -> int:
    """The trigger's zone's first, or the world's."""
    lo = (synthetic_zone if synthetic_zone >= 0 else vnum // 100) * 100
    found = first(g, lo, lo + 99)  # type: ignore[operator]
    return found if found >= 0 else first(g, 0, 999999)  # type: ignore[operator]


def _remove_player_files(name: str) -> None:
    for mode in (PLR_FILE, SCRIPT_VARS_FILE, NEW_OBJ_FILES, ALIAS_FILE):
        path = player_path(mode, name)
        if path is not None and os.path.exists(path):
            os.unlink(path)


def _player_in(g: GameWorld, name: str, admlevel: AdminLevel, room: room_vnum) -> Character:
    _remove_player_files(name)
    path = player_path(SCRIPT_VARS_FILE, name)
    if saved_variables and name == "Actor" and path is not None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fl:
            fl.write("savedvar 0 a saved value\nincontext 5 in context five\n\nbare\n")
    ch = th.th_player(g, name, admlevel)
    ch.leave()
    char_to_room(g, ch, room)
    th.th_take_output(g, ch)
    return ch


# ---- Running the queue --------------------------------------------------------------------------------------------


MAX_EVENTS = 400  # events run after one firing
MAX_WAIT = 2 * SECS_PER_MUD_DAY * PASSES_PER_SEC  # two game days of pulses


def _next_due(g: GameWorld) -> int:
    due = g.scheduler.next_due()
    return due if due is not None else -1


def _run_queue(g: GameWorld, out: list[str]) -> None:
    """Runs the waiting scripts as their waits come due, until none waits or a limit is reached."""
    start = g.pulse
    n = 0
    while n < MAX_EVENTS and not g.scheduler.empty():
        due = _next_due(g)
        if due > start + MAX_WAIT:
            break
        g.pulse = max(g.pulse, due)
        g.scheduler.process(g)
        n += 1
    if not g.scheduler.empty():
        out.append(str_format("(still waiting after {:d} events, {:d} pulses)\n", n, g.pulse - start))


# ---- Firing -------------------------------------------------------------------------------------------------------


@dataclass
class stage:
    t: trigger
    room: room_vnum = field(default_factory=lambda: room_vnum(0))
    actor: Character | None = None
    witness: Character | None = None
    owner_id: int = 0  # a mob's or object's id
    prop: Object | None = None  # an object for receive and the like, carried by Actor


def _owner_mob(g: GameWorld, s: stage) -> Character | None:
    return g.characters.find(s.owner_id)


def _owner_obj(g: GameWorld, s: stage) -> Object | None:
    return g.objects.find(s.owner_id)


def _owner_here(g: GameWorld, s: stage) -> bool:
    if s.t.attach == ScriptType.MOB:
        return _owner_mob(g, s) is not None
    if s.t.attach == ScriptType.OBJECT:
        return _owner_obj(g, s) is not None
    return room_of(g, s.room) is not None


def _words_for(t: trigger) -> str:
    """What a speech, act or command trigger is listening for: its argument list, or a word when that's empty."""
    return "test" if not t.arglist or t.arglist == "*" else t.arglist


def _first_word(s: str) -> str:
    cut = [i for i in (s.find(" "), s.find("\t")) if i != -1]
    return s[: min(cut)] if cut else s


def _c_string(s: str) -> str:
    """s as it fits a MAX_INPUT_LENGTH buffer."""
    return s[: MAX_INPUT_LENGTH - 1]


def _fire_mob(g: GameWorld, s: stage, type_: int) -> str:
    mob = _owner_mob(g, s)
    assert mob is not None and s.actor is not None and s.witness is not None
    words = _words_for(s.t)
    text = _c_string(words)
    cmd = _c_string(_first_word(words))
    if type_ == _bit(MobTrig.RANDOM):
        T.mob_random(g, mob)
        return "ran"
    if type_ == _bit(MobTrig.COMMAND):
        return str_format("{:d}", int(T.mob_command(g, s.actor, cmd, "")))
    if type_ == _bit(MobTrig.SPEECH):
        T.mob_speech(g, s.actor, text)
        return "ran"
    if type_ == _bit(MobTrig.ACT):  # as act() sends it, ending in a line break
        T.mob_act(g, mob, (words + "\r\n")[: MAX_INPUT_LENGTH + 1], s.actor, s.witness, s.prop, None, "")
        return "ran"
    if type_ == _bit(MobTrig.DEATH):
        return str_format("{:d}", int(T.mob_death(g, mob, s.actor)))
    if type_ in (_bit(MobTrig.GREET), _bit(MobTrig.GREET_ALL)):
        return str_format("{:d}", int(T.mob_greet(g, s.actor, Direction.NORTH)))
    if type_ == _bit(MobTrig.ENTRY):
        return str_format("{:d}", int(T.mob_entry(g, mob)))
    if type_ == _bit(MobTrig.RECEIVE):
        return str_format("{:d}", int(T.mob_receive(g, mob, s.actor, s.prop))) if s.prop else "no prop"
    if type_ == _bit(MobTrig.FIGHT):
        set_fighting(g, mob, s.actor)
        T.mob_fight(g, mob)
        return "ran"
    if type_ == _bit(MobTrig.HITPRCNT):
        set_fighting(g, mob, s.actor)
        T.mob_hit_percent(g, mob)
        return "ran"
    if type_ == _bit(MobTrig.BRIBE):
        T.mob_bribe(g, mob, s.actor, max(s.t.narg, 1))
        return "ran"
    if type_ == _bit(MobTrig.LOAD):
        T.mob_load(g, mob)
        return "ran"
    if type_ == _bit(MobTrig.MEMORY):
        T.mob_greet_remembered(g, s.actor)
        if _owner_here(g, s):
            again = _owner_mob(g, s)
            assert again is not None
            T.mob_entry_remembered(g, again)
        return "ran"
    if type_ == _bit(MobTrig.CAST):
        return str_format("{:d}", int(T.mob_cast(g, s.actor, mob, CAST_SPELL)))
    if type_ == _bit(MobTrig.LEAVE):
        return str_format("{:d}", int(T.mob_leave(g, s.actor, Direction.NORTH)))
    if type_ == _bit(MobTrig.DOOR):
        return str_format("{:d}", int(T.mob_door(g, s.actor, 0, Direction.NORTH)))
    if type_ == _bit(MobTrig.TIME):
        T.mob_hour(g, mob)
        return "ran"
    return ""


def _fire_obj(g: GameWorld, s: stage, type_: int) -> str:
    obj = _owner_obj(g, s)
    assert obj is not None and s.actor is not None and s.witness is not None
    cmd = _c_string(_first_word(_words_for(s.t)))
    if type_ == _bit(ObjTrig.RANDOM):
        T.object_random(g, obj)
        return "ran"
    if type_ == _bit(ObjTrig.COMMAND):
        return str_format("{:d}", int(T.object_command(g, s.actor, cmd, "")))
    if type_ == _bit(ObjTrig.TIMER):
        T.object_timer(g, obj)
        return "ran"
    if type_ == _bit(ObjTrig.GET):
        return str_format("{:d}", int(T.object_get(g, obj, s.actor)))
    if type_ == _bit(ObjTrig.DROP):
        return str_format("{:d}", int(T.object_drop(g, obj, s.actor)))
    if type_ == _bit(ObjTrig.GIVE):
        return str_format("{:d}", int(T.object_give(g, obj, s.actor, s.witness)))
    if type_ == _bit(ObjTrig.WEAR):
        return str_format("{:d}", int(T.object_wear(g, obj, s.actor, WearSlot.LIGHT)))
    if type_ == _bit(ObjTrig.REMOVE):
        return str_format("{:d}", int(T.object_remove(g, obj, s.actor)))
    if type_ == _bit(ObjTrig.LOAD):
        return str_format("{:d}", int(T.object_load(g, obj)))
    if type_ == _bit(ObjTrig.CAST):
        return str_format("{:d}", int(T.object_cast(g, s.actor, obj, CAST_SPELL)))
    if type_ == _bit(ObjTrig.LEAVE):
        return str_format("{:d}", int(T.object_leave(g, room_of(g, s.room), s.actor, Direction.NORTH)))
    if type_ == _bit(ObjTrig.CONSUME):
        from dbat.consts import consume_cmd

        return str_format("{:d}", int(T.object_consume(g, obj, s.actor, consume_cmd.eat)))
    if type_ == _bit(ObjTrig.TIME):
        T.object_hour(g, obj)
        return "ran"
    return ""


def _fire_room(g: GameWorld, s: stage, type_: int) -> str:
    room = room_of(g, s.room)
    assert room is not None and s.actor is not None and s.witness is not None
    words = _words_for(s.t)
    text = _c_string(words)
    cmd = _c_string(_first_word(words))
    if type_ == _bit(WldTrig.RANDOM):
        T.room_random(g, room)
        return "ran"
    if type_ == _bit(WldTrig.COMMAND):
        return str_format("{:d}", int(T.room_command(g, s.actor, cmd, "")))
    if type_ == _bit(WldTrig.SPEECH):
        T.room_speech(g, s.actor, text)
        return "ran"
    if type_ == _bit(WldTrig.RESET):
        T.room_reset(g, room)
        return "ran"
    if type_ == _bit(WldTrig.ENTER):
        return str_format("{:d}", int(T.room_enter(g, room, s.actor, Direction.NORTH)))
    if type_ == _bit(WldTrig.DROP):
        return str_format("{:d}", int(T.room_drop(g, s.prop, s.actor))) if s.prop else "no prop"
    if type_ == _bit(WldTrig.CAST):
        return str_format("{:d}", int(T.room_cast(g, s.actor, s.witness, None, CAST_SPELL)))
    if type_ == _bit(WldTrig.LEAVE):
        return str_format("{:d}", int(T.room_leave(g, room, s.actor, Direction.NORTH)))
    if type_ == _bit(WldTrig.DOOR):
        return str_format("{:d}", int(T.room_door(g, s.actor, 0, Direction.NORTH)))
    if type_ == _bit(WldTrig.TIME):
        T.room_hour(g, room)
        return "ran"
    return ""


# ---- A case -------------------------------------------------------------------------------------------------------


def _set_stage(g: GameWorld, s: stage, out: list[str]) -> bool:
    """Puts the owner on the stage with only this trigger, and Actor, Witness and their prop beside it."""
    t = s.t
    found = _in_zone_or_world(g, t.vnum, _first_room_from)
    if found < 0:
        return False
    s.room = room_vnum(found)
    away = room_vnum(_first_room_from(g, 0, 999999))
    if away == s.room:
        away = room_vnum(_first_room_from(g, s.room.value + 1, 999999))

    builder = _player_in(g, "Builder", AdminLevel.IMPLEMENTOR, s.room)
    if t.attach == ScriptType.MOB:
        v = _in_zone_or_world(g, t.vnum, _first_mob_from)
        if v == -1:
            return False
        mob = read_mobile(g, mob_vnum(v))
        assert mob is not None
        char_to_room(g, mob, s.room)
        s.owner_id = mob.id
        th.th_type(g, builder, str_format("detach mob {:d} all", v))
        attach = str_format("attach mob {:d} {:d}", t.vnum, v)
    elif t.attach == ScriptType.OBJECT:
        v = _in_zone_or_world(g, t.vnum, _first_obj_from)
        if v == -1:
            return False
        obj = read_object(g, obj_vnum(v))
        assert obj is not None
        builder.inventory.add(obj)
        s.owner_id = obj.id
        th.th_type(g, builder, str_format("detach obj {:d} all", v))
        attach = str_format("attach obj {:d} {:d}", t.vnum, v)
    else:
        th.th_type(g, builder, "detach room all")
        attach = str_format("attach room {:d} .", t.vnum)
    th.th_type(g, builder, attach)
    out.append(str_format("== setup: {}", th.th_output(builder)))
    th.th_take_output(g, builder)
    builder.leave()
    char_to_room(g, builder, away)

    s.actor = _player_in(g, "Actor", AdminLevel.MORTAL, s.room)
    s.witness = _player_in(g, "Witness", AdminLevel.MORTAL, s.room)
    prop = _first_obj_from(g, 0, 999999)
    if prop != -1:
        s.prop = read_object(g, obj_vnum(prop))
        s.actor.inventory.add(s.prop)
    if t.attach == ScriptType.OBJECT:  # where the object would be for its triggers to fire
        obj = _owner_obj(g, s)
        assert obj is not None
        obj.leave()
        carried = bool(
            t.types
            & (_bit(ObjTrig.DROP) | _bit(ObjTrig.GIVE) | _bit(ObjTrig.WEAR) | _bit(ObjTrig.REMOVE)
               | _bit(ObjTrig.CONSUME))
        ) or (bool(t.types & _bit(ObjTrig.COMMAND)) and bool(t.narg & _bit(OcmdWhere.INVEN)))  # fmt: skip
        commanded = bool(t.types & _bit(ObjTrig.COMMAND)) and not (
            t.narg & (_bit(OcmdWhere.INVEN) | _bit(OcmdWhere.ROOM))
        )
        pos = None
        if commanded:
            pos = find_eq_pos(g, s.actor, obj, "")
        if pos is not None:
            s.actor.equipment.equip(obj, pos)
        elif carried:
            s.actor.inventory.add(obj)
        else:
            obj_to_room(g, obj, s.room)
    return True


def play(g: GameWorld, t: trigger) -> str:
    """One case's record."""
    out: list[str] = []
    circle_srandom(g, 5381 * 33 + t.vnum)
    s = stage(t)
    out.append(
        str_format(
            "== trigger {:d}: attach {:d}, types {:d}, narg {:d}, args '{}'\n", t.vnum, t.attach.id, t.types, t.narg,
            t.arglist,
        )
    )  # fmt: skip
    if not _set_stage(g, s, out):
        out.append("(no stage for it)\n")
        return "".join(out)
    th.th_flush_log()
    log_from = os.path.getsize("test.log")
    for bit in range(32):
        type_ = 1 << bit
        if not (t.types & type_) or not _owner_here(g, s):
            continue
        fire = _fire_mob if t.attach == ScriptType.MOB else _fire_obj if t.attach == ScriptType.OBJECT else _fire_room
        did = fire(g, s, type_)
        if not did:
            continue
        out.append(str_format("-- fired type bit {:d}: {}\n", bit, did))
        _run_queue(g, out)
    # and as the game's own pulse finds random and time triggers
    if (t.types & _bit(MobTrig.RANDOM)) and _owner_here(g, s):
        out.append("-- the random check\n")
        check_random_triggers(g)
        _run_queue(g, out)
    if (t.types & _bit(MobTrig.TIME)) and _owner_here(g, s):
        out.append("-- the time check\n")
        check_hour_triggers(g)
        _run_queue(g, out)

    assert s.actor is not None and s.witness is not None
    out.append(th.th_write_case_record(g, [s.actor, s.witness], False))
    save_char_vars(g, s.actor)
    path = player_path(SCRIPT_VARS_FILE, "Actor")
    if path is not None:
        out.append(str_format("== Actor's variables:\n{}", th.th_file_text(path)))
    out.append(str_format("== owner: {}\n", "here" if _owner_here(g, s) else "gone"))
    line = ""
    room = room_of(g, s.room)
    assert room is not None
    for id_ in room.people.ids():
        who = g.characters.find(id_)
        if who is not None:
            line += str_format(" {}", who.display_name())
    for id_ in room.contents.ids():
        o = g.objects.find(id_)
        if o is not None:
            line += str_format(" #{:d}", o.item_number.value if o.item_number is not None else -1)
    out.append(str_format("== stage room {:d}:{}\n", s.room, line))
    out.append(str_format("== world: {:d} characters, {:d} objects\n", len(g.characters), len(g.objects)))
    th.th_flush_log()
    log = th.th_file_text("test.log")
    out.append("== log:\n")
    from dbat.io.files import encode

    data = encode(log)
    tail = data[log_from:].decode("utf-8", "surrogateescape") if len(data) > log_from else ""
    for logged in _lines_of(tail):
        if "(+0x" in logged or (logged.endswith("]") and " [0x" in logged):
            continue  # a backtrace's frames: addresses in this one build
        stamp = logged.find(" :: ")  # the log's own time is the real clock's
        text = logged if stamp == -1 else logged[stamp + 4 :]
        where = text.find(" [trig #")
        if where != -1:
            text = text[:where] + " [trig ...]"  # where a script error was: each engine says it its own way
        out.append(text + "\n")
    return "".join(out)


def _case(g: GameWorld, t: trigger) -> tuple[str, str]:
    """Runs one case in a forked process: ("same text" status, the record), status "ok", "pending: why" or
    "crash: why"."""
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        try:
            text = play(g, t)
            status = "ok"
        except NotImplementedError as e:
            text, status = "", f"pending: {e}"
        except BaseException:
            text, status = "", "crash: " + traceback.format_exc(limit=8).replace("\n", "\n  ")
        with os.fdopen(w, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
            f.write(status + "\0" + text)
        os._exit(0)
    os.close(w)
    with os.fdopen(r, encoding="utf-8", errors="surrogateescape", newline="") as f:
        data = f.read()
    os.waitpid(pid, 0)
    status, _, text = data.partition("\0")
    return status or "crash: no report", text


def reference_for(name: str) -> tuple[Path, str | None, bool]:
    """A set's reference transcript, its world (None for the fixture) and whether it is the synthetic set: fixture and
    synthetic are in py/tests/reference/scripts; real is the world DBAT_REAL_DATA names (a copy of the real data, only
    ever read), its reference beside it, in DIR.reference (never committed)."""
    if name == "real":
        data = os.environ.get("DBAT_REAL_DATA")
        if not data:
            raise SystemExit("the real set needs DBAT_REAL_DATA: a copy of the real data")
        return Path(data + ".reference") / "scripts.txt.zst", data, False
    if name not in ("fixture", "synthetic"):
        raise SystemExit(f"no set {name!r}: fixture, synthetic or real")
    return REFERENCE / "scripts" / f"{name}.txt.zst", None, name == "synthetic"


def run(
    transcript: str | Path,
    world: str | None,
    synthetic: bool,
    only: str | None,
    stubbed: bool = False,
    record_to: str | Path | None = None,
    own_reference: bool = False,
) -> tuple[list[str], bool]:
    """Every trigger's case, compared with the transcript; with record_to, what ran is written there as the new
    reference. The report and whether every case was the same (against Python's own reference, own_reference, a
    pending case is not: see Tally.ok())."""
    from dbat.harness import cases as cases_module

    global synthetic_zone, saved_variables
    dg_run.stubbed = stubbed
    theirs = read_transcripts([transcript]) if Path(transcript).exists() else {}
    th.th_use_world(os.path.abspath(world) if world else None)
    synthetic_zone = 3 if synthetic else -1
    saved_variables = synthetic
    th.th_before_boot(add_synthetic_triggers if synthetic else strip_zone_commands)
    here = os.getcwd()
    try:
        g = th.th_boot_at(TRANSCRIPT_TIME)
    except NotImplementedError as e:  # the boot's own triggers reached something not yet ported
        os.chdir(here)
        return [f"every case pending: the boot reached {e}"], not own_reference
    cases_module.recording = record_to is not None
    tally = Tally()
    try:
        # The stopped clock can come before a world's own saved game time, which leaves the day and month negative;
        # the same afternoon everywhere, then, as the fixture has.
        g.time_info.hours = 13
        g.time_info.day = 16
        g.time_info.month = 11
        _run_queue(g, [])  # whatever the boot left waiting
        for t in read_triggers():
            if only and not str(t.vnum).startswith(only):
                continue
            status, ours = _case(g, t)
            what = f"trigger {t.vnum:d}"
            tally.add(what, Outcome(status, 0, ours), theirs.pop(what, None))
        if not only:
            tally.note_gone(theirs)
    finally:
        th.th_shutdown(g)
        os.chdir(here)
    if record_to is not None:
        write_transcript(record_to, tally.record or [])
    return tally.summary(), tally.ok(pending_allowed=not own_reference)


USAGE = """usage: python -m dbat.harness.scripts SET [--record] [VNUM-PREFIX]
       python -m dbat.harness.scripts TRANSCRIPT [--world DIR | --synthetic] [--stubbed] [VNUM-PREFIX]

SET is fixture, synthetic or real (DBAT_REAL_DATA: a copy of the real data); --record writes what ran as the new
reference. A TRANSCRIPT (an old C++ one, say) is compared with, never written."""


def main() -> int:
    args = sys.argv[1:]
    world = None
    synthetic = stubbed = record = False
    positional: list[str] = []
    while args:
        a = args.pop(0)
        if a == "--world":
            world = args.pop(0)
        elif a == "--synthetic":
            synthetic = True
        elif a == "--stubbed":
            stubbed = True
        elif a == "--record":
            record = True
        elif a.startswith("--"):
            print(USAGE, file=sys.stderr)
            return 2
        else:
            positional.append(a)
    if not positional:
        print(USAGE, file=sys.stderr)
        return 2
    only = positional[1] if len(positional) > 1 else None
    if positional[0] in ("fixture", "synthetic", "real"):
        transcript, world, synthetic = reference_for(positional[0])
        if record and only:
            print("--record runs every case: it can't take a VNUM-PREFIX", file=sys.stderr)
            return 2
        report, ok = run(transcript, world, synthetic, only, record_to=transcript if record else None,
                         own_reference=True)  # fmt: skip
        print("\n".join(report))
        return 0 if ok or record else 1
    if record:
        print("--record writes a SET's reference, not a TRANSCRIPT", file=sys.stderr)
        return 2
    report, ok = run(positional[0], world, synthetic, only, stubbed)
    print("\n".join(report))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
