"""The trigger dispatchers, as libs/dbat/src/dg/dg_triggers.cpp. Every dispatcher fires its owner's triggers of one
type through _fire(): it says which of them fire (the test), what variables each gets before it runs, and whether to go
on to the next after one has run. What differs between them is only that, and what they make of the result."""

from __future__ import annotations

from collections.abc import Callable
from enum import IntEnum

from dbat.consts import (
    ADMLVL_IMMORT,
    NUM_OF_DIRS,
    NUM_WEARS,
    OBJ_ID_BASE,
    OBJ_ID_MAX,
    SCRIPT_ERROR_CODE,
    TRIG_NEW,
    UID_CHAR,
    aff_flag,
    cmd_door,
    consume_cmd,
    dirs,
    extra_flag,
    mob_trig,
    obj_trig,
    ocmd_where,
    pref_flag,
    rev_dir,
    wld_trig,
)
from dbat.dg.dg_db_scripts import owner_ptr
from dbat.dg.dg_scripts import trig_get_vnum
from dbat.dg.dg_variables import add_var
from dbat.dg.run import run_result, script_driver, trigger_ready
from dbat.entities.accessors import char_by_id, char_get_fighting, obj_by_id
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_can_see,
    char_is_awake,
    char_is_dead,
    char_is_npc,
    char_prf_flagged,
    getCurPL,
    getEffMaxPL,
)
from dbat.entities.room_utils import room_of
from dbat.flag_set import flag_set
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, obj_data, room_data, script_memory, trig_data
from dbat.util.args import skip_spaces
from dbat.util.cint import cdiv
from dbat.util.ctype import is_punct, is_space, to_lower
from dbat.util.formatting import Char, str_format
from dbat.util.log import mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import str_eq_nocase

__all__ = [
    "act_mtrigger",
    "add_char_uid_var",
    "add_obj_uid_var",
    "bribe_mtrigger",
    "cast_mtrigger",
    "cast_otrigger",
    "cast_wtrigger",
    "command_mtrigger",
    "command_otrigger",
    "command_wtrigger",
    "consume_otrigger",
    "death_mtrigger",
    "dg_gods",
    "door_mtrigger",
    "door_wtrigger",
    "drop_otrigger",
    "drop_wtrigger",
    "enter_wtrigger",
    "entry_memory_mtrigger",
    "entry_mtrigger",
    "fight_mtrigger",
    "find_obj",
    "get_otrigger",
    "give_otrigger",
    "greet_memory_mtrigger",
    "greet_mtrigger",
    "hitprcnt_mtrigger",
    "leave_mtrigger",
    "leave_otrigger",
    "leave_wtrigger",
    "load_mtrigger",
    "load_otrigger",
    "random_mtrigger",
    "random_otrigger",
    "random_wtrigger",
    "receive_mtrigger",
    "remove_otrigger",
    "reset_wtrigger",
    "speech_mtrigger",
    "speech_wtrigger",
    "time_mtrigger",
    "time_otrigger",
    "time_wtrigger",
    "timer_otrigger",
    "valid_dg_target",
    "wear_otrigger",
]


class dg_gods(IntEnum):
    """valid_dg_target()'s gods: whether the ones who can't be forced are refused."""

    allow = 0
    refuse = 1


def _bits(*types: mob_trig | obj_trig | wld_trig) -> int:
    return flag_set(type(types[0]), list(types)).word(0)  # pyright: ignore[reportArgumentType]


# What _fire() does after a trigger has run: True is "stop"
def _stop_at_first(_: run_result) -> bool:
    return True


def _go_on(_: run_result) -> bool:
    return False


def _no_vars(_: trig_data) -> None:
    pass


def _ready(g: GameWorld, t: trig_data) -> bool:
    """Whether t can run now: it compiled and isn't running already."""
    return trigger_ready(g, t, t.trigger_type)


def _chance(g: GameWorld, t: trig_data) -> bool:
    """Whether t's chance comes up: the percentage in its number."""
    return rand_number(g, 1, 100) <= t.narg


def _ready_and_chance(g: GameWorld) -> Callable[[trig_data], bool]:
    """The usual test: ready, then its chance comes up."""
    return lambda t: _ready(g, t) and _chance(g, t)


def _ready_only(g: GameWorld) -> Callable[[trig_data], bool]:
    return lambda t: _ready(g, t)


def _fire(
    g: GameWorld,
    owner: owner_ptr,
    types: int,
    test: Callable[[trig_data], bool],
    vars_: Callable[[trig_data], None],
    stop: Callable[[run_result], bool],
) -> run_result | None:
    """Fires owner's triggers of the types (bits of its family's word), in order: each that test(t) says fires (test
    is asked only of triggers of the types, and calls _ready() itself, so that what it checks comes in the order the
    dispatcher always had) gets its variables from vars_(t) and runs; stop(result) says whether to stop there. The
    last run's result, or None if none ran. (A trigger removed by an earlier one stays in the list until the pulse
    ends, and runs no more.)"""
    sc = owner.script
    if sc is None or not (sc.types & types):
        return None
    last: run_result | None = None
    t = sc.trig_list
    while t is not None:
        if (t.trigger_type & types) and test(t):
            vars_(t)
            last = script_driver(g, owner, t, TRIG_NEW)
            if stop(last):
                break
        t = t.next
    return last


def _has_type(owner: owner_ptr, types: int) -> bool:
    return owner.script is not None and bool(owner.script.types & types)


def add_char_uid_var(trig: trig_data, name: str, c: char_data, context: int) -> None:
    """(dg_variables.cpp) Sets trigger variable name to c's UID, so the script can use %name% to refer to it."""
    add_var(trig.var_list, name, str_format("{:c}{:d}", Char(UID_CHAR), c.id), context)


def add_obj_uid_var(trig: trig_data, name: str, o: obj_data, context: int) -> None:
    """(dg_variables.cpp) Sets trigger variable name to o's UID."""
    add_var(trig.var_list, name, str_format("{:c}{:d}", Char(UID_CHAR), o.id), context)


def valid_dg_target(g: GameWorld, ch: char_data, gods: dg_gods) -> bool:
    """(dg_misc.cpp) Whether a script may act on ch: anyone in a room but the gods it isn't to force, and those with
    nohassle on."""
    if ch.in_room is None:
        return False  # on the way out of the game, such as someone who has just quit
    if char_is_npc(ch):
        return True  # all npcs are allowed as targets
    if ch.admlevel < ADMLVL_IMMORT:
        return True  # as well as all mortals
    if gods == dg_gods.refuse and ch.admlevel >= 2 and not char_prf_flagged(g, ch, pref_flag.test):
        return False  # LVL_GOD has the advance command. Can't allow them to be forced.
    return not char_prf_flagged(g, ch, pref_flag.nohassle) or char_prf_flagged(g, ch, pref_flag.test)


def find_obj(g: GameWorld, n: int) -> obj_data | None:
    """(dg_lookup.cpp) The object of UID n."""
    if n < OBJ_ID_BASE or n > OBJ_ID_MAX:
        return None
    obj = obj_by_id(g, n)
    if obj is None:
        raise NotImplementedError("logging an object's id that isn't found (dg_context()): P4b")
    return obj


def _set_direction(t: trig_data, dir_: int, coming_from: bool) -> None:
    """Sets %direction%: dir's name, or the one it comes from, or "none"."""
    if 0 <= dir_ < NUM_OF_DIRS:
        add_var(t.var_list, "direction", dirs[rev_dir[dir_] if coming_from else dir_], 0)
    else:
        add_var(t.var_list, "direction", "none", 0)


def _set_spell(g: GameWorld, t: trig_data, spellnum: int) -> None:
    """Sets %spell% and %spellname%. (The spells' names come with the spells' table, P5.)"""
    add_var(t.var_list, "spell", str_format("{:d}", spellnum), 0)
    raise NotImplementedError("a spell's name for a cast trigger (the spells' table): P5")


def _has_text(g: GameWorld, t: trig_data, what: str) -> bool:
    """Whether t has the text it needs; if not, that's logged as a 'what' trigger with none."""
    if t.arglist:
        return True
    from dbat.consts import ADMLVL_BUILDER, LOG_NRM

    mudlog(
        g, LOG_NRM, ADMLVL_BUILDER, True, "SYSERR: {} Trigger #{:d} has no text argument!", what, trig_get_vnum(g, t)
    )
    return False


def _command_matches(t: trig_data, cmd: str) -> bool:
    """Whether a command trigger's text starts cmd, ignoring case, or is '*' for any command."""
    word = t.arglist
    return word[0] == "*" or (len(cmd) >= len(word) and str_eq_nocase(cmd[: len(word)], word))


def _set_command_vars(t: trig_data, actor: char_data, cmd: str, argument: str) -> None:
    """Sets a command trigger's %actor%, %arg% and %cmd%."""
    add_char_uid_var(t, "actor", actor, 0)
    add_var(t.var_list, "arg", skip_spaces(argument), 0)
    add_var(t.var_list, "cmd", skip_spaces(cmd), 0)


def find_nocase(text: str, sub: str) -> int:
    """Where sub is first found in text, ignoring case, or -1. quirk: after a partial match it carries on from where
    that failed, not from the next character, as str_str() always has, so "aaab" isn't found in "aaaab"."""
    if not sub:
        return -1
    at = 0
    while at < len(text):
        t = 0
        while at < len(text) and to_lower(text[at]) != to_lower(sub[t]):
            at += 1
        start = at
        while t < len(sub) and at < len(text) and to_lower(text[at]) == to_lower(sub[t]):
            t += 1
            at += 1
        if t == len(sub):
            return start
    return -1


def is_substring(sub: str, text: str) -> bool:
    """Whether sub is in text as a whole word or words, between spaces, punctuation or the ends (the first time
    only)."""
    s = find_nocase(text, sub)
    if s == -1:
        return False
    end = s + len(sub)

    def separates(c: str) -> bool:
        return is_space(c) or is_punct(c)

    return (s == 0 or separates(text[s - 1])) and (end == len(text) or separates(text[end]))


def _take_phrase(text: str) -> tuple[str, str]:
    """The next word of text, or "phrase" in double quotes, and the rest; "" when there is none."""
    from dbat.dg.expr import matching_quote

    text = skip_spaces(text)
    if not text:
        return "", text
    if text[0] == '"':
        close = matching_quote(text, 0)  # quirk: with no closing quote, the last character is left off
        phrase = text[1:close] if close else ""
        return phrase, text[close + 1 :]
    end = 0
    while end < len(text) and not is_space(text[end]) and text[end] != '"':
        end += 1
    return text[:end], text[end:]


def word_check(text: str, wordlist: str) -> bool:
    """Whether text has one of the words or "phrases" in wordlist, or wordlist is "*"."""
    if wordlist.startswith("*"):
        return True
    # quirk: an empty "" ends the list
    phrase, wordlist = _take_phrase(wordlist)
    while phrase:
        if is_substring(phrase, text):
            return True
        phrase, wordlist = _take_phrase(wordlist)
    return False


def _speech_matches(t: trig_data, said: str) -> bool:
    """Whether a speech or act trigger's text is in what was said: any of its words if its number is set, else all
    of it."""
    return word_check(said, t.arglist) if t.narg else is_substring(t.arglist, said)


def _inattentive(g: GameWorld, ch: char_data, actor: char_data) -> bool:
    """A mob too charmed, asleep or busy to notice actor, or actor itself."""
    return (
        not char_is_awake(ch)
        or char_get_fighting(g, ch) is not None
        or ch is actor
        or char_aff_flagged(ch, aff_flag.charm)
    )


def _each(g: GameWorld, room: room_data | None) -> list[int]:
    return room.people.ids() if room is not None else []


def _person(g: GameWorld, id_: int) -> char_data | None:
    return char_by_id(g, id_)


def _memory_of(ch: char_data) -> script_memory | None:
    """ch's memory as it is now (a script run in the loop can change it)."""
    return ch.memory


def _command_interpreter(g: GameWorld, ch: char_data, line: str) -> None:
    from dbat.commands.command_interpreter import command_interpreter

    command_interpreter(g, ch, line)


# ---- mob triggers ----------------------------------------------------------------------------------------------


def random_mtrigger(g: GameWorld, ch: char_data) -> None:
    """Called only while someone without nohassle is in the zone."""
    if char_aff_flagged(ch, aff_flag.charm):
        return
    _fire(g, ch, _bits(mob_trig.random), _ready_and_chance(g), _no_vars, _stop_at_first)


def bribe_mtrigger(g: GameWorld, ch: char_data, actor: char_data, amount: int) -> None:
    if char_aff_flagged(ch, aff_flag.charm):
        return

    def vars_(t: trig_data) -> None:
        add_var(t.var_list, "amount", str_format("{:d}", amount), 0)
        add_char_uid_var(t, "actor", actor, 0)

    _fire(g, ch, _bits(mob_trig.bribe), lambda t: _ready(g, t) and amount >= t.narg, vars_, _stop_at_first)


def greet_memory_mtrigger(g: GameWorld, actor: char_data) -> None:
    if not valid_dg_target(g, actor, dg_gods.allow):
        return
    for id_ in _each(g, room_of(g, actor.in_room)):
        ch = _person(g, id_)
        if ch is None or ch.memory is None or _inattentive(g, ch, actor):
            continue
        # find memory line with command only
        mem = ch.memory
        while mem is not None and mem.id != actor.id:
            mem = mem.next
        if mem is None:
            continue
        mid = mem.id
        if mem.cmd:
            _command_interpreter(g, ch, mem.cmd)  # a copy: the command can forget the memory; no script
        else:  # if a command was not performed execute the memory script
            mob = ch
            _fire(
                g,
                ch,
                _bits(mob_trig.memory),
                lambda t, mob=mob: char_can_see(g, mob, actor) and _ready(g, t) and _chance(g, t),
                lambda t: add_char_uid_var(t, "actor", actor, 0),
                _stop_at_first,
            )
        # delete the memory, if what just ran didn't: it can use mforget
        prev = None
        link = ch.memory
        while link is not None and link.id != mid:
            prev = link
            link = link.next
        if link is not None:
            if prev is None:
                ch.memory = link.next
            else:
                prev.next = link.next


def greet_mtrigger(g: GameWorld, actor: char_data, dir_: int) -> bool:
    final = True
    if not valid_dg_target(g, actor, dg_gods.allow):
        return True
    greet, greet_all = _bits(mob_trig.greet), _bits(mob_trig.greet_all)
    for id_ in _each(g, room_of(g, actor.in_room)):
        ch = _person(g, id_)
        if ch is None or not _has_type(ch, greet | greet_all) or _inattentive(g, ch, actor):
            continue
        if not _has_type(ch, greet_all) and char_is_npc(actor):
            continue

        def test(t: trig_data, ch: char_data = ch) -> bool:
            return (
                (((t.trigger_type & greet) and char_can_see(g, ch, actor)) or bool(t.trigger_type & greet_all))
                and _ready(g, t)
                and _chance(g, t)
            )

        def vars_(t: trig_data) -> None:
            _set_direction(t, dir_, True)
            add_char_uid_var(t, "actor", actor, 0)

        def after(r: run_result) -> bool:
            nonlocal final
            if not r.value:
                final = False
            return False

        # every greeting runs, and any one of them can stop the actor
        _fire(g, ch, greet | greet_all, test, vars_, after)
    return final


def entry_memory_mtrigger(g: GameWorld, ch: char_data) -> None:
    if ch.memory is None or char_aff_flagged(ch, aff_flag.charm):
        return
    for id_ in _each(g, room_of(g, ch.in_room)):
        actor = _person(g, id_)
        if actor is None:
            continue
        if _memory_of(ch) is None:
            break
        if actor is ch:
            continue
        mem = ch.memory
        while mem is not None:
            next_mem = mem.next
            if actor.id != mem.id:
                mem = next_mem
                continue
            # unlink it first: the command or trigger below may change ch->memory (mforget) or purge ch
            if ch.memory is mem:
                ch.memory = mem.next
            else:
                p = ch.memory
                while p is not None and p.next is not mem:
                    p = p.next
                assert p is not None
                p.next = mem.next
            if mem.cmd:
                _command_interpreter(g, ch, mem.cmd)
            else:
                who = actor
                _fire(
                    g,
                    ch,
                    _bits(mob_trig.memory),
                    _ready_and_chance(g),
                    lambda t, who=who: add_char_uid_var(t, "actor", who, 0),
                    _stop_at_first,
                )
            if ch.memory is None:
                return
            # carry on only if the next memory survived
            q = ch.memory
            while q is not None and q is not next_mem:
                q = q.next
            mem = q


def entry_mtrigger(g: GameWorld, ch: char_data) -> bool:
    if char_aff_flagged(ch, aff_flag.charm):
        return True
    r = _fire(g, ch, _bits(mob_trig.entry), _ready_and_chance(g), _no_vars, _stop_at_first)
    return r is None or r.value != 0


def command_mtrigger(g: GameWorld, actor: char_data, cmd: str, argument: str) -> bool:
    # prevent people we like from becoming trapped :P
    if not valid_dg_target(g, actor, dg_gods.refuse):
        return False
    for id_ in _each(g, room_of(g, actor.in_room)):
        ch = _person(g, id_)
        if ch is None or char_aff_flagged(ch, aff_flag.charm) or actor is ch:
            continue
        # each that matches runs, until one takes the command
        r = _fire(
            g,
            ch,
            _bits(mob_trig.command),
            lambda t: _ready(g, t) and _has_text(g, t, "Command") and _command_matches(t, cmd),
            lambda t: _set_command_vars(t, actor, cmd, argument),
            lambda ran: bool(ran.value),
        )
        if r is not None and r.value:
            return True
    return False


def speech_mtrigger(g: GameWorld, actor: char_data, str_: str) -> None:
    for id_ in _each(g, room_of(g, actor.in_room)):
        ch = _person(g, id_)
        if ch is None or not char_is_awake(ch) or char_aff_flagged(ch, aff_flag.charm) or actor is ch:
            continue

        def vars_(t: trig_data) -> None:
            add_char_uid_var(t, "actor", actor, 0)
            add_var(t.var_list, "speech", str_, 0)

        _fire(
            g,
            ch,
            _bits(mob_trig.speech),
            lambda t: _ready(g, t) and _has_text(g, t, "Speech") and _speech_matches(t, str_),
            vars_,
            _stop_at_first,
        )


def act_mtrigger(
    g: GameWorld,
    ch: char_data,
    str_: str,
    actor: char_data | None,
    victim: char_data | None,
    object_: obj_data | None,
    target: obj_data | None,
    arg: str = "",
) -> None:
    """str_ is what ch saw, ending in "\\r\\n"; arg is unused."""
    if char_aff_flagged(ch, aff_flag.charm) or actor is ch:
        return

    def vars_(t: trig_data) -> None:
        if actor is not None:
            add_char_uid_var(t, "actor", actor, 0)
        if victim is not None:
            add_char_uid_var(t, "victim", victim, 0)
        if object_ is not None:
            add_obj_uid_var(t, "object", object_, 0)
        if target is not None:
            add_obj_uid_var(t, "target", target, 0)
        # %arg% is the line without its leading spaces, up to the "\r\n"
        cut = str_.find("\r")
        a = skip_spaces(str_)
        start = len(str_) - len(a)
        if cut != -1 and cut >= start:  # quirk: a line starting "\r\n" keeps all the rest
            a = a[: cut - start]
        add_var(t.var_list, "arg", a, 0)

    _fire(
        g,
        ch,
        _bits(mob_trig.act),
        lambda t: _ready(g, t) and _has_text(g, t, "Act") and _speech_matches(t, str_),
        vars_,
        _stop_at_first,
    )


def fight_mtrigger(g: GameWorld, ch: char_data) -> None:
    if char_get_fighting(g, ch) is None or char_aff_flagged(ch, aff_flag.charm):
        return

    def vars_(t: trig_data) -> None:
        actor = char_get_fighting(g, ch)
        if actor is not None:
            add_char_uid_var(t, "actor", actor, 0)
        else:
            add_var(t.var_list, "actor", "nobody", 0)

    _fire(g, ch, _bits(mob_trig.fight), _ready_and_chance(g), vars_, _stop_at_first)


def hitprcnt_mtrigger(g: GameWorld, ch: char_data) -> None:
    """Fires when the mob's health is down to the percentage in the trigger's number."""
    if char_get_fighting(g, ch) is None or char_aff_flagged(ch, aff_flag.charm):
        return

    def test(t: trig_data) -> bool:
        return _ready(g, t) and getEffMaxPL(g, ch) != 0 and getCurPL(g, ch) <= cdiv(getEffMaxPL(g, ch), 100) * t.narg

    def vars_(t: trig_data) -> None:
        fighting = char_get_fighting(g, ch)
        assert fighting is not None
        add_char_uid_var(t, "actor", fighting, 0)

    _fire(g, ch, _bits(mob_trig.hitprcnt), test, vars_, _stop_at_first)


def receive_mtrigger(g: GameWorld, ch: char_data, actor: char_data, obj: obj_data) -> bool:
    id_ = obj.id
    if char_aff_flagged(ch, aff_flag.charm):
        return True

    def vars_(t: trig_data) -> None:
        add_char_uid_var(t, "actor", actor, 0)
        add_obj_uid_var(t, "object", obj, 0)

    r = _fire(g, ch, _bits(mob_trig.receive), _ready_and_chance(g), vars_, _stop_at_first)
    if r is None:
        return True
    # by id, because plenty of scripts purge what they're given
    if char_is_dead(actor) or char_is_dead(ch):
        return False
    found = find_obj(g, id_)
    if found is None or found.carried_by is not actor:
        return False
    return r.value != 0


def death_mtrigger(g: GameWorld, ch: char_data, actor: char_data | None) -> bool:
    if char_aff_flagged(ch, aff_flag.charm):
        return True

    def vars_(t: trig_data) -> None:
        if actor is not None:
            add_char_uid_var(t, "actor", actor, 0)

    r = _fire(g, ch, _bits(mob_trig.death), _ready_and_chance(g), vars_, _stop_at_first)
    return r is None or r.value != 0


def load_mtrigger(g: GameWorld, ch: char_data) -> None:
    r = _fire(g, ch, _bits(mob_trig.load), _ready_and_chance(g), _no_vars, _stop_at_first)
    # recursed beyond reasonable depth: make sure this mob is the last one in the load chain
    if r is not None and r.value == SCRIPT_ERROR_CODE and ch.nr is not None:
        proto = g.mob_proto.find(ch.nr)
        assert proto is not None
        proto.proto_script.clear()


def cast_mtrigger(g: GameWorld, actor: char_data, ch: char_data | None, spellnum: int) -> bool:
    if ch is None or char_aff_flagged(ch, aff_flag.charm):
        return True

    def vars_(t: trig_data) -> None:
        add_char_uid_var(t, "actor", actor, 0)
        _set_spell(g, t, spellnum)

    r = _fire(g, ch, _bits(mob_trig.cast), _ready_and_chance(g), vars_, _stop_at_first)
    return r is None or r.value != 0


def leave_mtrigger(g: GameWorld, actor: char_data, dir_: int) -> bool:
    if not valid_dg_target(g, actor, dg_gods.allow):
        return True
    for id_ in _each(g, room_of(g, actor.in_room)):
        ch = _person(g, id_)
        if ch is None or _inattentive(g, ch, actor):
            continue

        def vars_(t: trig_data) -> None:
            _set_direction(t, dir_, False)
            add_char_uid_var(t, "actor", actor, 0)

        r = _fire(g, ch, _bits(mob_trig.leave), _ready_and_chance(g), vars_, _stop_at_first)
        if r is not None:
            return r.value != 0
    return True


def door_mtrigger(g: GameWorld, actor: char_data, subcmd: int, dir_: int) -> bool:
    for id_ in _each(g, room_of(g, actor.in_room)):
        ch = _person(g, id_)
        if ch is None or _inattentive(g, ch, actor):
            continue

        def vars_(t: trig_data) -> None:
            add_var(t.var_list, "cmd", cmd_door[subcmd], 0)
            _set_direction(t, dir_, False)
            add_char_uid_var(t, "actor", actor, 0)

        mob = ch
        r = _fire(
            g,
            ch,
            _bits(mob_trig.door),
            lambda t, mob=mob: char_can_see(g, mob, actor) and _ready(g, t) and _chance(g, t),
            vars_,
            _stop_at_first,
        )
        if r is not None:
            return r.value != 0
    return True


def _at_its_hour(g: GameWorld) -> Callable[[trig_data], bool]:
    """A time trigger fires when the hour is the one in its number, and gets %time%."""
    return lambda t: _ready(g, t) and g.time_info.hours == t.narg


def _set_time(g: GameWorld) -> Callable[[trig_data], None]:
    return lambda t: add_var(t.var_list, "time", str_format("{:d}", g.time_info.hours), 0)


def time_mtrigger(g: GameWorld, ch: char_data) -> None:
    if char_aff_flagged(ch, aff_flag.charm):
        return
    _fire(g, ch, _bits(mob_trig.time), _at_its_hour(g), _set_time(g), _stop_at_first)


# ---- object triggers -------------------------------------------------------------------------------------------


def random_otrigger(g: GameWorld, obj: obj_data) -> None:
    _fire(g, obj, _bits(obj_trig.random), _ready_and_chance(g), _no_vars, _stop_at_first)


def timer_otrigger(g: GameWorld, obj: obj_data) -> None:
    """Every timer trigger runs."""
    _fire(g, obj, _bits(obj_trig.timer), _ready_only(g), _no_vars, _go_on)


def get_otrigger(g: GameWorld, obj: obj_data, actor: char_data) -> bool:
    r = _fire(
        g,
        obj,
        _bits(obj_trig.get),
        _ready_and_chance(g),
        lambda t: add_char_uid_var(t, "actor", actor, 0),
        _stop_at_first,
    )
    if r is None:
        return True
    # no get if the actor was killed (the mud would choke on obj_to_char) or the object purged
    if char_is_dead(actor) or r.owner_gone:
        return False
    return r.value != 0


def _narg_hears(narg: int, where: ocmd_where) -> bool:
    return bool((narg & 0xFFFFFFFF) & flag_set(ocmd_where, [where]).word(0))


def _cmd_otrig(
    g: GameWorld, obj: obj_data | None, actor: char_data, cmd: str, argument: str, type_: ocmd_where
) -> bool:
    """Runs obj's command triggers for where the actor has it (type_), until one takes the command or purges obj."""
    if obj is None:
        return False
    r = _fire(
        g,
        obj,
        _bits(obj_trig.command),
        lambda t: (
            _ready(g, t) and _narg_hears(t.narg, type_) and _has_text(g, t, "O-Command") and _command_matches(t, cmd)
        ),
        lambda t: _set_command_vars(t, actor, cmd, argument),
        lambda ran: bool(ran.value) or ran.owner_gone,
    )
    return r is not None and (bool(r.value) or r.owner_gone)


def _cmd_otrig_list(g: GameWorld, list_: id_list, actor: char_data, cmd: str, argument: str, type_: ocmd_where) -> bool:
    """Runs the command triggers on a list of objects, returning True if one of them took the command. (A script can
    purge any object at all: the loop passes over whatever goes.)"""
    for id_ in list_.ids():
        o = obj_by_id(g, id_)
        if o is None:
            continue
        forged = o.extra_flags.test(extra_flag.forged)
        if _cmd_otrig(g, o, actor, cmd, argument, type_) and not forged:
            return True
        if char_is_dead(actor):
            return True
    return False


def command_otrigger(g: GameWorld, actor: char_data, cmd: str, argument: str) -> bool:
    # prevent people we like from becoming trapped :P
    if not valid_dg_target(g, actor, dg_gods.refuse):
        return False
    for i in range(NUM_WEARS):
        obj = actor.equipment[i]
        if obj is not None:
            forged = obj.extra_flags.test(extra_flag.forged)
            if (_cmd_otrig(g, obj, actor, cmd, argument, ocmd_where.equip) and not forged) or char_is_dead(actor):
                return True
    if _cmd_otrig_list(g, actor.carrying, actor, cmd, argument, ocmd_where.inven):
        return True
    room = room_of(g, actor.in_room)
    return room is not None and _cmd_otrig_list(g, room.contents, actor, cmd, argument, ocmd_where.room)


def _run_unless_purged(r: run_result | None) -> bool:
    """Whether the first trigger, of wear, remove or consume, that runs lets the action go on (its script's return
    value not 0); no if it purged the object."""
    if r is None:
        return True
    return not r.owner_gone and r.value != 0


def wear_otrigger(g: GameWorld, obj: obj_data, actor: char_data, where: int) -> bool:
    return _run_unless_purged(
        _fire(
            g,
            obj,
            _bits(obj_trig.wear),
            _ready_only(g),
            lambda t: add_char_uid_var(t, "actor", actor, 0),
            _stop_at_first,
        )
    )


def remove_otrigger(g: GameWorld, obj: obj_data, actor: char_data) -> bool:
    if not valid_dg_target(g, actor, dg_gods.refuse):
        return True
    return _run_unless_purged(
        _fire(
            g,
            obj,
            _bits(obj_trig.remove),
            _ready_only(g),
            lambda t: add_char_uid_var(t, "actor", actor, 0),
            _stop_at_first,
        )
    )


def drop_otrigger(g: GameWorld, obj: obj_data, actor: char_data) -> bool:
    """A purged object leaves nothing to drop."""
    return _run_unless_purged(
        _fire(
            g,
            obj,
            _bits(obj_trig.drop),
            _ready_and_chance(g),
            lambda t: add_char_uid_var(t, "actor", actor, 0),
            _stop_at_first,
        )
    )


def give_otrigger(g: GameWorld, obj: obj_data, actor: char_data, victim: char_data) -> bool:
    def vars_(t: trig_data) -> None:
        add_char_uid_var(t, "actor", actor, 0)
        add_char_uid_var(t, "victim", victim, 0)

    r = _fire(g, obj, _bits(obj_trig.give), _ready_and_chance(g), vars_, _stop_at_first)
    if r is None:
        return True
    # no give if the object was purged, or the giver no longer has it
    if r.owner_gone or obj.carried_by is not actor:
        return False
    return r.value != 0


def load_otrigger(g: GameWorld, obj: obj_data) -> bool:
    """False if a load trigger purged obj."""
    r = _fire(g, obj, _bits(obj_trig.load), _ready_and_chance(g), _no_vars, _stop_at_first)
    if r is None:
        return True
    if r.owner_gone:
        return False
    # recursed beyond reasonable depth: make sure this object is the last one in the load chain
    if r.value == SCRIPT_ERROR_CODE and obj.item_number is not None:
        proto = g.obj_proto.find(obj.item_number)
        assert proto is not None
        proto.proto_script.clear()
    return True


def cast_otrigger(g: GameWorld, actor: char_data, obj: obj_data | None, spellnum: int) -> bool:
    if obj is None:
        return True

    def vars_(t: trig_data) -> None:
        add_char_uid_var(t, "actor", actor, 0)
        _set_spell(g, t, spellnum)

    r = _fire(g, obj, _bits(obj_trig.cast), _ready_and_chance(g), vars_, _stop_at_first)
    if r is None:
        return True
    # the spell has nothing left to work on, or nobody left to cast it
    if r.owner_gone or char_is_dead(actor):
        return False
    return r.value != 0


def leave_otrigger(g: GameWorld, room: room_data | None, actor: char_data, dir_: int) -> bool:
    """Every leave trigger on every object in the room runs, and any one of them can stop the actor."""
    final = True
    if not valid_dg_target(g, actor, dg_gods.allow):
        return True
    if room is None:
        return True

    def vars_(t: trig_data) -> None:
        _set_direction(t, dir_, False)
        add_char_uid_var(t, "actor", actor, 0)

    def after(r: run_result) -> bool:
        nonlocal final
        if r.value == 0:
            final = False
        return False

    for id_ in room.contents.ids():
        obj = obj_by_id(g, id_)
        if obj is not None:
            _fire(g, obj, _bits(obj_trig.leave), _ready_and_chance(g), vars_, after)
    return final


def consume_otrigger(g: GameWorld, obj: obj_data, actor: char_data, cmd: consume_cmd) -> bool:
    def vars_(t: trig_data) -> None:
        add_char_uid_var(t, "actor", actor, 0)
        add_var(
            t.var_list,
            "command",
            {consume_cmd.eat: "eat", consume_cmd.drink: "drink", consume_cmd.quaff: "quaff"}[cmd],
            0,
        )

    return _run_unless_purged(_fire(g, obj, _bits(obj_trig.consume), _ready_only(g), vars_, _stop_at_first))


def time_otrigger(g: GameWorld, obj: obj_data) -> None:
    _fire(g, obj, _bits(obj_trig.time), _at_its_hour(g), _set_time(g), _stop_at_first)


# ---- world triggers --------------------------------------------------------------------------------------------


def reset_wtrigger(g: GameWorld, room: room_data) -> None:
    _fire(g, room, _bits(wld_trig.reset), _ready_and_chance(g), _no_vars, _stop_at_first)


def random_wtrigger(g: GameWorld, room: room_data) -> None:
    _fire(g, room, _bits(wld_trig.random), _ready_and_chance(g), _no_vars, _stop_at_first)


def enter_wtrigger(g: GameWorld, room: room_data, actor: char_data, dir_: int) -> bool:
    def vars_(t: trig_data) -> None:
        _set_direction(t, dir_, True)
        add_char_uid_var(t, "actor", actor, 0)

    r = _fire(g, room, _bits(wld_trig.enter), _ready_and_chance(g), vars_, _stop_at_first)
    return r is None or r.value != 0


def _actor_room_with(g: GameWorld, actor: char_data | None, type_: wld_trig) -> room_data | None:
    """The room the actor is in, if it has triggers of type and there is an actor."""
    if actor is None:
        return None
    room = room_of(g, actor.in_room)
    if room is None or not _has_type(room, _bits(type_)):
        return None
    return room


def command_wtrigger(g: GameWorld, actor: char_data, cmd: str, argument: str) -> bool:
    room = _actor_room_with(g, actor, wld_trig.command)
    # prevent people we like from becoming trapped :P
    if room is None or not valid_dg_target(g, actor, dg_gods.refuse):
        return False
    r = _fire(
        g,
        room,
        _bits(wld_trig.command),
        lambda t: _ready(g, t) and _has_text(g, t, "W-Command") and _command_matches(t, cmd),
        lambda t: _set_command_vars(t, actor, cmd, argument),
        _stop_at_first,
    )
    return r is not None and r.value != 0


def speech_wtrigger(g: GameWorld, actor: char_data, str_: str) -> None:
    room = _actor_room_with(g, actor, wld_trig.speech)
    if room is None:
        return

    def vars_(t: trig_data) -> None:
        add_char_uid_var(t, "actor", actor, 0)
        add_var(t.var_list, "speech", str_, 0)

    _fire(
        g,
        room,
        _bits(wld_trig.speech),
        lambda t: _ready(g, t) and _has_text(g, t, "W-Speech") and (t.arglist[0] == "*" or _speech_matches(t, str_)),
        vars_,
        _stop_at_first,
    )


def drop_wtrigger(g: GameWorld, obj: obj_data, actor: char_data) -> bool:
    room = _actor_room_with(g, actor, wld_trig.drop)
    if room is None:
        return True

    def vars_(t: trig_data) -> None:
        add_char_uid_var(t, "actor", actor, 0)
        add_obj_uid_var(t, "object", obj, 0)

    r = _fire(g, room, _bits(wld_trig.drop), _ready_and_chance(g), vars_, _stop_at_first)
    if r is None:
        return True
    return obj.carried_by is actor and r.value != 0


def cast_wtrigger(g: GameWorld, actor: char_data, vict: char_data | None, obj: obj_data | None, spellnum: int) -> bool:
    room = _actor_room_with(g, actor, wld_trig.cast)
    if room is None:
        return True

    def vars_(t: trig_data) -> None:
        add_char_uid_var(t, "actor", actor, 0)
        if vict is not None:
            add_char_uid_var(t, "victim", vict, 0)
        if obj is not None:
            add_obj_uid_var(t, "object", obj, 0)
        _set_spell(g, t, spellnum)

    r = _fire(g, room, _bits(wld_trig.cast), _ready_and_chance(g), vars_, _stop_at_first)
    return r is None or r.value != 0


def leave_wtrigger(g: GameWorld, room: room_data, actor: char_data, dir_: int) -> bool:
    if not valid_dg_target(g, actor, dg_gods.allow):
        return True

    def vars_(t: trig_data) -> None:
        _set_direction(t, dir_, False)
        add_char_uid_var(t, "actor", actor, 0)

    r = _fire(g, room, _bits(wld_trig.leave), _ready_and_chance(g), vars_, _stop_at_first)
    return r is None or r.value != 0


def door_wtrigger(g: GameWorld, actor: char_data, subcmd: int, dir_: int) -> bool:
    room = _actor_room_with(g, actor, wld_trig.door)
    if room is None:
        return True

    def vars_(t: trig_data) -> None:
        add_var(t.var_list, "cmd", cmd_door[subcmd], 0)
        _set_direction(t, dir_, False)
        add_char_uid_var(t, "actor", actor, 0)

    r = _fire(g, room, _bits(wld_trig.door), _ready_and_chance(g), vars_, _stop_at_first)
    return r is None or r.value != 0


def time_wtrigger(g: GameWorld, room: room_data) -> None:
    _fire(g, room, _bits(wld_trig.time), _at_its_hour(g), _set_time(g), _stop_at_first)
