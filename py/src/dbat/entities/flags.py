"""Flags on the game's entities, through one trio (PYTHON_PORT.md §8.5): has_flag(), set_flag() and toggle_flag().

    has_flag(ch, AffFlag.BLIND)
    set_flag(ch, AffFlag.BLIND)            # set_flag(ch, AffFlag.BLIND, False) clears it
    toggle_flag(obj, ExtraFlag.GLOW)       # and gives whether it's set now

The flag's family and the entity's type pick the field: AffFlag is a character's affects or an object's, PlayerFlag
and PrefFlag a player's (an NPC has none), and so on. set_flag() and toggle_flag() are the one place an entity's
flags change, where an event can hook in. A missing entity (None, as room_of() gives for no room) has no flags, and
setting one on it does nothing.
"""

from __future__ import annotations

from typing import Any, Protocol

from dbat.consts import (
    AdminFlag,
    AffFlag,
    ContainerFlag,
    ExitFlag,
    ExtraFlag,
    MobFlag,
    PlayerFlag,
    PrefFlag,
    RoomFlag,
    WearFlag,
    ZoneFlag,
)
from dbat.entities import Character, MobPrototype, MobTemplate, Object, ObjectPrototype, ObjectTemplate, Room, Zone
from dbat.flags import GameFlag
from dbat.structs import room_direction_data

__all__ = ["Entity", "has_flag", "set_flag", "toggle_flag"]

type Entity = MobTemplate | ObjectTemplate | Room | room_direction_data | Zone


class _Field(Protocol):
    def has(self, e: Any, flag: Any, /) -> bool: ...
    def set(self, e: Any, flag: Any, on: bool, /) -> None: ...
    def toggle(self, e: Any, flag: Any, /) -> bool: ...


class _Attr:
    """A flags field the entity holds itself."""

    def __init__(self, name: str) -> None:
        self.name = name

    def has(self, e: Any, flag: GameFlag) -> bool:
        return flag in getattr(e, self.name)

    def set(self, e: Any, flag: GameFlag, on: bool) -> None:
        setattr(e, self.name, getattr(e, self.name).with_flag(flag, on))

    def toggle(self, e: Any, flag: GameFlag) -> bool:
        setattr(e, self.name, getattr(e, self.name) ^ flag)
        return flag in getattr(e, self.name)


class _PlayerFlags:
    """A player's flags; an NPC has none (and nothing is logged)."""

    def has(self, ch: Character, flag: PlayerFlag) -> bool:
        return ch.player_specials is not None and flag in ch.player_specials.player_flags

    def set(self, ch: Character, flag: PlayerFlag, on: bool) -> None:
        if ch.player_specials is not None:
            ch.player_specials.player_flags = ch.player_specials.player_flags.with_flag(flag, on)

    def toggle(self, ch: Character, flag: PlayerFlag) -> bool:
        if ch.player_specials is None:
            return False
        ch.player_specials.player_flags ^= flag
        return flag in ch.player_specials.player_flags


class _Prefs:
    """A player's preferences; asking an NPC's logs it (once a call), reads none and loses what's written."""

    def has(self, ch: Character, flag: PrefFlag) -> bool:
        ps = _ps(ch, "pref")
        return ps is not None and flag in ps.pref

    def set(self, ch: Character, flag: PrefFlag, on: bool) -> None:
        ps = _ps(ch, "pref")
        if ps is not None:
            ps.pref = ps.pref.with_flag(flag, on)

    def toggle(self, ch: Character, flag: PrefFlag) -> bool:
        ps = _ps(ch, "pref")
        pref = (ps.pref if ps is not None else PrefFlag(0)) ^ flag
        if ps is not None:
            ps.pref = pref
        return flag in pref  # an NPC's toggles on a blank: set


class _MobFlags:
    """An NPC's mob flags; a player has none, but setting ISNPC on one writes player_flags' bit of that number (quirk:
    they were one bit of act once; nothing sets it on a player today)."""

    def has(self, ch: MobTemplate, flag: MobFlag) -> bool:
        from dbat.entities.character_utils import char_is_npc

        return char_is_npc(ch) and flag in ch.mob_flags

    def set(self, ch: MobTemplate, flag: MobFlag, on: bool) -> None:
        from dbat.entities.character_utils import char_is_npc

        if char_is_npc(ch):
            ch.mob_flags = ch.mob_flags.with_flag(flag, on)
        elif flag is MobFlag.ISNPC and isinstance(ch, Character) and ch.player_specials is not None:
            ch.player_specials.player_flags = ch.player_specials.player_flags.with_bit(MobFlag.ISNPC.bit, on)

    def toggle(self, ch: Character, flag: MobFlag) -> bool:
        self.set(ch, flag, not self.has(ch, flag))
        return self.has(ch, flag)


class _ContainerFlags:
    """A container's flags, kept in its value array."""

    def has(self, obj: ObjectTemplate, flag: ContainerFlag) -> bool:
        from dbat.entities.object_utils import obj_container_flags

        return flag in obj_container_flags(obj)

    def set(self, obj: ObjectTemplate, flag: ContainerFlag, on: bool) -> None:
        from dbat.entities.object_utils import obj_container_flags
        from dbat.entities.relocate import obj_set_container_flags

        obj_set_container_flags(obj, obj_container_flags(obj).with_flag(flag, on))

    def toggle(self, obj: ObjectTemplate, flag: ContainerFlag) -> bool:
        from dbat.entities.object_utils import obj_container_flags
        from dbat.entities.relocate import obj_set_container_flags

        flags = obj_container_flags(obj) ^ flag
        obj_set_container_flags(obj, flags)
        return flag in flags


def _ps(ch: Character, field: str) -> Any:
    from dbat.entities.accessors import ps_or_log

    return ps_or_log(ch, field)


_FIELDS: dict[tuple[type, type[GameFlag]], _Field] = {
    (Character, AffFlag): _Attr("affected_by"),
    (Character, AdminFlag): _Attr("admflags"),
    (Character, PlayerFlag): _PlayerFlags(),
    (Character, PrefFlag): _Prefs(),
    (Character, MobFlag): _MobFlags(),
    # a mob prototype has a mob's affects and flags (template fields)
    (MobPrototype, AffFlag): _Attr("affected_by"),
    (MobPrototype, MobFlag): _MobFlags(),
    (Object, AffFlag): _Attr("bitvector"),
    (Object, ExtraFlag): _Attr("extra_flags"),
    (Object, WearFlag): _Attr("wear_flags"),
    (Object, ContainerFlag): _ContainerFlags(),
    # a prototype has an object's flags (they're template fields)
    (ObjectPrototype, AffFlag): _Attr("bitvector"),
    (ObjectPrototype, ExtraFlag): _Attr("extra_flags"),
    (ObjectPrototype, WearFlag): _Attr("wear_flags"),
    (ObjectPrototype, ContainerFlag): _ContainerFlags(),
    (Room, RoomFlag): _Attr("room_flags"),
    (room_direction_data, ExitFlag): _Attr("exit_info"),
    (Zone, ZoneFlag): _Attr("zone_flags"),
}


def _field(e: Entity, flag: GameFlag) -> _Field:
    found = _FIELDS.get((type(e), type(flag)))
    if found is None:
        raise TypeError(f"a {type(e).__name__} has no {type(flag).__name__}")
    return found


def has_flag(e: Entity | None, flag: GameFlag) -> bool:
    """Whether e has the flag (a missing entity has none)."""
    return e is not None and _field(e, flag).has(e, flag)


def set_flag(e: Entity | None, flag: GameFlag, on: bool = True) -> None:
    """Sets the flag on e, or clears it (on=False); nothing for a missing entity."""
    if e is not None:
        _field(e, flag).set(e, flag, on)


def toggle_flag(e: Entity | None, flag: GameFlag) -> bool:
    """Turns the flag over on e: whether it's set now (False for a missing entity)."""
    return e is not None and _field(e, flag).toggle(e, flag)
