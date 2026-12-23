"""The reset commands of the old zone files, and what they mean as a room's resets (entities/resets.py).

A command is a letter and up to five numbers: M (a mob into a room), O (an object), G and E (carried and worn by the
last mob), P (put in an object), D (a door), R (an object removed), T and V (a trigger and a variable, for the last mob
or object, or a room). One with its if-flag set ran only if those before it had loaded something: it follows from them,
and is held by what it follows from. The exact rules, and what was found to depend on them, are in to_resets()."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from dbat.consts import NO_ARG, Direction, ScriptType, WearSlot
from dbat.entities.resets import (
    AttachTrigger,
    DoorState,
    GiveObject,
    LoadMob,
    LoadObject,
    Loads,
    PutObject,
    RemoveObject,
    Reset,
    SetDoor,
    SetVariable,
    WearObject,
)
from dbat.entities.room import Room
from dbat.entities.zone import Zone
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum

__all__ = ["ResetCommand", "give_commands", "resets_as_commands", "to_commands", "to_resets"]


@dataclass(slots=True, eq=False)
class ResetCommand:
    command: str = "\0"  # the letter: "M", "O"... (a NUL until set)
    if_flag: bool = False
    arg1: int = 0
    arg2: int = 0
    arg3: int = 0
    arg4: int = 0
    arg5: int = 0
    line: int = 0
    sarg1: str = ""
    sarg2: str = ""


_NOT_IN_USE = "N*"  # a new command that was never filled in, and one that was cancelled


def to_resets(commands: Iterable[ResetCommand],
              problem: Callable[[ResetCommand, str], None]) -> dict[room_vnum, list[Reset]]:  # fmt: skip
    """The resets these commands make for each room, the rooms in the order they first come up. A command that could
    never have worked is left out, and problem() told so.

    An M or O without its if-flag starts a new chain in its room; one with it follows from the mob or object its chain
    began with. G and E go to the chain's last mob, P into the chain's last object of the kind it names
    (its first object, if there's none: the C++ looked for one anywhere in the game), and T and V to
    the last mob or object. D, R, and T and V for a room, always ran, so they are entries of the room's own; without
    the if-flag they end the chain."""
    rooms: dict[room_vnum, list[Reset]] = {}
    head: LoadMob | LoadObject | None = None  # what the chain began with
    head_room: room_vnum | None = None
    mob: LoadMob | None = None  # its last mob
    objs: list[LoadObject | GiveObject | WearObject | PutObject] = []  # its objects

    for c in commands:
        if c.command in _NOT_IN_USE:
            continue
        entry: Reset
        holder: list[Reset] | None
        match c.command:
            case "M" | "O":
                if c.arg3 == NO_ARG:
                    problem(c, "left out: it loads into no room")
                    continue
                room = room_vnum(c.arg3)
                new = (LoadMob(mob_vnum(c.arg1), c.arg2, c.arg4, c.arg5) if c.command == "M"
                       else LoadObject(obj_vnum(c.arg1), c.arg2, c.arg4, c.arg5))  # fmt: skip
                if c.if_flag and head is not None and room == head_room:
                    head.then.append(new)
                else:
                    rooms.setdefault(room, []).append(new)
                    head, head_room, mob = new, room, None
                    objs.clear()
                if isinstance(new, LoadMob):
                    mob = new
                else:
                    objs.append(new)
                continue
            case "G" | "E":
                slot = WearSlot.by_id(c.arg3)
                if mob is None:
                    problem(c, "left out: no mob is loaded before it")
                    continue
                if c.command == "G":
                    carried = GiveObject(obj_vnum(c.arg1), c.arg2, c.arg5)
                elif slot is not None:
                    carried = WearObject(obj_vnum(c.arg1), slot, c.arg2, c.arg5)
                else:
                    problem(c, f"left out: there is no place {c.arg3} to wear it")
                    continue
                mob.then.append(carried)
                objs.append(carried)
                continue
            case "P":
                container = next((o for o in reversed(objs) if o.obj.value == c.arg3), None)
                if container is None:
                    if not objs:
                        problem(c, f"left out: its container (object {c.arg3}) isn't loaded before it")
                        continue
                    container = objs[0]
                    problem(c, f"goes in object {container.obj}: object {c.arg3} isn't loaded before it")
                put = PutObject(obj_vnum(c.arg1), c.arg2, c.arg5)
                container.then.append(put)
                objs.append(put)
                continue
            case "D":
                way = Direction.by_id(c.arg2)
                if way is None or c.arg3 not in DoorState:
                    problem(c, "left out: there is no such direction or state of a door")
                    continue
                entry, holder = SetDoor(way, DoorState(c.arg3)), rooms.setdefault(room_vnum(c.arg1), [])
            case "R":
                entry, holder = RemoveObject(obj_vnum(c.arg2)), rooms.setdefault(room_vnum(c.arg1), [])
            case "T" | "V":
                entry = (AttachTrigger(trig_vnum(c.arg2)) if c.command == "T"
                         else SetVariable(c.sarg1, c.sarg2, c.arg2))  # fmt: skip
                if c.arg1 == ScriptType.MOB.id:
                    holder = mob.then if mob is not None else None
                elif c.arg1 == ScriptType.OBJECT.id:
                    holder = objs[-1].then if objs else None
                else:
                    holder = rooms.setdefault(room_vnum(c.arg3), []) if c.arg1 == ScriptType.ROOM.id else None
                if holder is None:
                    problem(c, "left out: nothing it could be for is loaded before it")
                    continue
                if c.arg1 != ScriptType.ROOM.id:
                    holder.append(entry)
                    continue
            case _:
                problem(c, "left out: there is no such command")
                continue
        holder.append(entry)
        if not c.if_flag:
            head = head_room = mob = None
            objs.clear()
    return rooms


def to_commands(room: Room) -> list[ResetCommand]:
    """The room's resets as the old commands: to_resets() makes the same resets of them again."""
    return list(_commands(room.number.value, room.resets, None))


def resets_as_commands(resets: list[Reset]) -> list[ResetCommand]:
    """An Area tile's resets as the old commands, for showing them (a tile has no number: -1)."""
    return list(_commands(-1, resets, None))


def _commands(room: int, resets: list[Reset], parent: Loads | None) -> Iterator[ResetCommand]:
    flag = parent is not None
    if isinstance(parent, LoadMob):
        owner = ScriptType.MOB
    elif parent is not None:
        owner = ScriptType.OBJECT
    else:
        owner = ScriptType.ROOM
    for r in resets:
        match r:
            case LoadMob():
                yield ResetCommand("M", flag, r.mob.value, r.limit, room, r.room_limit, r.miss)
            case LoadObject():
                yield ResetCommand("O", flag, r.obj.value, r.limit, room, r.room_limit, r.miss)
            case GiveObject():
                yield ResetCommand("G", flag, r.obj.value, r.limit, -1, -1, r.miss)
            case WearObject():
                yield ResetCommand("E", flag, r.obj.value, r.limit, r.slot.id, -1, r.miss)
            case PutObject():
                assert parent is not None and not isinstance(parent, LoadMob)
                yield ResetCommand("P", flag, r.obj.value, r.limit, parent.obj.value, -1, r.miss)
            case RemoveObject():
                yield ResetCommand("R", flag, room, r.obj.value, -1)
            case SetDoor():
                yield ResetCommand("D", flag, room, r.way.id, r.state.value)
            case AttachTrigger():
                yield ResetCommand("T", flag, owner.id, r.trigger.value, room)
            case SetVariable():
                yield ResetCommand("V", flag, owner.id, r.context, room, sarg1=r.name, sarg2=r.value)
        if isinstance(r, LoadMob | LoadObject | GiveObject | WearObject | PutObject):
            yield from _commands(room, r.then, r)


def give_commands(zone: Zone, commands: list[ResetCommand], problem: Callable[[str], object]) -> None:
    """These commands of the zone's file added, as resets, to the rooms they name; problem() is told of each that can't
    be."""
    where = f"SYSERR: zone #{zone.number}'s resets"

    def told(c: ResetCommand, why: str) -> None:
        problem(f"{where}: line {c.line}, '{c.command}' {why}")

    made = to_resets(commands, told)
    for vnum, resets in made.items():
        room = zone.world.room(vnum)
        if room is None:
            problem(f"{where}: there is no room #{vnum}")
        else:
            room.resets += resets
