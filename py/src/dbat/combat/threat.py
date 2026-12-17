"""Whether a foe can threaten someone: hurt them back, now. A fight with one who can't teaches nothing (combat
lessons, PORT_HISTORY.md §8.20).

The rules are those by which a fighting mob loses its round (combat/mob_ai.py: mob_acts, _meets_flier, _gets_up),
without their dice: what keeps a foe from fighting at all, and what keeps it from reaching who it fights."""

from __future__ import annotations

from dbat.consts import AffFlag, MobFlag, Position
from dbat.entities import Character
from dbat.entities.flags import has_flag

__all__ = ["can_reach", "can_threaten", "disabled"]


def disabled(foe: Character) -> bool:
    """Whether foe can't fight back at all: out cold, asleep, off its feet, or held still."""
    if foe.position <= Position.SITTING:  # stunned or worse, asleep (yoikominminken too), resting, or tripped
        return True
    if has_flag(foe, AffFlag.KNOCKED) or has_flag(foe, AffFlag.SLEEP) or has_flag(foe, AffFlag.PARA):
        return True
    # stone and silk stop a schooled fighter's blows; a beast still bites
    return foe.is_humanoid() and (has_flag(foe, AffFlag.PARALYZE) or has_flag(foe, AffFlag.ENSNARED))


def can_reach(foe: Character, target: Character) -> bool:
    """Whether foe can get at target: a player always can; a mob flies up to a flier, if it flies already, or if it
    is a humanoid above level 10 (one that will take to the air); a beast on the ground can't."""
    if not foe.is_npc() or not has_flag(target, AffFlag.FLYING) or has_flag(foe, AffFlag.FLYING):
        return True
    return foe.is_humanoid() and foe.total_level() > 10


def can_threaten(foe: Character, target: Character) -> bool:
    """Whether foe, fighting target, could hurt target now."""
    if foe.location != target.location:
        return False
    if foe.is_npc() and has_flag(foe, MobFlag.DUMMY):
        return False
    return not disabled(foe) and can_reach(foe, target)
