"""A command's arguments, checked, as libs/dbat/src/util/cmdargs.cpp: each finder returns what it found, or a Rejected
holding the message that tells the player why not.

    vict = find_char(g, ch, t, find_flag.char_room, "Consider killing who?\\r\\n")
    if reject(vict, g, ch):
        return
    ... vict ...

The word is a search_target, as the game's finders take it, since they may strip a "2." off its front."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeIs

from dbat.entities.accessors import char_get_in_room, char_get_inventory, obj_get_contains
from dbat.entities.character_utils import send_to_char
from dbat.entities.room_utils import room_contents_slot
from dbat.registry import id_list
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, get_player_vis

if TYPE_CHECKING:
    from dbat.consts import FindFlag
    from dbat.entities import Character, Object
    from dbat.structs import GameWorld
    from dbat.systems.search import search_target

__all__ = ["Rejected", "find_carried", "find_char", "find_in_room", "find_inside", "find_player", "reject"]


@dataclass(frozen=True, slots=True)
class Rejected:
    """What to tell the player instead of what they asked for."""

    why: str


def reject(p: object, g: GameWorld, ch: Character) -> TypeIs[Rejected]:
    """Sends ch the message, as it is, and returns True if p is one; returns False, saying nothing, if p is a value.
    (p comes first, unlike the C++'s reject(g, ch, p), since a type check can only narrow its first argument.)"""
    if not isinstance(p, Rejected):
        return False
    send_to_char(g, ch, p.why)
    return True


def _found[T](it: T | None, why: str) -> T | Rejected:
    return Rejected(why) if it is None else it


def find_carried(g: GameWorld, ch: Character, word: search_target, why: str) -> Object | Rejected:
    """Something ch carries."""
    return _found(get_obj_in_list_vis(g, ch, word, char_get_inventory(ch)), why)


def find_in_room(g: GameWorld, ch: Character, word: search_target, why: str) -> Object | Rejected:
    """Something ch sees in the room."""
    return _found(get_obj_in_list_vis(g, ch, word, room_contents_slot(g, char_get_in_room(ch)) or id_list()), why)


def find_inside(g: GameWorld, ch: Character, word: search_target, container: Object, why: str) -> Object | Rejected:
    """Something ch sees inside the container."""
    return _found(get_obj_in_list_vis(g, ch, word, obj_get_contains(container)), why)


def find_char(g: GameWorld, ch: Character, word: search_target, where: FindFlag, why: str) -> Character | Rejected:
    """Someone ch can see, where find_flag.char_room or find_flag.char_world says."""
    return _found(get_char_vis(g, ch, word, where), why)


def find_player(g: GameWorld, ch: Character, word: search_target, where: FindFlag, why: str) -> Character | Rejected:
    """A player ch can see, where find_flag.char_room or find_flag.char_world says."""
    return _found(get_player_vis(g, ch, word, where), why)
