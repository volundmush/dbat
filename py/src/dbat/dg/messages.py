"""Messages from scripts, as libs/dbat/src/dg/dg_comm.cpp: sub_write() (what %send% and %echoaround% send, with the
characters and objects it names as each one sees them) and send_to_zone()."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import ConnectionState
from dbat.entities import Character, Object, Zone
from dbat.entities.location import Location
lazy from dbat.net.messages import To

__all__ = ["send_to_vicinity", "send_to_zone", "write_with_names"]


@dataclass(slots=True)
class _SubPiece:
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


def _sub_write_to_char(ch: Character, pieces: list[_SubPiece]) -> None:
    """The message as ch sees it."""
    from dbat.util.ctype import to_upper

    sb: list[str] = []
    for piece in pieces:
        sb.append(piece.text)
        who = piece.ch
        t = piece.type
        if t == "~":
            sb.append("someone" if who is None else "you" if who is ch else who.name_seen_by(ch))
        elif t == "|":
            if who is None:
                sb.append("someone's")
            elif who is ch:
                sb.append("your")
            else:
                sb.append(who.name_seen_by(ch))
                sb.append("'s")
        elif t == "^":
            sb.append("its" if who is None or not ch.can_see(who) else "your" if who is ch else who.his_her())
        elif t == "&":
            sb.append("it" if who is None or not ch.can_see(who) else "you" if who is ch else who.he_she())
        elif t == "*":
            sb.append("it" if who is None or not ch.can_see(who) else "you" if who is ch else who.him_her())
        elif t == "_":
            sb.append("something" if piece.obj is None else piece.obj.short_description_for(ch))
    text = "".join(sb) + "\n\r"
    text = to_upper(text[0]) + text[1:]
    ch.send(f"{text}")


def write_with_names(arg: str, ch: Character, targets: To) -> None:
    """Sends arg to ch (To.ACTOR) or to the others in ch's room (To.ROOM), each seeing the characters and
    objects it names as they see them: ~name is the character's name (you), |name its possessive (your), ^name
    his/her/its, &name he/she/it, *name him/her/it, and _name an object's short description. They are found in ch's
    room whether or not ch can see them. A backslash gives the character after it as it is."""
    g = ch.world
    from dbat.dg.uids import get_char_in_room, get_obj_in_room
    from dbat.net.messages import receives

    pieces = [_SubPiece()]
    room = ch.location.place
    to_sleeping = True  # mainly for windows compiles

    p = 0
    while p < len(arg):
        c = arg[p]
        if c in "~|^&*":
            piece = pieces[-1]
            piece.type = c
            name, p = _take_name(arg, p + 1)
            piece.ch = get_char_in_room(g, room, name)
            pieces.append(_SubPiece())
        elif c == "_":
            piece = pieces[-1]
            piece.type = c
            name, p = _take_name(arg, p + 1)
            assert room is not None
            piece.obj = get_obj_in_room(room, name)
            pieces.append(_SubPiece())
        elif c == "\\":  # the next character as it is, if there is one
            p += 1
            if p < len(arg):
                pieces[-1].text += arg[p]
                p += 1
        else:
            pieces[-1].text += c
            p += 1

    if targets is To.ACTOR and receives(ch, to_sleeping):
        _sub_write_to_char(ch, pieces)

    if targets is To.ROOM:
        for to in ch.location.people:
            if to is not ch and receives(to, to_sleeping):
                _sub_write_to_char(to, pieces)


def send_to_vicinity(messg: str, where: Location) -> None:
    """The message to everyone awake in where's vicinity (Location.vicinity()): the surrounding area."""
    near = where.vicinity()
    if not messg or near is None:
        return
    for i in where.world.each_connection():
        c = i.character
        if i.state is ConnectionState.PLAYING and c is not None and c.is_awake() and c.location.vicinity() is near:
            i.send(messg)


def send_to_zone(messg: str, zone: Zone) -> None:
    g = zone.world

    if not messg:
        return
    for i in g.each_connection():
        c = i.character
        if i.state is ConnectionState.PLAYING and c is not None and c.is_awake() and c.location.zone is zone:
            i.send(messg)
