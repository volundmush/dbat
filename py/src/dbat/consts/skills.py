"""The C++'s dbat/consts/skills.hpp: the skills themselves are dbat.skills' Skill members (PORT_HISTORY.md §8.7).
What's left is the range the files' numbers fall in."""

from __future__ import annotations

from typing import Final

__all__ = ["SKILL_TABLE_SIZE"]

SKILL_TABLE_SIZE: Final = 600  # one past the highest number a skill or spell had in the old table
