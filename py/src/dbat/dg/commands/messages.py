"""Script commands that say things: echo, asound, send, echoaround, zoneecho and recho (dg_mobcmd.cpp, dg_objcmd.cpp
and dg_wldcmd.cpp). zoneecho and recho are one command for every kind; a mob's echo, asound, send and echoaround are
its own (it speaks from where it stands, sees whom it names, and is a game command), and an object's and a room's are
one command each."""

from __future__ import annotations

from dbat.consts import Direction
from dbat.dg.commands.runner import AnyRunner, MobRunner, ObjectRunner, RoomRunner, echo_around, mob_cmd_allowed
from dbat.entities import Character
from dbat.entities.location import read_place
from dbat.systems.search import SearchTarget
from dbat.util.args import skip_spaces, take_arg, take_word
lazy from dbat.dg.messages import send_to_zone, write_with_names
lazy from dbat.net.messages import To

__all__ = [
    "asound",
    "do_masound",
    "do_mecho",
    "do_mechoaround",
    "do_mrecho",
    "do_msend",
    "do_mzoneecho",
    "echo",
    "recho",
    "send",
    "zoneecho",
]


def echo(r: ObjectRunner | RoomRunner, argument: str) -> None:
    """oecho, wecho: the message to everyone in the room."""
    text = skip_spaces(argument)
    if not text:
        r.log(f"{r.letter}echo called with no args")
        return
    room = r.room()
    if not room:  # (only an object can be nowhere)
        r.log("oecho called by object in NOWHERE")
        return
    r.echo_to(room, text)


def asound(r: ObjectRunner | RoomRunner, argument: str) -> None:
    """oasound, wasound: the message to the rooms around."""
    text = skip_spaces(argument)
    if not text:
        r.log(r.choose("", "oasound called with no args", "wasound called with no argument"))
        return
    room = r.room()
    if not room:
        r.log("oasound called by object in NOWHERE")
        return
    for door in Direction:
        exit_ = room.exit(door)
        if exit_ is not None and (to := exit_.to_room) and to != room:
            r.echo_to(to, text)


def send(r: ObjectRunner | RoomRunner, argument: str, around: bool = False) -> None:
    """osend, wsend: the message to the one named; around (oechoaround, wechoaround), to everyone else in their room.
    Either logs as send."""
    name, msg = take_word(argument)
    if not name:
        r.log(f"{r.letter}send called with no args")
        return
    msg = skip_spaces(msg)
    if not msg:
        r.log(f"{r.letter}send called without a message")
        return
    ch, _ = r.target(name)
    if ch is None:
        r.log(f"no target found for {r.letter}send")
    elif around:
        r.echo_around(msg, ch)
    else:
        write_with_names(msg, ch, To.ACTOR)


def zoneecho(r: AnyRunner, argument: str) -> None:
    """The message to everyone in the zone of the room numbered."""

    room_number, msg = take_word(argument)
    msg = skip_spaces(msg)
    if not room_number or not msg:
        r.log(f"{r.letter}zoneecho called with too few args")
        return
    number = read_place(room_number)  # (any in a zone's range will do, whether or not there is such a room)
    if number is not None:
        zone = r.g.zone_for_room(number)
    else:  # or any place, a tile as "#A2:59:399:2": its zone
        there = r.g.find_location(room_number)
        zone = there.zone if there is not None else None
    if zone is None:
        r.log(f"{r.letter}zoneecho called for nonexistent zone")
    else:
        send_to_zone(msg + "\r\n", zone)


def recho(r: AnyRunner, argument: str) -> None:
    """The message to everyone in the range of room numbers (Thx to Jamie Nelson of 4D for this contribution)."""

    start, msg = take_arg(argument)
    finish, msg = take_arg(msg)
    msg = skip_spaces(msg)
    first, last = read_place(start), read_place(finish)  # (the rooms needn't be there)
    if not msg or first is None or last is None:
        r.log(r.choose("mrecho called with too few args", "orecho: too few args", "wrecho: too few args"))
    else:
        r.g.send_to_range(first, last, f"{msg}\r\n")


# ---- a mob's --------------------------------------------------------------------------------------------------------


def do_mecho(ch: Character, argument: str) -> None:
    """The message to the room at large."""
    if not mob_cmd_allowed(ch, True):
        return
    if not argument:
        MobRunner(ch).log("mecho called with no arguments")
        return
    write_with_names(skip_spaces(argument), ch, To.ROOM)


def do_masound(ch: Character, argument: str) -> None:
    """The message to all the rooms around the mob."""
    if not mob_cmd_allowed(ch, True):
        return
    if not argument:
        MobRunner(ch).log("masound called with no argument")
        return
    text = skip_spaces(argument)
    here = ch.location
    for door in Direction:
        exit_ = here.exit(door)
        if exit_ is not None and (to := exit_.to_room) and to != here:
            ch.location = to  # (as if there, while it's said)
            write_with_names(text, ch, To.ROOM)
    ch.location = here


def _named(ch: Character, argument: str, command: str) -> tuple[Character | None, str]:
    """msend's and mechoaround's victim and message, the victim logged if there's none."""
    r = MobRunner(ch)
    arg, rest = take_arg(argument)
    msg = skip_spaces(rest)
    if not arg:
        r.log(f"{command} called with no argument")
        return None, msg
    t = SearchTarget(arg)
    victim = r.victim(t)
    if victim is None:
        r.log(f"{command}: victim ({t.name}) does not exist")
    return victim, msg


def do_msend(ch: Character, argument: str) -> None:
    """The message to the victim only."""
    if not mob_cmd_allowed(ch, True):
        return
    victim, msg = _named(ch, argument, "msend")
    if victim is not None:
        write_with_names(msg, victim, To.ACTOR)


def do_mechoaround(ch: Character, argument: str) -> None:
    """The message to everyone in the room other than the mob and victim."""
    if not mob_cmd_allowed(ch, True):
        return
    victim, msg = _named(ch, argument, "mechoaround")
    if victim is not None:
        echo_around(msg, victim)


def do_mzoneecho(ch: Character, argument: str) -> None:
    if mob_cmd_allowed(ch, True):
        zoneecho(MobRunner(ch), argument)


def do_mrecho(ch: Character, argument: str) -> None:
    if mob_cmd_allowed(ch, False):
        recho(MobRunner(ch), argument)
