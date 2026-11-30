"""First generated from dbat/consts/skills.hpp by tools/gen_py_consts.py, and maintained by hand since: the skills
themselves are dbat.skills' Skill members (PYTHON_PORT.md §8.7). What's left is the range the files' numbers fall in."""

from __future__ import annotations

from typing import Final

__all__ = [
    "SKILL_FIRST",
    "SKILL_TABLE_SIZE",
]

SKILL_TABLE_SIZE: Final = 600  # one past the highest number a skill or spell had in the old table
SKILL_FIRST: Final = 400  # the lowest a skill's (below, the spells' and the languages')
