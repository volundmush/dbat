"""Affects, as libs/dbat/src/entities/affect.cpp: what a character's spells, skills and equipment add to it."""

from __future__ import annotations

from dbat.consts import (
    APPLY_ALL_STATS,
    APPLY_FEAT,
    APPLY_SKILL,
    NUM_FEATS_DEFINED,
    SKILL_TABLE_SIZE,
    AffFlag,
)
from dbat.structs import affected_type

__all__ = ["affect_checked_specific", "affect_is_loadable"]


def affect_checked_specific(location: int, specific: int) -> int:
    """An affect's specific (the skill or feat it changes), or 0 where its location takes none or it's out of
    range."""
    if location == APPLY_SKILL and 0 <= specific < SKILL_TABLE_SIZE:
        return specific
    if location == APPLY_FEAT and 0 <= specific < NUM_FEATS_DEFINED:
        return specific
    return 0


def affect_is_loadable(af: affected_type) -> bool:
    """Whether a saved affect is one that can be: a skill or spell there is, an affect bit there is, a location there
    is, and a modifier too small to overflow a stat."""
    max_loaded_modifier = 100000000  # far past any real one, and too small to overflow a stat
    return (
        af.type is not None
        and af.bitvector.bit < AffFlag.count()
        and 0 <= af.location <= APPLY_ALL_STATS
        and abs(af.modifier) <= max_loaded_modifier
    )
