"""Every trigger in a world, each run on its own, as libs/dbat/tests/test_scripts.cpp runs them, and compared with its
transcript (PYTHON_PORT.md §9.1, P4):

    python -m dbat.harness.scripts SET [--record] [VNUM-PREFIX]
    python -m dbat.harness.scripts TRANSCRIPT [--world DIR | --synthetic] [--stubbed] [VNUM-PREFIX]

SET is fixture, synthetic (the reference in py/tests/reference/scripts) or real (the world DBAT_REAL_DATA names, its
reference beside it); --record writes what ran as the new reference. A TRANSCRIPT (what `dbat_test_scripts
--transcript FILE` wrote, with the same options) is only compared with; --stubbed is for one that tools/scripts_ref.sh
made, with every script run as if it were empty (dbat.dg.run.stubbed). Each case is run in a process of its own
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

from dbat.commands.act_item import find_eq_pos
from dbat.consts import (
    ADMLVL_IMPL,
    ALIAS_FILE,
    MAX_INPUT_LENGTH,
    MOB_TRIGGER,
    NEW_OBJ_FILES,
    OBJ_TRIGGER,
    PASSES_PER_SEC,
    PLR_FILE,
    SCRIPT_VARS_FILE,
    SECS_PER_MUD_DAY,
    mob_trig,
    obj_trig,
    ocmd_where,
    wld_trig,
)
from dbat.db.fileop import player_path
from dbat.db.players.script_vars import save_char_vars
from dbat.dg import dg_triggers as T
from dbat.dg import run as dg_run
from dbat.dg.dg_event import event_process, queue_empty
from dbat.dg.dg_scripts import check_time_triggers, script_trigger_check
from dbat.entities.character_utils import char_get_name
from dbat.entities.characters import read_mobile
from dbat.entities.objects import read_object
from dbat.entities.relocate import char_from_room, char_to_room, equip_char, obj_from_char, obj_to_char, obj_to_room
from dbat.entities.room_utils import room_of
from dbat.flag_set import flag_set
from dbat.harness import th
from dbat.harness.cases import REFERENCE, Outcome, Tally, read_transcripts, write_transcript
from dbat.io.reader import ascii_flags
from dbat.structs import GameWorld, char_data, obj_data
from dbat.systems.fight import set_fighting
from dbat.util.formatting import str_format
from dbat.util.rng import circle_srandom
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = ["main", "run"]

TRANSCRIPT_TIME = 1700000000  # the clock, stopped
CAST_SPELL = 1
SYNTHETIC = th.FIXTURE.parents[1] / "scripts"


def _bit(t: mob_trig | obj_trig | wld_trig | ocmd_where) -> int:
    return flag_set(type(t), [t]).word(0)  # pyright: ignore[reportArgumentType]


@dataclass(slots=True)
class trigger:
    """A trigger as its file has it."""

    vnum: int = 0
    attach: int = 0  # MOB_TRIGGER, OBJ_TRIGGER or WLD_TRIGGER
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
            t.attach = int(m[1])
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
        if g.mob_proto.find(mob_vnum(n)) is not None:
            return n
    return -1


def _first_obj_from(g: GameWorld, lo: int, hi: int) -> int:
    for v in range(lo, hi + 1):
        if g.obj_proto.find(obj_vnum(v)) is not None:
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


def _player_in(g: GameWorld, name: str, admlevel: int, room: room_vnum) -> char_data:
    _remove_player_files(name)
    path = player_path(SCRIPT_VARS_FILE, name)
    if saved_variables and name == "Actor" and path is not None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fl:
            fl.write("savedvar 0 a saved value\nincontext 5 in context five\n\nbare\n")
    ch = th.th_player(g, name, admlevel)
    char_from_room(g, ch)
    char_to_room(g, ch, room)
    th.th_take_output(g, ch)
    return ch


# ---- Running the queue --------------------------------------------------------------------------------------------


MAX_EVENTS = 400  # events run after one firing
MAX_WAIT = 2 * SECS_PER_MUD_DAY * PASSES_PER_SEC  # two game days of pulses


def _next_due(g: GameWorld) -> int:
    assert g.event_q is not None
    due = -1
    for head in g.event_q.head:
        if head is not None and (due < 0 or head.key < due):
            due = head.key
    return due


def _run_queue(g: GameWorld, out: list[str]) -> None:
    """Runs the waiting scripts as their waits come due, until none waits or a limit is reached."""
    start = g.pulse
    n = 0
    while n < MAX_EVENTS and not queue_empty(g):
        due = _next_due(g)
        if due > start + MAX_WAIT:
            break
        g.pulse = max(g.pulse, due)
        event_process(g)
        n += 1
    if not queue_empty(g):
        out.append(str_format("(still waiting after {:d} events, {:d} pulses)\n", n, g.pulse - start))


# ---- Firing -------------------------------------------------------------------------------------------------------


@dataclass
class stage:
    t: trigger
    room: room_vnum = field(default_factory=lambda: room_vnum(0))
    actor: char_data | None = None
    witness: char_data | None = None
    owner_id: int = 0  # a mob's or object's id
    prop: obj_data | None = None  # an object for receive and the like, carried by Actor


def _owner_mob(g: GameWorld, s: stage) -> char_data | None:
    return g.characters.find(s.owner_id)


def _owner_obj(g: GameWorld, s: stage) -> obj_data | None:
    return g.objects.find(s.owner_id)


def _owner_here(g: GameWorld, s: stage) -> bool:
    if s.t.attach == MOB_TRIGGER:
        return _owner_mob(g, s) is not None
    if s.t.attach == OBJ_TRIGGER:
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
    if type_ == _bit(mob_trig.random):
        T.random_mtrigger(g, mob)
        return "ran"
    if type_ == _bit(mob_trig.command):
        return str_format("{:d}", int(T.command_mtrigger(g, s.actor, cmd, "")))
    if type_ == _bit(mob_trig.speech):
        T.speech_mtrigger(g, s.actor, text)
        return "ran"
    if type_ == _bit(mob_trig.act):  # as act() sends it, ending in a line break
        T.act_mtrigger(g, mob, (words + "\r\n")[: MAX_INPUT_LENGTH + 1], s.actor, s.witness, s.prop, None, "")
        return "ran"
    if type_ == _bit(mob_trig.death):
        return str_format("{:d}", int(T.death_mtrigger(g, mob, s.actor)))
    if type_ in (_bit(mob_trig.greet), _bit(mob_trig.greet_all)):
        return str_format("{:d}", int(T.greet_mtrigger(g, s.actor, 0)))
    if type_ == _bit(mob_trig.entry):
        return str_format("{:d}", int(T.entry_mtrigger(g, mob)))
    if type_ == _bit(mob_trig.receive):
        return str_format("{:d}", int(T.receive_mtrigger(g, mob, s.actor, s.prop))) if s.prop else "no prop"
    if type_ == _bit(mob_trig.fight):
        set_fighting(g, mob, s.actor)
        T.fight_mtrigger(g, mob)
        return "ran"
    if type_ == _bit(mob_trig.hitprcnt):
        set_fighting(g, mob, s.actor)
        T.hitprcnt_mtrigger(g, mob)
        return "ran"
    if type_ == _bit(mob_trig.bribe):
        T.bribe_mtrigger(g, mob, s.actor, max(s.t.narg, 1))
        return "ran"
    if type_ == _bit(mob_trig.load):
        T.load_mtrigger(g, mob)
        return "ran"
    if type_ == _bit(mob_trig.memory):
        T.greet_memory_mtrigger(g, s.actor)
        if _owner_here(g, s):
            again = _owner_mob(g, s)
            assert again is not None
            T.entry_memory_mtrigger(g, again)
        return "ran"
    if type_ == _bit(mob_trig.cast):
        return str_format("{:d}", int(T.cast_mtrigger(g, s.actor, mob, CAST_SPELL)))
    if type_ == _bit(mob_trig.leave):
        return str_format("{:d}", int(T.leave_mtrigger(g, s.actor, 0)))
    if type_ == _bit(mob_trig.door):
        return str_format("{:d}", int(T.door_mtrigger(g, s.actor, 0, 0)))
    if type_ == _bit(mob_trig.time):
        T.time_mtrigger(g, mob)
        return "ran"
    return ""


def _fire_obj(g: GameWorld, s: stage, type_: int) -> str:
    obj = _owner_obj(g, s)
    assert obj is not None and s.actor is not None and s.witness is not None
    cmd = _c_string(_first_word(_words_for(s.t)))
    if type_ == _bit(obj_trig.random):
        T.random_otrigger(g, obj)
        return "ran"
    if type_ == _bit(obj_trig.command):
        return str_format("{:d}", int(T.command_otrigger(g, s.actor, cmd, "")))
    if type_ == _bit(obj_trig.timer):
        T.timer_otrigger(g, obj)
        return "ran"
    if type_ == _bit(obj_trig.get):
        return str_format("{:d}", int(T.get_otrigger(g, obj, s.actor)))
    if type_ == _bit(obj_trig.drop):
        return str_format("{:d}", int(T.drop_otrigger(g, obj, s.actor)))
    if type_ == _bit(obj_trig.give):
        return str_format("{:d}", int(T.give_otrigger(g, obj, s.actor, s.witness)))
    if type_ == _bit(obj_trig.wear):
        return str_format("{:d}", int(T.wear_otrigger(g, obj, s.actor, 0)))
    if type_ == _bit(obj_trig.remove):
        return str_format("{:d}", int(T.remove_otrigger(g, obj, s.actor)))
    if type_ == _bit(obj_trig.load):
        return str_format("{:d}", int(T.load_otrigger(g, obj)))
    if type_ == _bit(obj_trig.cast):
        return str_format("{:d}", int(T.cast_otrigger(g, s.actor, obj, CAST_SPELL)))
    if type_ == _bit(obj_trig.leave):
        return str_format("{:d}", int(T.leave_otrigger(g, room_of(g, s.room), s.actor, 0)))
    if type_ == _bit(obj_trig.consume):
        from dbat.consts import consume_cmd

        return str_format("{:d}", int(T.consume_otrigger(g, obj, s.actor, consume_cmd.eat)))
    if type_ == _bit(obj_trig.time):
        T.time_otrigger(g, obj)
        return "ran"
    return ""


def _fire_room(g: GameWorld, s: stage, type_: int) -> str:
    room = room_of(g, s.room)
    assert room is not None and s.actor is not None and s.witness is not None
    words = _words_for(s.t)
    text = _c_string(words)
    cmd = _c_string(_first_word(words))
    if type_ == _bit(wld_trig.random):
        T.random_wtrigger(g, room)
        return "ran"
    if type_ == _bit(wld_trig.command):
        return str_format("{:d}", int(T.command_wtrigger(g, s.actor, cmd, "")))
    if type_ == _bit(wld_trig.speech):
        T.speech_wtrigger(g, s.actor, text)
        return "ran"
    if type_ == _bit(wld_trig.reset):
        T.reset_wtrigger(g, room)
        return "ran"
    if type_ == _bit(wld_trig.enter):
        return str_format("{:d}", int(T.enter_wtrigger(g, room, s.actor, 0)))
    if type_ == _bit(wld_trig.drop):
        return str_format("{:d}", int(T.drop_wtrigger(g, s.prop, s.actor))) if s.prop else "no prop"
    if type_ == _bit(wld_trig.cast):
        return str_format("{:d}", int(T.cast_wtrigger(g, s.actor, s.witness, None, CAST_SPELL)))
    if type_ == _bit(wld_trig.leave):
        return str_format("{:d}", int(T.leave_wtrigger(g, room, s.actor, 0)))
    if type_ == _bit(wld_trig.door):
        return str_format("{:d}", int(T.door_wtrigger(g, s.actor, 0, 0)))
    if type_ == _bit(wld_trig.time):
        T.time_wtrigger(g, room)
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

    builder = _player_in(g, "Builder", ADMLVL_IMPL, s.room)
    if t.attach == MOB_TRIGGER:
        v = _in_zone_or_world(g, t.vnum, _first_mob_from)
        if v == -1:
            return False
        mob = read_mobile(g, mob_vnum(v))
        assert mob is not None
        char_to_room(g, mob, s.room)
        s.owner_id = mob.id
        th.th_type(g, builder, str_format("detach mob {:d} all", v))
        attach = str_format("attach mob {:d} {:d}", t.vnum, v)
    elif t.attach == OBJ_TRIGGER:
        v = _in_zone_or_world(g, t.vnum, _first_obj_from)
        if v == -1:
            return False
        obj = read_object(g, obj_vnum(v))
        assert obj is not None
        obj_to_char(g, obj, builder)
        s.owner_id = obj.id
        th.th_type(g, builder, str_format("detach obj {:d} all", v))
        attach = str_format("attach obj {:d} {:d}", t.vnum, v)
    else:
        th.th_type(g, builder, "detach room all")
        attach = str_format("attach room {:d} .", t.vnum)
    th.th_type(g, builder, attach)
    out.append(str_format("== setup: {}", th.th_output(builder)))
    th.th_take_output(g, builder)
    char_from_room(g, builder)
    char_to_room(g, builder, away)

    s.actor = _player_in(g, "Actor", 0, s.room)
    s.witness = _player_in(g, "Witness", 0, s.room)
    prop = _first_obj_from(g, 0, 999999)
    if prop != -1:
        s.prop = read_object(g, obj_vnum(prop))
        obj_to_char(g, s.prop, s.actor)
    if t.attach == OBJ_TRIGGER:  # where the object would be for its triggers to fire
        obj = _owner_obj(g, s)
        assert obj is not None
        obj_from_char(g, obj)
        carried = bool(
            t.types
            & (_bit(obj_trig.drop) | _bit(obj_trig.give) | _bit(obj_trig.wear) | _bit(obj_trig.remove)
               | _bit(obj_trig.consume))
        ) or (bool(t.types & _bit(obj_trig.command)) and bool(t.narg & _bit(ocmd_where.inven)))  # fmt: skip
        commanded = bool(t.types & _bit(obj_trig.command)) and not (
            t.narg & (_bit(ocmd_where.inven) | _bit(ocmd_where.room))
        )
        pos = -1
        if commanded:
            pos = find_eq_pos(g, s.actor, obj, "")
        if pos >= 0:
            equip_char(g, s.actor, obj, pos)
        elif carried:
            obj_to_char(g, obj, s.actor)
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
            "== trigger {:d}: attach {:d}, types {:d}, narg {:d}, args '{}'\n", t.vnum, t.attach, t.types, t.narg,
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
        fire = _fire_mob if t.attach == MOB_TRIGGER else _fire_obj if t.attach == OBJ_TRIGGER else _fire_room
        did = fire(g, s, type_)
        if not did:
            continue
        out.append(str_format("-- fired type bit {:d}: {}\n", bit, did))
        _run_queue(g, out)
    # and as the game's own pulse finds random and time triggers
    if (t.types & _bit(mob_trig.random)) and _owner_here(g, s):
        out.append("-- the random check\n")
        script_trigger_check(g)
        _run_queue(g, out)
    if (t.types & _bit(mob_trig.time)) and _owner_here(g, s):
        out.append("-- the time check\n")
        check_time_triggers(g)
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
            line += str_format(" {}", char_get_name(who))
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
) -> tuple[list[str], bool]:
    """Every trigger's case, compared with the transcript; with record_to, what ran is written there as the new
    reference. The report and whether every case was the same."""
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
        return [f"every case pending: the boot reached {e}"], True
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
    return tally.summary(), tally.ok()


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
        report, ok = run(transcript, world, synthetic, only, record_to=transcript if record else None)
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
