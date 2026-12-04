"""Registering entities by id, and handing out ids, as libs/dbat/src/dg/dg_lookup.cpp. (Finding things by UID and by
name, which needs the entities, is dbat.dg.uids.)"""

from __future__ import annotations

from dbat.consts import MOB_ID_BASE, MOB_ID_MAX, OBJ_ID_BASE, OBJ_ID_MAX
from dbat.entities import Character, Object
from dbat.structs import GameWorld
from dbat.util.log import mud_log

__all__ = [
    "log_id_stats",
    "new_mob_id",
    "new_object_id",
    "register_character",
    "register_object",
    "unregister_character",
    "unregister_object",
]


def register_character(ch: Character) -> None:
    """Never keep two entities under one id: the newcomer replaces the other, which can no longer be found."""
    g = ch.world
    id_ = ch.id
    if g.characters.add(id_, ch):
        return
    if g.characters.find(id_) is ch:
        return
    mud_log("SYSERR: char_register: uid {:d} already maps to another character; replacing it with this character.", id_)
    other = g.characters.find(id_)
    assert other is not None
    g.characters.remove(id_, other)
    g.characters.add(id_, ch)


def unregister_character(ch: Character) -> None:
    g = ch.world
    g.characters.remove(ch.id, ch)


def register_object(obj: Object) -> None:
    """Never keep two entities under one id: the newcomer replaces the other, which can no longer be found."""
    g = obj.world
    id_ = obj.id
    if g.objects.add(id_, obj):
        return
    if g.objects.find(id_) is obj:
        return
    mud_log("SYSERR: obj_register: uid {:d} already maps to another object; replacing it with this object.", id_)
    other = g.objects.find(id_)
    assert other is not None
    g.objects.remove(id_, other)
    g.objects.add(id_, obj)


def unregister_object(obj: Object) -> None:
    g = obj.world
    g.objects.remove(obj.id, obj)


def _next_uid(g: GameWorld, counter: str, base: int, max_: int, what: str) -> int:
    """UID allocation. Each range is large enough to last years, but if one is ever exhausted we wrap and skip UIDs
    that are still in use rather than spilling into the next entity type's range. (counter names the GameWorld field
    the C++ takes the address of.)"""
    warned = "warned_mob_lookup" if base == MOB_ID_BASE else "warned_obj_lookup"
    if not getattr(g, warned) and getattr(g, counter) - base >= (max_ - base) // 10 * 9:
        mud_log("SYSERR: {} UIDs are 90% used (next {:d} of {:d}..{:d}).", what, getattr(g, counter), base, max_)
        setattr(g, warned, True)

    for _ in range(max_ - base + 1):
        if getattr(g, counter) < base or getattr(g, counter) > max_:
            mud_log("SYSERR: {} UID range exhausted; wrapping to {:d} and reusing free UIDs.", what, base)
            setattr(g, counter, base)
        uid = getattr(g, counter)
        setattr(g, counter, uid + 1)
        if g.characters.find(uid) is None and g.objects.find(uid) is None:
            return uid

    mud_log("SYSERR: no free {} UIDs left!", what)
    return base


def new_mob_id(g: GameWorld) -> int:
    return _next_uid(g, "max_mob_id", MOB_ID_BASE, MOB_ID_MAX, "mob")


def new_object_id(g: GameWorld) -> int:
    return _next_uid(g, "max_obj_id", OBJ_ID_BASE, OBJ_ID_MAX, "object")


def contains_nocase(cs: str, ct: str) -> bool:
    """Whether ct is in cs, ignoring case. quirk: after a partial match the search goes on from where it failed, not
    from the next character."""
    from dbat.dg.dispatch import find_nocase

    return find_nocase(cs, ct) != -1


def log_id_stats(g: GameWorld) -> None:
    mud_log("DG UIDs: next mob {:d} ({:.4f}% used), next obj {:d} ({:.4f}% used), lookup entries {:d}", g.max_mob_id,
            100.0 * (g.max_mob_id - MOB_ID_BASE) / (float(MOB_ID_MAX) - MOB_ID_BASE), g.max_obj_id,
            100.0 * (g.max_obj_id - OBJ_ID_BASE) / (float(OBJ_ID_MAX) - OBJ_ID_BASE),
            len(g.characters) + len(g.objects))  # fmt: skip
