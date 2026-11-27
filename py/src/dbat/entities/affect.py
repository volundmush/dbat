"""Affects, as libs/dbat/src/entities/affect.cpp: so far what loading uses. (Putting one on a character,
affect_to_char(), comes with the rest of the affects in P3: no mob in today's data has an Affect espec.)"""

from __future__ import annotations

from dbat.consts import APPLY_FEAT, APPLY_SKILL, NUM_FEATS_DEFINED, SKILL_TABLE_SIZE

__all__ = ["affect_checked_specific"]


def affect_checked_specific(location: int, specific: int) -> int:
    """An affect's specific (the skill or feat it changes), or 0 where its location takes none or it's out of
    range."""
    if location == APPLY_SKILL and 0 <= specific < SKILL_TABLE_SIZE:
        return specific
    if location == APPLY_FEAT and 0 <= specific < NUM_FEATS_DEFINED:
        return specific
    return 0
