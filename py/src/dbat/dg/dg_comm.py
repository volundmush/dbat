"""Messages from scripts, as libs/dbat/src/dg/dg_comm.cpp: sub_write() (what %send% and %echoaround% send, with the
characters and objects it names as each one sees them) and send_to_zone()."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import act_to
from dbat.entities import Character, Object, Zone
from dbat.structs import GameWorld

__all__ = ["send_to_zone", "sub_write"]


@dataclass(slots=True)
class _sub_piece:
    """A piece of a message: its text, then who or what stands where the next ~|^&*_ was, if one was."""

    text: str = ""
    type: str = ""  # the symbol, or "" for the last piece
    ch: Character | None = None  # for ~ | ^ & *
    obj: Object | None = None  # for _


def _take_name(text: str, p: int) -> tuple[str, int]:
    """The name after a symbol: a word, ending at a space or at punctuation other than '#' and '-', lowercased."""
    from dbat.util.ctype import is_punct, is_space, to_lower

    while p < len(text) and is_space(text[p]):
        p += 1
    name: list[str] = []
    while p < len(text) and not is_space(text[p]) and (not is_punct(text[p]) or text[p] in "#-"):
        name.append(to_lower(text[p]))
        p += 1
    return "".join(name), p


def _sub_write_to_char(g: GameWorld, ch: Character, pieces: list[_sub_piece]) -> None:
    """The message as ch sees it."""
    from dbat.entities.character_utils import (
        char_can_see,
        char_hmhr,
        char_hshr,
        char_hssh,
        char_pers,
        obj_shortdesc_for,
        send_to_char,
    )
    from dbat.util.ctype import to_upper

    sb: list[str] = []
    for piece in pieces:
        sb.append(piece.text)
        who = piece.ch
        t = piece.type
        if t == "~":
            sb.append("someone" if who is None else "you" if who is ch else char_pers(g, who, ch))
        elif t == "|":
            if who is None:
                sb.append("someone's")
            elif who is ch:
                sb.append("your")
            else:
                sb.append(char_pers(g, who, ch))
                sb.append("'s")
        elif t == "^":
            sb.append("its" if who is None or not char_can_see(g, ch, who) else "your" if who is ch else char_hshr(who))
        elif t == "&":
            sb.append("it" if who is None or not char_can_see(g, ch, who) else "you" if who is ch else char_hssh(who))
        elif t == "*":
            sb.append("it" if who is None or not char_can_see(g, ch, who) else "you" if who is ch else char_hmhr(who))
        elif t == "_":
            sb.append("something" if piece.obj is None else obj_shortdesc_for(g, piece.obj, ch))
    text = "".join(sb) + "\n\r"
    text = to_upper(text[0]) + text[1:]
    send_to_char(g, ch, "{}", text)


def sub_write(g: GameWorld, arg: str, ch: Character, targets: act_to) -> None:
    """Sends arg to ch (act_to.actor) and to the others in ch's room (act_to.room), each seeing the characters and
    objects it names as they see them: ~name is the character's name (you), |name its possessive (your), ^name
    his/her/its, &name he/she/it, *name him/her/it, and _name an object's short description. They are found in ch's
    room whether or not ch can see them. A backslash gives the character after it as it is."""
    from dbat.dg.dg_find import get_char_in_room, get_obj_in_room
    from dbat.entities.iterate import room_people
    from dbat.entities.room_utils import room_of
    from dbat.net.messages import sendok

    pieces = [_sub_piece()]
    room = room_of(g, ch.in_room)
    to_sleeping = True  # mainly for windows compiles

    p = 0
    while p < len(arg):
        c = arg[p]
        if c in "~|^&*":
            piece = pieces[-1]
            piece.type = c
            name, p = _take_name(arg, p + 1)
            piece.ch = get_char_in_room(g, room, name)
            pieces.append(_sub_piece())
        elif c == "_":
            piece = pieces[-1]
            piece.type = c
            name, p = _take_name(arg, p + 1)
            assert room is not None
            piece.obj = get_obj_in_room(g, room, name)
            pieces.append(_sub_piece())
        elif c == "\\":  # the next character as it is, if there is one
            p += 1
            if p < len(arg):
                pieces[-1].text += arg[p]
                p += 1
        else:
            pieces[-1].text += c
            p += 1

    if (targets.value & act_to.actor.value) and sendok(ch, to_sleeping):
        _sub_write_to_char(g, ch, pieces)

    if targets.value & act_to.room.value:
        for to in room_people(g, ch.in_room):
            if to is not ch and sendok(to, to_sleeping):
                _sub_write_to_char(g, to, pieces)


def send_to_zone(g: GameWorld, messg: str, zone: Zone) -> None:
    from dbat.entities.character_utils import char_is_awake
    from dbat.entities.iterate import each_desc
    from dbat.entities.room_utils import room_of
    from dbat.net.output import write_to_output

    if not messg:
        return
    for i in each_desc(g):
        c = i.character
        if not i.connected and c is not None and char_is_awake(c) and c.in_room is not None:
            r = room_of(g, c.in_room)
            if (r.zone if r is not None else None) is zone:
                write_to_output(g, i, messg)
