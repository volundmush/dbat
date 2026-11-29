"""Messages to players, as libs/dbat/src/net/messages.cpp: send_to_room(), send_to_range() and act(). They write to
descriptors' output buffers (sending them is networking, P6). What needs the game's rules raises until P5: an act()
resisted by spotting (roll_skill()) and send_to_room()'s arena watchers."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import (
    CON_PLAYING,
    MAX_STRING_LENGTH,
    POS_SLEEPING,
    SKILL_BALANCE,
    SKILL_EAVESDROP,
    SKILL_HIDE,
    SKILL_MOVE_SILENTLY,
    SKILL_SPOT,
    act_to,
    aff_flag,
    mob_trig,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.entities.accessors import char_by_id
from dbat.entities.character_utils import char_get_skill
from dbat.entities.iterate import each_desc
from dbat.entities.room_utils import room_of
from dbat.flag_set import flag_set
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, char_data, descriptor_data, obj_data
from dbat.util.cint import cdiv
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import compare_nocase_n
from dbat.vnum import room_vnum

__all__ = [
    "act",
    "act_msgs",
    "act_target",
    "act_triple",
    "act_triple_vict_last",
    "arena_watch",
    "send_to_all",
    "send_to_planet",
    "send_to_range",
    "send_to_room",
    "sendok",
]


def send_to_room(g: GameWorld, room: room_vnum | None, text: str) -> None:
    """text to everyone in room with a descriptor, and to the players watching it (the arena) or listening in."""
    if room is None:
        return
    r = room_of(g, room)
    if r is not None:
        for id_ in r.people.ids():
            i = char_by_id(g, id_)
            if i is not None and i.desc is not None:
                write_to_output(g, i.desc, text)
    for _, d in g.descriptors.visit():
        if d.connected != CON_PLAYING or d.character is None:
            continue
        ch = d.character
        if (
            ch.player_specials is not None
            and ch.player_specials.pref.test(pref_flag.arenawatch)
            and arena_watch(g, ch) == room
        ):
            write_to_output(g, d, str_format("@c-----@CArena@c-----@n\r\n{}\r\n@c-----@CArena@c-----@n\r\n", text))
        if ch.listenroom is not None and ch.listenroom.value > 0:
            roll = rand_number(g, 1, 101)
            if ch.listenroom == room and char_get_skill(ch, SKILL_EAVESDROP) > roll:
                write_to_output(g, d, str_format("-----Eavesdrop-----\r\n{}\r\n-----Eavesdrop-----\r\n", text))


def arena_watch(g: GameWorld, ch: char_data) -> room_vnum | None:
    """The room of the arena fighter ch watches, or None (and ch stops watching) if there is none."""
    from dbat.entities.character_utils import char_in_arena, char_prf_set
    from dbat.entities.iterate import each_desc

    found = False
    room: room_vnum | None = None
    for d in each_desc(g):
        if d.connected != CON_PLAYING:
            continue
        assert d.character is not None
        if char_in_arena(g, d.character) and ch.arenawatch == d.character.idnum:
            found = True
            room = d.character.in_room
    if not found:
        char_prf_set(g, ch, pref_flag.arenawatch, False)
        ch.arenawatch = -1
        return None
    return room


def send_to_range(g: GameWorld, start: room_vnum, finish: room_vnum, text: str) -> None:
    """text to everyone with a descriptor in the rooms from start to finish (Thx to Jamie Nelson of 4D)."""
    from dbat.entities.iterate import room_people
    from dbat.util.log import mud_log

    if start > finish:
        mud_log("send_to_range passed start room value greater then finish.")
        return
    for j in g.rooms.vnums():
        if start <= j <= finish:
            for i in room_people(g, j):
                if i.desc is not None:
                    write_to_output(g, i.desc, text)


@dataclass(frozen=True, slots=True)
class act_target:
    """Whom act() tells, and how (comm.hpp): act_target(act_to.room, even_asleep=True)."""

    to: act_to
    even_asleep: bool = False  # even if they sleep
    no_trig: bool = False  # don't check act triggers
    sneak_resist: bool = False  # each roll their spot against the actor's move silently, if it sneaks
    hide_resist: bool = False  # ... or against its hide, if it hides


_ACT_BIT = flag_set(mob_trig, [mob_trig.act]).word(0)
ACTNULL = "<NULL>"


def sendok(ch: char_data, to_sleeping: bool) -> bool:
    """act()/sub_write(): should ch receive this message? (to_sleeping: deliver even to sleeping characters)"""
    listens = ch.desc is not None or (ch.script is not None and bool(ch.script.types & _ACT_BIT))
    writing = ch.player_specials is not None and ch.player_specials.player_flags.test(player_flag.writing)
    return listens and (to_sleeping or ch.position > POS_SLEEPING) and not writing


def _text_in(slot: object | None) -> str:
    """What $T, $t and $F give: text act() was handed in its object or victim slot; "<NULL>" for nothing."""
    if slot is None:
        return ACTNULL
    assert isinstance(slot, str), "act() was handed a character or object where it reads text"
    return slot.split("\0", 1)[0]


def _perform_act(g: GameWorld, orig: str, ch: char_data | None, obj: obj_data | None, vict_obj: object | None,
                 to: char_data) -> None:  # fmt: skip
    """The message as to sees it, with its $ codes worked out, sent to to's connection and to its act triggers."""
    from dbat.dg.dg_triggers import act_mtrigger
    from dbat.entities import character_utils as cu
    from dbat.entities.object_utils import obj_sana
    from dbat.util.stringutils import CAP, fname

    room = MAX_STRING_LENGTH - 3  # the most of the message kept, before its "\r\n"
    text: list[str] = []
    uppercasenext = False
    dg_victim: char_data | None = None
    dg_target: obj_data | None = None

    def add(c: str) -> None:
        """Adds c, if there's room (what doesn't fit is left off), capitalised if it's the first that isn't a space
        since a $U."""
        nonlocal uppercasenext
        if len(text) >= room:
            return
        if uppercasenext and not c.isspace():
            c = c.upper()
            uppercasenext = False
        text.append(c)

    def vict_char() -> char_data:
        assert isinstance(vict_obj, char_data)
        return vict_obj

    def vict_object() -> obj_data:
        assert isinstance(vict_obj, obj_data)
        return vict_obj

    at = 0
    while at < len(orig):
        if orig[at] != "$":
            add(orig[at])
            at += 1
            continue
        at += 1
        code = orig[at] if at < len(orig) else "\0"  # a '$' at the end is an unknown code, as its '\0' was
        at += 1
        if code == "n":
            assert ch is not None
            i = cu.char_pers(g, ch, to)
        elif code == "N":
            i = cu.char_pers(g, vict_char(), to) if vict_obj is not None else ACTNULL
            dg_victim = vict_char() if vict_obj is not None else None
        elif code == "m":
            assert ch is not None
            i = cu.char_hmhr(ch)
        elif code == "M":
            i = cu.char_hmhr(vict_char()) if vict_obj is not None else ACTNULL
            dg_victim = vict_char() if vict_obj is not None else None
        elif code == "s":
            assert ch is not None
            i = cu.char_hshr(ch)
        elif code == "S":
            i = cu.char_hshr(vict_char()) if vict_obj is not None else ACTNULL
            dg_victim = vict_char() if vict_obj is not None else None
        elif code == "e":
            assert ch is not None
            i = cu.char_hssh(ch)
        elif code == "E":
            i = cu.char_hssh(vict_char()) if vict_obj is not None else ACTNULL
            dg_victim = vict_char() if vict_obj is not None else None
        elif code == "o":
            i = cu.obj_fname_for(g, obj, to) if obj is not None else ACTNULL
        elif code == "O":
            i = cu.obj_fname_for(g, vict_object(), to) if vict_obj is not None else ACTNULL
            dg_target = vict_object() if vict_obj is not None else None
        elif code == "p":
            i = cu.obj_shortdesc_for(g, obj, to) if obj is not None else ACTNULL
        elif code == "P":
            i = cu.obj_shortdesc_for(g, vict_object(), to) if vict_obj is not None else ACTNULL
            dg_target = vict_object() if vict_obj is not None else None
        elif code == "a":
            i = obj_sana(obj) if obj is not None else ACTNULL
        elif code == "A":
            i = obj_sana(vict_object()) if vict_obj is not None else ACTNULL
            dg_target = vict_object() if vict_obj is not None else None
        elif code == "T":
            i = _text_in(vict_obj)
        elif code == "t":
            i = _text_in(obj)
        elif code == "F":
            i = fname(_text_in(vict_obj)) if vict_obj is not None else ACTNULL
        elif code == "u":  # uppercase previous word
            word = max((k for k, c in enumerate(text) if c in " \t\n\v\f\r"), default=-1) + 1  # isspace()'s
            if word != len(text):
                text[word] = text[word].upper()
            i = ""
        elif code == "U":  # uppercase next word
            uppercasenext = True
            i = ""
        elif code == "$":
            i = "$"
        else:
            return
        for c in i:
            add(c)
    message = "".join(text) + "\r\n"

    # capitalised only if it goes to a connection, though the trigger and last_act_message see it too (quirk)
    if to.desc is not None:
        write_to_output(g, to.desc, CAP(message))

    if cu.char_is_npc(to) and g.dg_act_check and to is not ch:
        act_mtrigger(g, to, message, ch, dg_victim, obj, dg_target)

    g.last_act_message = message


def _roll_skill(g: GameWorld, ch: char_data, snum: int) -> int:
    from dbat.systems.spells import roll_skill

    return roll_skill(g, ch, snum)


def _last_act_message(g: GameWorld) -> str | None:
    """The message the last act() made, which act() returns even when it sent nothing this time (quirk), or None if
    there has been none."""
    return g.last_act_message or None


def act(
    g: GameWorld,
    str_: str,
    hide_invisible: bool,
    ch: char_data | None,
    obj: obj_data | None,
    vict_obj: object | None,
    target: act_target,
) -> str | None:
    """Tells whom target says about something ch did, with obj and vict_obj (a character, an object or text); the
    message the last act() made (quirk: even when it sent nothing this time), or None if there has been none."""
    from dbat.entities.character_utils import (
        char_aff_flagged,
        char_can_see,
        char_get_skill,
        char_in_arena,
        char_is_mutant,
        char_is_npc,
        char_prf_flagged,
    )
    from dbat.entities.iterate import each_desc, room_people
    from dbat.entities.room_utils import room_flagged

    dcval = resskill = 0
    to_sleeping = target.even_asleep
    type_ = target.to

    str_ = str_.split("\0", 1)[0]  # the message ends at a '\0', as a C string did
    if not str_:
        return None

    if target.sneak_resist and ch is not None and char_aff_flagged(ch, aff_flag.sneak):
        dcval = _roll_skill(g, ch, SKILL_MOVE_SILENTLY)  # How difficult to counter?
        if char_get_skill(ch, SKILL_BALANCE):
            dcval += cdiv(char_get_skill(ch, SKILL_BALANCE), 10)
        if char_is_mutant(ch) and (ch.genome[0] == 5 or ch.genome[1] == 5):
            dcval += 10
        resskill = SKILL_SPOT  # Skill used to resist
    elif target.hide_resist and ch is not None and char_aff_flagged(ch, aff_flag.hide):
        dcval = _roll_skill(g, ch, SKILL_HIDE)
        if char_get_skill(ch, SKILL_BALANCE):
            dcval += cdiv(char_get_skill(ch, SKILL_BALANCE), 10)
        resskill = SKILL_SPOT

    g.dg_act_check = int(not target.no_trig)

    if type_ == act_to.actor:
        if ch is not None and sendok(ch, to_sleeping) and (not resskill or _roll_skill(g, ch, resskill) >= dcval):
            _perform_act(g, str_, ch, obj, vict_obj, ch)
            return _last_act_message(g)
        return None

    if type_ == act_to.vict:
        to = vict_obj
        if to is not None:
            assert isinstance(to, char_data)
            if sendok(to, to_sleeping) and (not resskill or _roll_skill(g, to, resskill) >= dcval):
                _perform_act(g, str_, ch, obj, vict_obj, to)
                return _last_act_message(g)
        return None

    if type_ == act_to.gmote:
        for i in each_desc(g):
            c = i.character
            if (
                not i.connected
                and c is not None
                and (char_is_npc(c) or not char_prf_flagged(g, c, pref_flag.nogoss))  # someone switched
                and not (c.player_specials is not None and c.player_specials.player_flags.test(player_flag.writing))
                and not room_flagged(g, c.in_room, room_flag.soundproof)
            ):
                from dbat.commands.informative.help import add_history
                from dbat.consts import HIST_GOSSIP

                buf = str_format("@y{}@n", str_)
                _perform_act(g, buf, ch, obj, vict_obj, c)
                buf2 = str_format("{}\r\n", buf)
                add_history(g, c, buf2, HIST_GOSSIP)
        return _last_act_message(g)

    # ASSUMPTION: at this point we know type must be act_to.notvict or act_to.room
    if ch is not None and ch.in_room is not None:
        room = ch.in_room
    elif obj is not None and obj.in_room is not None:
        room = obj.in_room
    else:
        return None

    if type_.value & act_to.room.value:  # quirk: act_to.notvict too, which has the bit
        for d in each_desc(g):
            if d.connected != CON_PLAYING:
                continue
            dc = d.character
            assert dc is not None
            if (
                ch is not None
                and char_in_arena(g, ch)
                and char_prf_flagged(g, dc, pref_flag.arenawatch)
                and arena_watch(g, dc) == ch.in_room
            ):
                buf3 = str_format("@c-----@CArena@c-----@n\r\n{}\r\n@c-----@CArena@c-----@n\r\n", str_)
                _perform_act(g, buf3, ch, obj, vict_obj, dc)
            if dc.listenroom is not None and dc.listenroom > room_vnum(0):
                roll = rand_number(g, 1, 101)
                if not resskill or _roll_skill(g, dc, resskill) >= dcval:
                    eavesdrop = str_format("-----Eavesdrop-----\r\n{}\r\n-----Eavesdrop-----\r\n", str_)
                    if (
                        ch is not None and dc.listenroom == ch.in_room and char_get_skill(dc, SKILL_EAVESDROP) > roll
                    ) or (
                        obj is not None and dc.listenroom == obj.in_room and char_get_skill(dc, SKILL_EAVESDROP) > roll
                    ):
                        _perform_act(g, eavesdrop, ch, obj, vict_obj, dc)

    for to in room_people(g, room):
        if not sendok(to, to_sleeping) or to is ch:
            continue
        if hide_invisible and ch is not None and not char_can_see(g, to, ch):
            continue
        if type_ != act_to.room and to is vict_obj:
            continue
        if resskill and _roll_skill(g, to, resskill) < dcval:
            continue
        _perform_act(g, str_, ch, obj, vict_obj, to)
    return _last_act_message(g)


def send_to_all(g: GameWorld, text: str) -> None:
    """text to everyone playing."""
    from dbat.entities.iterate import each_desc

    for i in each_desc(g):
        if i.connected != CON_PLAYING:
            continue
        write_to_output(g, i, text)


@dataclass(frozen=True, slots=True)
class act_msgs:
    """act_triple()'s messages: to ch, to vict, to the rest of the room."""

    to_char: str = ""
    to_vict: str = ""
    to_room: str = ""
    hide: bool = False


def act_triple(g: GameWorld, m: act_msgs, ch: char_data | None, obj: obj_data | None, vict: char_data | None) -> None:
    """act() of each of m in turn: to ch, to vict, then to the rest of the room."""
    act(g, m.to_char, m.hide, ch, obj, vict, act_target(act_to.actor))
    act(g, m.to_vict, m.hide, ch, obj, vict, act_target(act_to.vict))
    act(g, m.to_room, m.hide, ch, obj, vict, act_target(act_to.notvict))


def act_triple_vict_last(g: GameWorld, m: act_msgs, ch: char_data | None, obj: obj_data | None,
                         vict: char_data | None) -> None:  # fmt: skip
    """... or to ch, to the rest of the room, then to vict."""
    act(g, m.to_char, m.hide, ch, obj, vict, act_target(act_to.actor))
    act(g, m.to_room, m.hide, ch, obj, vict, act_target(act_to.notvict))
    act(g, m.to_vict, m.hide, ch, obj, vict, act_target(act_to.vict))


def send_to_planet(g: GameWorld, type_: int, planet: room_flag, text: str) -> None:
    """text to everyone awake on the planet (type 0), or to those outside there who spot it."""
    from dbat.entities.character_utils import char_get_skill, char_is_awake, char_is_outside
    from dbat.entities.room_utils import room_flagged
    from dbat.net.output import write_to_output
    from dbat.util.rng import axion_dice

    if not text:
        return
    for i in each_desc(g):
        tch = i.character
        if i.connected != CON_PLAYING or tch is None:
            continue
        if not char_is_awake(tch) or not room_flagged(g, tch.in_room, planet):
            continue
        if type_ == 0 or (char_is_outside(g, tch) and char_get_skill(tch, SKILL_SPOT) >= axion_dice(g, -5)):
            write_to_output(g, i, text)


def show_help(g: GameWorld, t: descriptor_data, entry: str) -> None:
    """Shows the first help entry with a keyword that starts with entry."""
    table = g.help_table
    n = len(entry)
    lo, hi = 0, len(table)
    while lo < hi:  # partition_point
        mid = (lo + hi) // 2
        if compare_nocase_n(table[mid].keywords, entry, n) < 0:
            lo = mid + 1
        else:
            hi = mid
    if lo == len(table) or compare_nocase_n(table[lo].keywords, entry, n):
        return
    write_to_output(g, t, str_format("\r\n{}\r\n", table[lo].entry))


def send_to_outdoor(g: GameWorld, text: str) -> None:
    """text to everyone playing who's awake and outdoors."""
    from dbat.entities.character_utils import char_is_awake, char_is_outside
    from dbat.entities.iterate import each_desc

    if not text:
        return
    for i in each_desc(g):
        if i.connected != CON_PLAYING or i.character is None:
            continue
        if not char_is_awake(i.character) or not char_is_outside(g, i.character):
            continue
        write_to_output(g, i, text)


def send_to_moon(g: GameWorld, text: str) -> None:
    """text to everyone playing who's awake and can see a moon."""
    from dbat.entities.character_utils import char_has_moon, char_is_awake
    from dbat.entities.iterate import each_desc

    if not text:
        return
    for i in each_desc(g):
        if i.connected != CON_PLAYING or i.character is None:
            continue
        if not char_is_awake(i.character) or not char_has_moon(g, i.character):
            continue
        write_to_output(g, i, text)
