"""What a reset puts back in a room: its mobs, with what they carry and wear, its objects, with what is in them, and
its doors. A room holds its own (Room.resets), so they go wherever the room does; its zone says when they run
(systems/zone_reset.py).

An entry that loads something holds what follows from it in `then`, done only if the thing was loaded: a mob's are the
objects it wears and carries, an object's what is put in it, and either can bring another mob or object into the room
(a mother and her hatchlings) or be given a trigger or a variable. In a room's own list, a trigger or a variable is the
room's."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

from dbat.consts import Direction, WearSlot
from dbat.vnum import mob_vnum, obj_vnum, trig_vnum

if TYPE_CHECKING:
    from dbat.entities.place import Place
    from dbat.structs import GameWorld

__all__ = [
    "AttachTrigger",
    "DoorState",
    "GiveObject",
    "LoadMob",
    "LoadObject",
    "Loads",
    "PutObject",
    "RemoveObject",
    "Reset",
    "SetDoor",
    "SetVariable",
    "WearObject",
    "each_reset",
    "missing_from",
    "remove_resets",
]


class DoorState(Enum):
    OPEN = 0
    CLOSED = 1
    LOCKED = 2


def _none() -> list[Reset]:
    return []


@dataclass(slots=True)
class LoadMob:
    """A mob into the room."""

    mob: mob_vnum
    limit: int = 1  # not loaded while the game has this many of it
    room_limit: int = 0  # nor while this many that were loaded here are alive, wherever they are (0: any number)
    miss: int = 0  # the percentage chance that it isn't loaded
    then: list[Reset] = field(default_factory=_none)


@dataclass(slots=True)
class LoadObject:
    """An object onto the room's floor."""

    obj: obj_vnum
    limit: int = 1
    room_limit: int = 0  # not loaded while this many of it lie here (0: any number)
    miss: int = 0
    then: list[Reset] = field(default_factory=_none)


@dataclass(slots=True)
class GiveObject:
    """An object carried by the mob this follows."""

    obj: obj_vnum
    limit: int = 1
    miss: int = 0
    then: list[Reset] = field(default_factory=_none)


@dataclass(slots=True)
class WearObject:
    """An object worn by the mob this follows (carried, if its wear trigger says no)."""

    obj: obj_vnum
    slot: WearSlot
    limit: int = 1
    miss: int = 0
    then: list[Reset] = field(default_factory=_none)


@dataclass(slots=True)
class PutObject:
    """An object put in the one this follows."""

    obj: obj_vnum
    limit: int = 1
    miss: int = 0
    then: list[Reset] = field(default_factory=_none)


@dataclass(slots=True)
class RemoveObject:
    """One object of this kind taken from the room's floor."""

    obj: obj_vnum


@dataclass(slots=True)
class SetDoor:
    way: Direction
    state: DoorState


@dataclass(slots=True)
class AttachTrigger:
    """A trigger for what this follows, or for the room."""

    trigger: trig_vnum


@dataclass(slots=True)
class SetVariable:
    """A global variable for the scripts of what this follows, or of the room."""

    name: str
    value: str
    context: int = 0


type Loads = LoadMob | LoadObject | GiveObject | WearObject | PutObject
type Reset = Loads | RemoveObject | SetDoor | AttachTrigger | SetVariable


def each_reset(resets: Iterable[Reset], parent: Loads | None = None) -> Iterator[tuple[Reset, Loads | None]]:
    """Every entry, in the order they run, with the one it follows from (None in a room's own list)."""
    for reset in resets:
        yield reset, parent
        if isinstance(reset, LoadMob | LoadObject | GiveObject | WearObject | PutObject):
            yield from each_reset(reset.then, reset)


def remove_resets(resets: list[Reset], gone: Callable[[Reset], bool]) -> bool:
    """Takes out every entry gone() says yes to, with all that follows from it; whether there was any."""
    kept = [reset for reset in resets if not gone(reset)]
    found = len(kept) != len(resets)
    resets[:] = kept
    for reset in kept:
        if isinstance(reset, LoadMob | LoadObject | GiveObject | WearObject | PutObject):
            found = remove_resets(reset.then, gone) or found
    return found


def missing_from(g: GameWorld, resets: list[Reset], room: Place | None = None) -> list[str]:
    """What a room's or a tile's resets need that doesn't exist: a reset passes over those entries. (A door only with
    the room: a prototype's tile has none until one is made.)"""
    out: list[str] = []
    for r, _ in each_reset(resets):
        match r:
            case LoadMob() if g.mob_proto(r.mob) is None:
                out.append(f"there is no mob #{r.mob}")
            case LoadObject() | GiveObject() | WearObject() | PutObject() | RemoveObject() if (
                g.obj_proto(r.obj) is None
            ):
                out.append(f"there is no object #{r.obj}")
            case SetDoor() if room is not None and room.exit(r.way) is None:
                out.append(f"there is no door {r.way.label}")
            case AttachTrigger() if g.trigger_prototypes.find(r.trigger) is None:
                out.append(f"there is no trigger #{r.trigger}")
            case _:
                pass
    return out
