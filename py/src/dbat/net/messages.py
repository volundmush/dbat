"""Messages to players, as libs/dbat/src/net/messages.cpp: send_to_room(), send_to_range() and act(). They write to
descriptors' output buffers (sending them is networking, P6). What needs the game's rules raises until P5: an act()
resisted by spotting (roll_skill()) and send_to_room()'s arena watchers."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import (
    MAX_STRING_LENGTH,
    AffFlag,
    ConnectionState,
    History,
    MobTrig,
    Mutation,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.net.output import write_to_output
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import compare_nocase_n
from dbat.vnum import room_vnum
lazy from dbat.dg import events
lazy from dbat.net.session import GameSession

__all__ = [
    "act",
    "act_msgs",
    "act_target",
    "act_triple",
    "act_triple_vict_last",
    "arena_watch",
    "sendok",
]


def arena_watch(ch: Character) -> room_vnum | None:
    """The room of the arena fighter ch watches, or None (and ch stops watching) if there is none."""
    g = ch.world

    found = False
    room: room_vnum | None = None
    for d in g.each_connection():
        if d.connected != ConnectionState.PLAYING:
            continue
        assert d.character is not None
        if d.character.in_arena() and ch.arenawatch == d.character.idnum:
            found = True
            room = d.character.in_room
    if not found:
        set_flag(ch, PrefFlag.ARENAWATCH, False)
        ch.arenawatch = -1
        return None
    return room


@dataclass(frozen=True, slots=True)
class act_target:
    """Whom act() tells, and how (comm.hpp): act_target(act_to.room, even_asleep=True)."""

    to: act_to
    even_asleep: bool = False  # even if they sleep
    no_trig: bool = False  # don't check act triggers
    sneak_resist: bool = False  # each roll their spot against the actor's move silently, if it sneaks
    hide_resist: bool = False  # ... or against its hide, if it hides


_ACT_BIT = MobTrig.ACT.word(0)
ACTNULL = "<NULL>"


def sendok(ch: Character, to_sleeping: bool) -> bool:
    """act()/sub_write(): should ch receive this message? (to_sleeping: deliver even to sleeping characters)"""
    listens = ch.desc is not None or (ch.script is not None and bool(ch.script.types & _ACT_BIT))
    writing = ch.player_specials is not None and PlayerFlag.WRITING in ch.player_specials.player_flags
    return listens and (to_sleeping or ch.position > Position.SLEEPING) and not writing


def _text_in(slot: object | None) -> str:
    """What $T, $t and $F give: text act() was handed in its object or victim slot; "<NULL>" for nothing."""
    if slot is None:
        return ACTNULL
    assert isinstance(slot, str), "act() was handed a character or object where it reads text"
    return slot.split("\0", 1)[0]


def _perform_act(orig: str, ch: Character | None, obj: Object | None, vict_obj: object | None,
                 to: Character) -> None:  # fmt: skip
    """The message as to sees it, with its $ codes worked out, sent to to's connection and to its act triggers."""
    g = to.world
    from dbat.util.stringutils import CAP, fname

    room = MAX_STRING_LENGTH - 3  # the most of the message kept, before its "\r\n"
    text: list[str] = []
    uppercasenext = False
    dg_victim: Character | None = None
    dg_target: Object | None = None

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

    def vict_char() -> Character:
        assert isinstance(vict_obj, Character)
        return vict_obj

    def vict_object() -> Object:
        assert isinstance(vict_obj, Object)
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
            i = ch.name_seen_by(to)
        elif code == "N":
            i = vict_char().name_seen_by(to) if vict_obj is not None else ACTNULL
            dg_victim = vict_char() if vict_obj is not None else None
        elif code == "m":
            assert ch is not None
            i = ch.him_her()
        elif code == "M":
            i = vict_char().him_her() if vict_obj is not None else ACTNULL
            dg_victim = vict_char() if vict_obj is not None else None
        elif code == "s":
            assert ch is not None
            i = ch.his_her()
        elif code == "S":
            i = vict_char().his_her() if vict_obj is not None else ACTNULL
            dg_victim = vict_char() if vict_obj is not None else None
        elif code == "e":
            assert ch is not None
            i = ch.he_she()
        elif code == "E":
            i = vict_char().he_she() if vict_obj is not None else ACTNULL
            dg_victim = vict_char() if vict_obj is not None else None
        elif code == "o":
            i = obj.name_for(to) if obj is not None else ACTNULL
        elif code == "O":
            i = vict_object().name_for(to) if vict_obj is not None else ACTNULL
            dg_target = vict_object() if vict_obj is not None else None
        elif code == "p":
            i = obj.short_description_for(to) if obj is not None else ACTNULL
        elif code == "P":
            i = vict_object().short_description_for(to) if vict_obj is not None else ACTNULL
            dg_target = vict_object() if vict_obj is not None else None
        elif code == "a":
            i = obj.article() if obj is not None else ACTNULL
        elif code == "A":
            i = vict_object().article() if vict_obj is not None else ACTNULL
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
        write_to_output(to.desc, CAP(message))

    if to.is_npc() and g.dg_act_check and to is not ch:
        events.act(to, message, ch, dg_victim, obj, dg_target)

    g.last_act_message = message


def _roll_skill(ch: Character, snum: Skill) -> int:
    from dbat.systems.spells import roll_skill

    return roll_skill(ch, snum)


def _last_act_message(g: GameWorld) -> str | None:
    """The message the last act() made, which act() returns even when it sent nothing this time (quirk), or None if
    there has been none."""
    return g.last_act_message or None


def act(
    str_: str,
    hide_invisible: bool,
    ch: Character | None,
    obj: Object | None,
    vict_obj: object | None,
    target: act_target,
) -> str | None:
    """Tells whom target says about something ch did, with obj and vict_obj (a character, an object or text); the
    message the last act() made (quirk: even when it sent nothing this time), or None if there has been none. The world
    is ch's, obj's or vict_obj's: with none of them there is nobody to tell."""
    from dbat.entities.entity import Entity

    holder = ch if ch is not None else obj if obj is not None else vict_obj if isinstance(vict_obj, Entity) else None
    if holder is None:
        return None
    g = holder.world

    dcval = resskill = 0
    to_sleeping = target.even_asleep
    type_ = target.to

    str_ = str_.split("\0", 1)[0]  # the message ends at a '\0', as a C string did
    if not str_:
        return None

    if target.sneak_resist and ch is not None and has_flag(ch, AffFlag.SNEAK):
        dcval = _roll_skill(ch, Skill.MOVE_SILENTLY)  # How difficult to counter?
        if ch.skill(Skill.BALANCE):
            dcval += ch.skill(Skill.BALANCE) // 10
        if ch.has_mutation(Mutation.NATURAL_CAMO):
            dcval += 10
        resskill = Skill.SPOT  # Skill used to resist
    elif target.hide_resist and ch is not None and has_flag(ch, AffFlag.HIDE):
        dcval = _roll_skill(ch, Skill.HIDE)
        if ch.skill(Skill.BALANCE):
            dcval += ch.skill(Skill.BALANCE) // 10
        resskill = Skill.SPOT

    g.dg_act_check = int(not target.no_trig)

    if type_ == act_to.actor:
        if ch is not None and sendok(ch, to_sleeping) and (not resskill or _roll_skill(ch, resskill) >= dcval):
            _perform_act(str_, ch, obj, vict_obj, ch)
            return _last_act_message(g)
        return None

    if type_ == act_to.vict:
        to = vict_obj
        if to is not None:
            assert isinstance(to, Character)
            if sendok(to, to_sleeping) and (not resskill or _roll_skill(to, resskill) >= dcval):
                _perform_act(str_, ch, obj, vict_obj, to)
                return _last_act_message(g)
        return None

    if type_ == act_to.gmote:
        for i in g.each_connection():
            c = i.character
            if (
                i.connected is ConnectionState.PLAYING
                and c is not None
                and (c.is_npc() or not has_flag(c, PrefFlag.NOGOSS))  # someone switched
                and not (c.player_specials is not None and PlayerFlag.WRITING in c.player_specials.player_flags)
                and not has_flag(g.room(c.in_room), RoomFlag.SOUNDPROOF)
            ):
                from dbat.commands.informative.help import add_history

                buf = str_format("@y{}@n", str_)
                _perform_act(buf, ch, obj, vict_obj, c)
                buf2 = str_format("{}\r\n", buf)
                add_history(c, buf2, History.GOSSIP)
        return _last_act_message(g)

    # ASSUMPTION: at this point we know type must be act_to.notvict or act_to.room
    if ch is not None and ch.in_room is not None:
        room = ch.in_room
    elif obj is not None and obj.in_room is not None:
        room = obj.in_room
    else:
        return None

    if type_.value & act_to.room.value:  # quirk: act_to.notvict too, which has the bit
        for d in g.each_connection():
            if d.connected != ConnectionState.PLAYING:
                continue
            dc = d.character
            assert dc is not None
            if ch is not None and ch.in_arena() and has_flag(dc, PrefFlag.ARENAWATCH) and arena_watch(dc) == ch.in_room:
                buf3 = str_format("@c-----@CArena@c-----@n\r\n{}\r\n@c-----@CArena@c-----@n\r\n", str_)
                _perform_act(buf3, ch, obj, vict_obj, dc)
            if dc.listenroom is not None and dc.listenroom > room_vnum(0):
                roll = rand_number(g, 1, 101)
                if not resskill or _roll_skill(dc, resskill) >= dcval:
                    eavesdrop = str_format("-----Eavesdrop-----\r\n{}\r\n-----Eavesdrop-----\r\n", str_)
                    if (ch is not None and dc.listenroom == ch.in_room and dc.skill(Skill.EAVESDROP) > roll) or (
                        obj is not None and dc.listenroom == obj.in_room and dc.skill(Skill.EAVESDROP) > roll
                    ):
                        _perform_act(eavesdrop, ch, obj, vict_obj, dc)

    for to in g.room_people(room):
        if not sendok(to, to_sleeping) or to is ch:
            continue
        if hide_invisible and ch is not None and not to.can_see(ch):
            continue
        if type_ != act_to.room and to is vict_obj:
            continue
        if resskill and _roll_skill(to, resskill) < dcval:
            continue
        _perform_act(str_, ch, obj, vict_obj, to)
    return _last_act_message(g)


@dataclass(frozen=True, slots=True)
class act_msgs:
    """act_triple()'s messages: to ch, to vict, to the rest of the room."""

    to_char: str = ""
    to_vict: str = ""
    to_room: str = ""
    hide: bool = False


def act_triple(m: act_msgs, ch: Character | None, obj: Object | None, vict: Character | None) -> None:
    """act() of each of m in turn: to ch, to vict, then to the rest of the room."""
    act(m.to_char, m.hide, ch, obj, vict, act_target(act_to.actor))
    act(m.to_vict, m.hide, ch, obj, vict, act_target(act_to.vict))
    act(m.to_room, m.hide, ch, obj, vict, act_target(act_to.notvict))


def act_triple_vict_last(m: act_msgs, ch: Character | None, obj: Object | None, vict: Character | None) -> None:
    """... or to ch, to the rest of the room, then to vict."""
    act(m.to_char, m.hide, ch, obj, vict, act_target(act_to.actor))
    act(m.to_room, m.hide, ch, obj, vict, act_target(act_to.notvict))
    act(m.to_vict, m.hide, ch, obj, vict, act_target(act_to.vict))


def show_help(t: GameSession, entry: str) -> None:
    """Shows the first help entry with a keyword that starts with entry."""
    g = t.world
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
    write_to_output(t, str_format("\r\n{}\r\n", table[lo].entry))
