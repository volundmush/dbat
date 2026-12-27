"""What the game tells the scripts: one function per event (a greeting, a command, something dropped ...), which fires
the triggers of every mob, object and room it concerns, in the order the game always has (PORT_HISTORY.md §8.9). The
triggers of one kind are fired by dbat.dg.dispatch, which the scripts harness also calls one at a time.

Where the game fires an event in different ways from different places, that is a parameter here (drop's to_floor),
or the parts are separate events (a mob's entry, the room's enter, the greetings), called as each place calls them."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import Direction, WearSlot
from dbat.dg import dispatch as d
from dbat.entities import Character, Object
from dbat.entities.location import Location

if TYPE_CHECKING:
    from dbat.consts import Consume
    from dbat.entities.place import Place

__all__ = [
    "act",
    "bribe",
    "cast",
    "command",
    "consume",
    "death",
    "door",
    "drop",
    "enter",
    "entry",
    "entry_remembered",
    "fight",
    "get",
    "give",
    "greet",
    "greet_remembered",
    "hit_percent",
    "leave",
    "load",
    "remove",
    "reset",
    "speech",
    "timer",
    "wear",
]


# ---- coming and going -----------------------------------------------------------------------------------------------


def leave(actor: Character, direction: Direction | None, origin: Location) -> bool:
    """actor about to leave origin that way: the mobs there, the room, then the objects lying in it, any of which
    can stop them. Leaving stops too if a trigger has moved them out of it."""
    if not d.mob_leave(actor, direction) or actor.location != origin:
        return False
    room = actor.location.place
    if room is not None and (not d.room_leave(room, actor, direction) or actor.location != origin):
        return False
    return d.object_leave(actor.location.place, actor, direction) and actor.location == origin


def entry(mob: Character) -> bool:
    """mob has come into a room: its own entry triggers, any of which can send it back."""
    return d.mob_entry(mob)


def enter(where: Location, actor: Character, direction: Direction | None) -> bool:
    """actor has come into a place (from that direction, None for none): the room's or tile's enter triggers, any of
    which can send them back."""
    room = where.place
    return room is None or d.room_enter(room, actor, direction)


def entry_remembered(mob: Character) -> None:
    """mob has come into a room: what it remembers of each one there (mremember) runs."""
    d.mob_entry_remembered(mob)


def greet(actor: Character, direction: Direction | None) -> bool:
    """actor has come into a room (from that direction, -1 for none): the mobs there greet them, and any of them can
    send them back."""
    return d.mob_greet(actor, direction)


def greet_remembered(actor: Character) -> None:
    """actor has come into a room: each mob there that remembers them acts on it."""
    d.mob_greet_remembered(actor)


def door(actor: Character, subcmd: int, direction: Direction | None) -> bool:
    """actor opening, closing, locking, unlocking or picking (subcmd) the door that way: the mobs in the room, then
    the room, any of which can stop them."""
    return d.mob_door(actor, subcmd, direction) and d.room_door(actor, subcmd, direction)


# ---- saying and doing ---------------------------------------------------------------------------------------------


def command(actor: Character, cmd: str, argument: str) -> bool:
    """actor typing a command: the room's command triggers, then the mobs', then the objects' (worn, carried, then on
    the floor), until one takes it over. Whether one did, or the actor died: either way the command is done."""
    taken = d.room_command(actor, cmd, argument)
    if not taken and not actor.is_dead():
        taken = d.mob_command(actor, cmd, argument)
    if not taken and not actor.is_dead():
        taken = d.object_command(actor, cmd, argument)
    return taken or actor.is_dead()


def speech(actor: Character, text: str) -> None:
    """actor said text: the mobs in the room, then the room."""
    d.mob_speech(actor, text)
    d.room_speech(actor, text)


def act(mob: Character, text: str, actor: Character | None, victim: Character | None, obj: Object | None,
        target: Object | None) -> None:  # fmt: skip
    """mob saw text (an act() message, ending in "\\r\\n") about actor, victim, obj and target."""
    d.mob_act(mob, text, actor, victim, obj, target)


def cast(caster: Character, victim: Character | None, obj: Object | None, spellnum: int) -> bool:
    """caster casting spellnum at victim or obj: the room, the object, then the victim, any of which can stop it, as
    can the caster dying or the object being purged."""
    g = caster.world
    obj_id = obj.id if obj is not None else 0

    def gone() -> bool:
        return caster.is_dead() or (obj is not None and g.object_by_id(obj_id) is None)

    if not d.room_cast(caster, victim, obj, spellnum) or gone():
        return False
    if not d.object_cast(caster, obj, spellnum):
        return False
    return d.mob_cast(caster, victim, spellnum) and not gone()


# ---- fighting -----------------------------------------------------------------------------------------------------


def fight(mob: Character) -> None:
    """A round of mob's fight."""
    d.mob_fight(mob)


def hit_percent(mob: Character) -> None:
    """mob has been hurt: its triggers for its health falling to a percentage."""
    d.mob_hit_percent(mob)


def death(mob: Character, killer: Character | None) -> bool:
    """mob is dying: whether its death cry is still to come (none of its triggers returned 0)."""
    return d.mob_death(mob, killer)


# ---- things -------------------------------------------------------------------------------------------------------


def load(thing: Character | Object) -> bool:
    """thing (a mob or an object) has just been made: its load triggers. False if they purged the object."""
    if isinstance(thing, Character):
        d.mob_load(thing)
        return True
    return d.object_load(thing)


def get(obj: Object, actor: Character) -> bool:
    """actor picking obj up: its get triggers, which can stop them."""
    return d.object_get(obj, actor)


def drop(obj: Object, actor: Character, to_floor: bool) -> bool:
    """actor letting go of obj: its drop triggers, then, if it is going to the floor (dropped, not put, junked or
    donated), the room's. Either can stop it."""
    if not d.object_drop(obj, actor):
        return False
    return not to_floor or d.room_drop(obj, actor)


def give(obj: Object, giver: Character, receiver: Character) -> bool:
    """giver handing obj to receiver: its give triggers, then the receiver's receive triggers. Either can stop it."""
    return d.object_give(obj, giver, receiver) and d.mob_receive(receiver, giver, obj)


def bribe(mob: Character, actor: Character, amount: int) -> None:
    """actor gave mob amount gold."""
    d.mob_bribe(mob, actor, amount)


def wear(obj: Object, actor: Character, where: WearSlot) -> bool:
    """actor putting obj on: its wear triggers, which can stop them."""
    return d.object_wear(obj, actor, where)


def remove(obj: Object, actor: Character) -> bool:
    """actor taking obj off: its remove triggers, which can stop them."""
    return d.object_remove(obj, actor)


def consume(obj: Object, actor: Character, how: Consume) -> bool:
    """actor eating, drinking or quaffing obj: its consume triggers, which can stop them."""
    return d.object_consume(obj, actor, how)


def timer(obj: Object) -> None:
    """obj's timer has run out."""
    d.object_timer(obj)


def reset(room: Place) -> None:
    """room's (or tile's) zone has reset, or the Structure or Vehicle the tile is part of has been made."""
    d.room_reset(room)
