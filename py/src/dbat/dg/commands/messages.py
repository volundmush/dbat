"""Script commands that say things: echo, asound, send, echoaround, zoneecho and recho (dg_mobcmd.cpp, dg_objcmd.cpp
and dg_wldcmd.cpp). zoneecho and recho are one command for every kind; a mob's echo, asound, send and echoaround are
its own (it speaks from where it stands, sees whom it names, and is a game command), and an object's and a room's are
one command each."""

from __future__ import annotations

from dbat.commands.base import Match
from dbat.commands.command import ported
from dbat.consts import NUM_OF_DIRS, act_to
from dbat.dg.commands.runner import AnyRunner, MobRunner, ObjectRunner, RoomRunner, echo_around, mob_cmd_allowed
from dbat.entities import Character
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld
from dbat.systems.search import search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.formatting import str_format
from dbat.util.stringutils import is_number, parse_int
from dbat.vnum import room_vnum
lazy from dbat.dg.messages import send_to_zone, write_with_names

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
        r.log(str_format("{}echo called with no args", r.letter))
        return
    room = r.room()
    if room is None:  # (only an object can be nowhere)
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
    if room is None:
        r.log("oecho called by object in NOWHERE")  # quirk: an object's oasound logs as oecho
        return
    here = room_of(r.g, room)
    for door in range(NUM_OF_DIRS):
        exit_ = here.dir_option[door] if here is not None else None
        if exit_ is not None and exit_.to_room is not None and exit_.to_room != room:
            r.echo_to(exit_.to_room, text)


def send(r: ObjectRunner | RoomRunner, argument: str, around: bool = False) -> None:
    """osend, wsend: the message to the one named; around (oechoaround, wechoaround), to everyone else in their room.
    Either logs as send."""
    name, msg = take_word(argument)
    if not name:
        r.log(str_format("{}send called with no args", r.letter))
        return
    msg = skip_spaces(msg)
    if not msg:
        r.log(str_format("{}send called without a message", r.letter))
        return
    ch, _ = r.target(name)
    if ch is None:
        r.log(str_format("no target found for {}send", r.letter))
    elif around:
        r.echo_around(msg, ch)
    else:
        write_with_names(r.g, msg, ch, act_to.actor)


def zoneecho(r: AnyRunner, argument: str) -> None:
    """The message to everyone in the zone of the room numbered."""
    from dbat.olc.genzon import find_zone_by_thing

    room_number, msg = take_word(argument)
    msg = skip_spaces(msg)
    if not room_number or not msg:
        r.log(str_format("{}zoneecho called with too few args", r.letter))
        return
    zone = find_zone_by_thing(r.g, parse_int(room_number))
    if zone is None:
        r.log(str_format("{}zoneecho called for nonexistant zone", r.letter))
    else:
        send_to_zone(r.g, msg + "\r\n", zone)


def recho(r: AnyRunner, argument: str) -> None:
    """The message to everyone in the range of room numbers (Thx to Jamie Nelson of 4D for this contribution)."""
    from dbat.net.messages import send_to_range

    start, msg = take_arg(argument)
    finish, msg = take_arg(msg)
    msg = skip_spaces(msg)
    if not msg or not start or not finish or not is_number(start) or not is_number(finish):
        r.log(r.choose("mrecho called with too few args", "orecho: too few args", "wrecho: too few args"))
    else:
        send_to_range(r.g, room_vnum(parse_int(start)), room_vnum(parse_int(finish)), str_format("{}\r\n", msg))


# ---- a mob's --------------------------------------------------------------------------------------------------------


@ported("do_mecho")
def do_mecho(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    """The message to the room at large."""
    if not mob_cmd_allowed(g, ch, True):
        return
    if not argument:
        MobRunner(ch).log("mecho called with no arguments")
        return
    write_with_names(g, skip_spaces(argument), ch, act_to.room)


@ported("do_masound")
def do_masound(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    """The message to all the rooms around the mob."""
    if not mob_cmd_allowed(g, ch, True):
        return
    if not argument:
        MobRunner(ch).log("masound called with no argument")
        return
    text = skip_spaces(argument)
    was_in_room = ch.in_room
    r = room_of(g, was_in_room)
    for door in range(NUM_OF_DIRS):
        newexit = r.dir_option[door] if r is not None else None
        if newexit is not None and newexit.to_room is not None and newexit.to_room != was_in_room:
            ch.in_room = newexit.to_room
            write_with_names(g, text, ch, act_to.room)
    ch.in_room = was_in_room


def _named(g: GameWorld, ch: Character, argument: str, command: str) -> tuple[Character | None, str]:
    """msend's and mechoaround's victim and message, the victim logged if there's none."""
    r = MobRunner(ch)
    arg, rest = take_arg(argument)
    msg = skip_spaces(rest)
    if not arg:
        r.log(str_format("{} called with no argument", command))
        return None, msg
    t = search_target(arg)
    victim = r.victim(t)
    if victim is None:
        r.log(str_format("{}: victim ({}) does not exist", command, t.name))
    return victim, msg


@ported("do_msend")
def do_msend(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    """The message to the victim only."""
    if not mob_cmd_allowed(g, ch, True):
        return
    victim, msg = _named(g, ch, argument, "msend")
    if victim is not None:
        write_with_names(g, msg, victim, act_to.actor)


@ported("do_mechoaround")
def do_mechoaround(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    """The message to everyone in the room other than the mob and victim."""
    if not mob_cmd_allowed(g, ch, True):
        return
    victim, msg = _named(g, ch, argument, "mechoaround")
    if victim is not None:
        echo_around(g, msg, victim)


@ported("do_mzoneecho")
def do_mzoneecho(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    if mob_cmd_allowed(g, ch, True):
        zoneecho(MobRunner(ch), argument)


@ported("do_mrecho")
def do_mrecho(g: GameWorld, ch: Character, argument: str, cmd: Match | None, subcmd: int) -> None:
    if mob_cmd_allowed(g, ch, False):
        recho(MobRunner(ch), argument)
