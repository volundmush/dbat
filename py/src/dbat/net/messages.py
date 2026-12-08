"""Messages to players, as libs/dbat/src/net/messages.cpp: act(), which tells a room, a character or the game what
someone did, each seeing the names in it as they see them, and act_triple() for its usual three messages."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Final, cast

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
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.rng import rand_number
from dbat.util.stringutils import compare_nocase_n
from dbat.vnum import room_vnum
lazy from dbat.dg import events
lazy from dbat.net.session import GameSession

__all__ = ["ActMessages", "To", "act", "act_triple", "arena_watch", "receives"]


def arena_watch(ch: Character) -> room_vnum | None:
    """The room of the arena fighter ch watches, or None (and ch stops watching) if there is none."""
    g = ch.world

    found = False
    room: room_vnum | None = None
    for d in g.each_connection():
        if d.state != ConnectionState.PLAYING:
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


class To(Enum):
    """Whom act() tells."""

    ROOM = auto()  # the others in the actor's room (or the object's, with no actor)
    NOT_VICT = auto()  # ... but the victim
    VICT = auto()  # the victim
    ACTOR = auto()  # the actor
    GMOTE = auto()  # everyone playing who hears gossip, wherever they are


_ACT_BIT = MobTrig.ACT.word(0)
ACTNULL = "<NULL>"  # what a code naming nothing gives
_ROOM: Final = MAX_STRING_LENGTH - 3  # the most of a message kept, before its "\r\n"
_CODE = re.compile(r"\$(.?)", re.DOTALL)  # a '$' at the end is a code act() doesn't know, as its '\0' was
_NOT_SPACE = re.compile(r"\S")


def receives(ch: Character, even_asleep: bool) -> bool:
    """Whether ch takes in act()'s and write_with_names()'s messages: it has a connection or an act trigger, is awake
    (unless even_asleep) and isn't writing."""
    listens = ch.desc is not None or (ch.script is not None and bool(ch.script.types & _ACT_BIT))
    writing = ch.player_specials is not None and PlayerFlag.WRITING in ch.player_specials.player_flags
    return listens and (even_asleep or ch.position > Position.SLEEPING) and not writing


# $n, $m, $s and $e: the actor as `to` sees it ($N, $M, $S and $E: the victim)
_PERSON_CODES: Final[dict[str, Callable[[Character, Character], str]]] = {
    "n": lambda who, to: who.name_seen_by(to),
    "m": lambda who, _to: who.him_her(),
    "s": lambda who, _to: who.his_her(),
    "e": lambda who, _to: who.he_she(),
}
# $o, $p and $a: the object as `to` sees it ($O, $P and $A: the victim, an object)
_THING_CODES: Final[dict[str, Callable[[Object, Character], str]]] = {
    "o": lambda it, to: it.name_for(to),
    "p": lambda it, to: it.short_description_for(to),
    "a": lambda it, _to: it.article(),
}


def _text_in(slot: object | None) -> str:
    """What $T, $t and $F give: text act() was handed in its object or victim slot; "<NULL>" for nothing."""
    if slot is None:
        return ACTNULL
    assert isinstance(slot, str), "act() was handed a character or object where it reads text"
    return slot.split("\0", 1)[0]


@dataclass(slots=True)
class _Seen:
    """An act() message's $ codes as `to` sees them, and the victim and the object they named (for act triggers)."""

    ch: Character | None
    obj: Object | str | None
    vict: Character | Object | str | None
    to: Character
    victim: Character | None = None
    target: Object | None = None

    def code(self, code: str) -> str | None:
        """What a $ code gives ($u and $U aside), or None for a code act() doesn't know."""
        if (person := _PERSON_CODES.get(code)) is not None:
            assert self.ch is not None
            return person(self.ch, self.to)
        if (thing := _THING_CODES.get(code)) is not None:
            if self.obj is None:
                return ACTNULL
            assert isinstance(self.obj, Object)
            return thing(self.obj, self.to)
        if code.isupper() and (person := _PERSON_CODES.get(code.lower())) is not None:
            if self.vict is None:
                return ACTNULL
            assert isinstance(self.vict, Character)
            self.victim = self.vict
            return person(self.vict, self.to)
        if code.isupper() and (thing := _THING_CODES.get(code.lower())) is not None:
            if self.vict is None:
                return ACTNULL
            assert isinstance(self.vict, Object)
            self.target = self.vict
            return thing(self.vict, self.to)
        match code:
            case "t":
                return _text_in(self.obj)
            case "T":
                return _text_in(self.vict)
            case "F":
                from dbat.util.stringutils import fname

                return ACTNULL if self.vict is None else fname(_text_in(self.vict))
            case "$":
                return "$"
            case _:
                return None


def _capitalise_last_word(text: str) -> str:
    """$u: the last word of text so far capitalised (its first letter, after the last of isspace()'s spaces)."""
    word = max(text.rfind(c) for c in " \t\n\v\f\r") + 1
    return text[:word] + text[word : word + 1].upper() + text[word + 1 :]


def _perform_act(text: str, ch: Character | None, obj: Object | str | None, vict: Character | Object | str | None,
                 to: Character) -> None:  # fmt: skip
    """The message as to sees it, with its $ codes worked out, sent to to's connection and to its act triggers. A code
    act() doesn't know sends nothing."""
    from dbat.util.stringutils import CAP

    seen = _Seen(ch, obj, vict, to)
    out: list[str] = []
    capitalise_next = False  # $U: the next character that isn't a space
    for k, piece in enumerate(_CODE.split(text)):
        if k % 2:  # a code
            if piece == "u":
                out = [_capitalise_last_word("".join(out)[:_ROOM])]
                continue
            if piece == "U":
                capitalise_next = True
                continue
            said = seen.code(piece)
            if said is None:
                return
            piece = said
        if capitalise_next and (first := _NOT_SPACE.search(piece)) is not None:
            at = first.start()
            piece = piece[:at] + piece[at].upper() + piece[at + 1 :]
            capitalise_next = False
        out.append(piece)
    message = "".join(out)[:_ROOM] + "\r\n"

    # capitalised only if it goes to a connection, though the trigger and last_act_message see it too (quirk)
    if to.desc is not None:
        to.desc.send(CAP(message))
    if to.is_npc() and to is not ch:
        # quirk S6: a social's body part, text in obj's slot, reaches the trigger as if it were an object
        events.act(to, message, ch, seen.victim, cast(Object | None, obj), seen.target)
    to.world.last_act_message = message


def _roll_skill(ch: Character, snum: Skill) -> int:
    from dbat.systems.spells import roll_skill

    return roll_skill(ch, snum)


def _sneak_difficulty(ch: Character) -> int:
    """What those who'd see ch, sneaking, must roll on spot to see it: its move silently, helped by balance and camo."""
    difficulty = _roll_skill(ch, Skill.MOVE_SILENTLY)
    if ch.skill(Skill.BALANCE):
        difficulty += ch.skill(Skill.BALANCE) // 10
    if ch.has_mutation(Mutation.NATURAL_CAMO):
        difficulty += 10
    return difficulty


def _spots(ch: Character, difficulty: int | None) -> bool:
    """Whether ch sees a sneak whose difficulty that is (anyone sees what no one sneaks)."""
    return difficulty is None or _roll_skill(ch, Skill.SPOT) >= difficulty


def act(
    text: str,
    ch: Character | None,
    obj: Object | str | None = None,
    vict: Character | Object | str | None = None,
    *,
    to: To = To.ROOM,
    hide_invisible: bool = True,
    even_asleep: bool = False,
    sneaking: bool = False,
) -> str | None:
    """Tells whom `to` says about something ch did, with obj and vict (a character, an object or text) for its $ codes.

    A room's message is hidden from those who can't see ch, unless hide_invisible is off; even_asleep reaches those
    asleep; sneaking hides it from those who fail to spot ch, if ch sneaks. The world is ch's, obj's or vict's: with
    none of them there is nobody to tell. Returns the message the last act() made, or None if there has been none
    (quirk S5: even one an earlier act() made, when this one sent nothing)."""
    from dbat.entities.entity import Entity

    holder = ch if ch is not None else obj if isinstance(obj, Entity) else vict if isinstance(vict, Entity) else None
    if holder is None:
        return None
    g = holder.world

    text = text.split("\0", 1)[0]  # the message ends at a '\0', as a C string did
    if not text:
        return None
    difficulty = _sneak_difficulty(ch) if sneaking and ch is not None and has_flag(ch, AffFlag.SNEAK) else None

    match to:
        case To.ACTOR:
            if ch is None or not receives(ch, even_asleep) or not _spots(ch, difficulty):
                return None
            _perform_act(text, ch, obj, vict, ch)
        case To.VICT:
            if vict is None:
                return None
            assert isinstance(vict, Character)
            if not receives(vict, even_asleep) or not _spots(vict, difficulty):
                return None
            _perform_act(text, ch, obj, vict, vict)
        case To.GMOTE:
            _act_to_game(g, text, ch, obj, vict)
        case To.ROOM | To.NOT_VICT:
            if not _act_to_room(g, text, ch, obj, vict, to, hide_invisible, even_asleep, difficulty):
                return None
    return _last_act_message(g)


def _last_act_message(g: GameWorld) -> str | None:
    return g.last_act_message or None


def _act_to_game(g: GameWorld, text: str, ch: Character | None, obj: Object | str | None,
                 vict: Character | Object | str | None) -> None:  # fmt: skip
    """To.GMOTE: the message, in yellow, to everyone playing who hears gossip and isn't writing or soundproofed, and
    into their gossip history (as it was written, its codes and all)."""
    from dbat.commands.informative.help import add_history

    coloured = f"@y{text}@n"
    for i in g.each_connection():
        c = i.character
        if (
            i.state is ConnectionState.PLAYING
            and c is not None
            and (c.is_npc() or not has_flag(c, PrefFlag.NOGOSS))  # someone switched
            and not (c.player_specials is not None and PlayerFlag.WRITING in c.player_specials.player_flags)
            and not has_flag(g.room(c.in_room), RoomFlag.SOUNDPROOF)
        ):
            _perform_act(coloured, ch, obj, vict, c)
            add_history(c, f"{coloured}\r\n", History.GOSSIP)


def _act_to_room(g: GameWorld, text: str, ch: Character | None, obj: Object | str | None,
                 vict: Character | Object | str | None, to: To, hide_invisible: bool, even_asleep: bool,
                 difficulty: int | None) -> bool:  # fmt: skip
    """To.ROOM and To.NOT_VICT: the message to those watching or overhearing the room, then to the others in it; False
    if neither ch nor obj is in a room."""
    if ch is not None and ch.in_room is not None:
        room = ch.in_room
    elif isinstance(obj, Object) and obj.in_room is not None:
        room = obj.in_room
    else:
        return False
    _act_from_afar(g, text, ch, obj, vict, difficulty)
    for other in g.room_people(room):
        if not receives(other, even_asleep) or other is ch:
            continue
        if hide_invisible and ch is not None and not other.can_see(ch):
            continue
        if to is To.NOT_VICT and other is vict:
            continue
        if not _spots(other, difficulty):
            continue
        _perform_act(text, ch, obj, vict, other)
    return True


def _act_from_afar(g: GameWorld, text: str, ch: Character | None, obj: Object | str | None,
                   vict: Character | Object | str | None, difficulty: int | None) -> None:  # fmt: skip
    """A room's message to those watching ch fight in the arena, and to those eavesdropping on the room who hear it."""
    for d in g.each_connection():
        if d.state != ConnectionState.PLAYING:
            continue
        dc = d.character
        assert dc is not None
        if ch is not None and ch.in_arena() and has_flag(dc, PrefFlag.ARENAWATCH) and arena_watch(dc) == ch.in_room:
            _perform_act(f"@c-----@CArena@c-----@n\r\n{text}\r\n@c-----@CArena@c-----@n\r\n", ch, obj, vict, dc)
        if dc.listenroom is not None and dc.listenroom > room_vnum(0):
            roll = rand_number(g, 1, 101)
            if not _spots(dc, difficulty):
                continue
            near = (ch is not None and dc.listenroom == ch.in_room) or (
                isinstance(obj, Object) and dc.listenroom == obj.in_room
            )
            if near and dc.skill(Skill.EAVESDROP) > roll:
                _perform_act(f"-----Eavesdrop-----\r\n{text}\r\n-----Eavesdrop-----\r\n", ch, obj, vict, dc)


@dataclass(frozen=True, slots=True)
class ActMessages:
    """act_triple()'s messages: to ch, to vict, to the others (hidden from those who can't see ch, if hide)."""

    to_char: str = ""
    to_vict: str = ""
    to_room: str = ""
    hide: bool = False


def act_triple(m: ActMessages, ch: Character | None, obj: Object | None, vict: Character | None, *,
               vict_last: bool = False) -> None:  # fmt: skip
    """act() of each of m in turn: to ch, to vict, then to the rest of the room (or with vict_last, to vict last)."""
    act(m.to_char, ch, obj, vict, to=To.ACTOR)
    if not vict_last:
        act(m.to_vict, ch, obj, vict, to=To.VICT)
    act(m.to_room, ch, obj, vict, to=To.NOT_VICT, hide_invisible=m.hide)
    if vict_last:
        act(m.to_vict, ch, obj, vict, to=To.VICT)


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
    t.send("\r\n{}\r\n", table[lo].entry)
