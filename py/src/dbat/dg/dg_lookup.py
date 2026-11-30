"""Finding entities by id, and handing out ids, as libs/dbat/src/dg/dg_lookup.cpp: so far what loading uses."""

from __future__ import annotations

from dbat.consts import MOB_ID_BASE, MOB_ID_MAX, OBJ_ID_BASE, OBJ_ID_MAX
from dbat.entities import Character, Object
from dbat.entities.accessors import char_by_id, obj_by_id
from dbat.structs import GameWorld
from dbat.util.log import mud_log

__all__ = [
    "char_register",
    "char_unregister",
    "dg_log_uid_stats",
    "dg_new_mob_uid",
    "dg_new_obj_uid",
    "obj_by_id",
    "obj_register",
    "obj_unregister",
]


def char_register(g: GameWorld, ch: Character) -> None:
    """Never keep two entities under one id: the newcomer replaces the other, which can no longer be found."""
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


def char_unregister(g: GameWorld, ch: Character) -> None:
    g.characters.remove(ch.id, ch)


def obj_register(g: GameWorld, obj: Object) -> None:
    """Never keep two entities under one id: the newcomer replaces the other, which can no longer be found."""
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


def obj_unregister(g: GameWorld, obj: Object) -> None:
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
        if char_by_id(g, uid) is None and obj_by_id(g, uid) is None:
            return uid

    mud_log("SYSERR: no free {} UIDs left!", what)
    return base


def dg_new_mob_uid(g: GameWorld) -> int:
    return _next_uid(g, "max_mob_id", MOB_ID_BASE, MOB_ID_MAX, "mob")


def dg_new_obj_uid(g: GameWorld) -> int:
    return _next_uid(g, "max_obj_id", OBJ_ID_BASE, OBJ_ID_MAX, "object")


def str_str(cs: str, ct: str) -> bool:
    """Whether ct is in cs, ignoring case. quirk: after a partial match the search goes on from where it failed, not
    from the next character."""
    from dbat.dg.dg_triggers import find_nocase

    return find_nocase(cs, ct) != -1


def dg_log_uid_stats(g: GameWorld) -> None:
    mud_log("DG UIDs: next mob {:d} ({:.4f}% used), next obj {:d} ({:.4f}% used), lookup entries {:d}", g.max_mob_id,
            100.0 * (g.max_mob_id - MOB_ID_BASE) / (float(MOB_ID_MAX) - MOB_ID_BASE), g.max_obj_id,
            100.0 * (g.max_obj_id - OBJ_ID_BASE) / (float(OBJ_ID_MAX) - OBJ_ID_BASE),
            len(g.characters) + len(g.objects))  # fmt: skip
