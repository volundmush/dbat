"""Affects, as libs/dbat/src/entities/affect.cpp: what a character's spells, skills and equipment add to it."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import (
    NUM_FEATS_DEFINED,
    SKILL_TABLE_SIZE,
    AffFlag,
    Apply,
)
from dbat.skills import Ability

__all__ = ["Affect", "affect_checked_specific", "affect_is_loadable"]


@dataclass(slots=True, eq=False)
class Affect:
    """dbat/affected.hpp"""

    type: Ability | None = None  # the skill or spell it comes from
    duration: int = 0
    modifier: int = 0
    location: Apply = Apply.NONE
    specific: int = 0
    bitvector: AffFlag = AffFlag.DONTUSE  # one flag (an affect's), bit 0 by default


def affect_checked_specific(location: Apply, specific: int) -> int:
    """An affect's specific (the skill or feat it changes), or 0 where its location takes none or it's out of
    range."""
    if location == Apply.SKILL and 0 <= specific < SKILL_TABLE_SIZE:
        return specific
    if location == Apply.FEAT and 0 <= specific < NUM_FEATS_DEFINED:
        return specific
    return 0


def affect_is_loadable(af: Affect) -> bool:
    """Whether a saved affect is one that can be: a skill or spell there is, an affect bit there is,
    and a modifier too small to overflow a stat."""
    max_loaded_modifier = 100000000  # far past any real one, and too small to overflow a stat
    return af.type is not None and af.bitvector.bit < AffFlag.count() and abs(af.modifier) <= max_loaded_modifier
