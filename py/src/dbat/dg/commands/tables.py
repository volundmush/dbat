"""The object and room command tables, and the interpreters that run a script line of an object's or a room's by
them (a mob's commands are game commands, in the game's command table). A command is the first in its table whose
name begins with the line's first word, so the tables keep the C++'s order."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from dbat.dg.commands.acting import damage, force
from dbat.dg.commands.loading import dupe, load, otransform, purge
from dbat.dg.commands.messages import asound, echo, recho, send, zoneecho
from dbat.dg.commands.moving import at, ogoto, teleport
from dbat.dg.commands.runner import ObjectRunner, RoomRunner
from dbat.dg.commands.world import door, osetval, otimer, weffect
from dbat.entities import Object, Room
from dbat.structs import GameWorld
from dbat.util.args import skip_spaces, take_word
from dbat.util.formatting import str_format

__all__ = ["OBJECT_COMMANDS", "ROOM_COMMANDS", "obj_command_interpreter", "wld_command_interpreter"]

type _ObjectCommand = Callable[[ObjectRunner, str], None]
type _RoomCommand = Callable[[RoomRunner, str], None]

OBJECT_COMMANDS: tuple[tuple[str, _ObjectCommand | None], ...] = (
    ("RESERVED", None),  # this must be first -- for specprocs
    ("oasound ", asound),
    ("oat ", at),
    ("odoor ", door),
    ("odupe ", dupe),
    ("odamage ", damage),
    ("oecho ", echo),
    ("oechoaround ", partial(send, around=True)),
    ("oforce ", force),
    ("ogoto ", ogoto),
    ("oload ", load),
    ("opurge ", purge),
    ("orecho ", recho),
    ("osend ", send),
    ("osetval ", osetval),
    ("oteleport ", teleport),
    ("otimer ", otimer),
    ("otransform ", otransform),
    ("ozoneecho ", zoneecho),  # fix by Rumble
)

ROOM_COMMANDS: tuple[tuple[str, _RoomCommand | None], ...] = (
    ("RESERVED", None),  # this must be first -- for specprocs
    ("wasound ", asound),
    ("wdoor ", door),
    ("wecho ", echo),
    ("wechoaround ", partial(send, around=True)),
    ("wforce ", force),
    ("wload ", load),
    ("wpurge ", purge),
    ("wrecho ", recho),
    ("wsend ", send),
    ("wteleport ", teleport),
    ("wzoneecho ", zoneecho),
    ("wdamage ", damage),
    ("wat ", at),
    ("weffect ", weffect),
)


def _command[R](
    table: tuple[tuple[str, Callable[[R, str], None] | None], ...], word: str
) -> Callable[[R, str], None] | None:
    """The first command in table whose name begins with word, None if none does."""
    for name, fn in table:
        if name.startswith(word):
            assert fn is not None, "a script command that is a start of RESERVED"
            return fn
    return None


def obj_command_interpreter(g: GameWorld, obj: Object, argument: str) -> None:
    """Runs a line of an object's script."""
    argument = skip_spaces(argument)
    if not argument:  # just drop to next line for hitting CR
        return
    word, line = take_word(argument)
    runner = ObjectRunner(obj)
    fn = _command(OBJECT_COMMANDS, word)
    if fn is None:
        runner.log(str_format("Unknown object cmd: '{}'", argument))
    else:
        fn(runner, line)


def wld_command_interpreter(g: GameWorld, room: Room, argument: str) -> None:
    """Runs a line of a room's script."""
    argument = skip_spaces(argument)
    if not argument:  # just drop to next line for hitting CR
        return
    word, line = take_word(argument)
    runner = RoomRunner(room)
    fn = _command(ROOM_COMMANDS, word)
    if fn is None:
        runner.log(str_format("Unknown world cmd: '{}'", argument))
    else:
        fn(runner, line)
