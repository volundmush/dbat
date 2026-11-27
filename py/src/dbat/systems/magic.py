"""The spells' routines, as libs/dbat/src/systems/magic.cpp: so far as far as each returns when it has nothing to work
on, which is all a script's targetless dg_cast reaches. Their effects are P5."""

from __future__ import annotations

from dbat.structs import GameWorld, char_data, obj_data

__all__ = [
    "mag_affects",
    "mag_affectsv",
    "mag_alter_objs",
    "mag_areas",
    "mag_creations",
    "mag_damage",
    "mag_groups",
    "mag_masses",
    "mag_points",
    "mag_unaffects",
]


def _p5(what: str) -> NotImplementedError:
    return NotImplementedError(f"a spell's {what} ({what}()): P5")


def mag_damage(level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> int:
    return 0


def mag_affects(g: GameWorld, level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> None:
    if victim is None or ch is None:
        return
    raise _p5("mag_affects")


def mag_affectsv(g: GameWorld, level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> None:
    if victim is None or ch is None:
        return
    raise _p5("mag_affectsv")


def mag_unaffects(g: GameWorld, level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> None:
    if victim is None:
        return
    raise _p5("mag_unaffects")


def mag_points(g: GameWorld, level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> None:
    if victim is None:
        return
    raise _p5("mag_points")


def mag_alter_objs(g: GameWorld, level: int, ch: char_data | None, obj: obj_data | None, spellnum: int) -> None:
    if obj is None:
        return
    raise _p5("mag_alter_objs")


def mag_groups(g: GameWorld, level: int, ch: char_data | None, spellnum: int) -> None:
    if ch is None:
        return
    raise _p5("mag_groups")


def mag_masses(g: GameWorld, level: int, ch: char_data | None, spellnum: int) -> None:
    raise _p5("mag_masses")


def mag_areas(g: GameWorld, level: int, ch: char_data | None, spellnum: int) -> None:
    if ch is None:
        return
    raise _p5("mag_areas")


def mag_creations(g: GameWorld, level: int, ch: char_data | None, spellnum: int) -> None:
    if ch is None:
        return
    raise _p5("mag_creations")
