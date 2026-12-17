#!/usr/bin/env python3
"""One-off (PORT_HISTORY.md §8.7): writes py/src/dbat/skills.py, the Skill and Spell enums, from the table
mag_assign_spells() builds (its last registration of an id wins, as the game's did), and the rename table from the old
SKILL_*/SPELL_* constants to the members.

    cd py && uv run python ../tools/gen_skill_enums.py [--print]

A member's name comes from its label: upper case, every run of other characters one "_". Only the fields something
reads are kept. It stops if an entry isn't plainly a skill or a spell, or two members would share a name.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from dbat.consts import SKILL_TABLE_SIZE
from dbat.consts import skills as skill_consts
from dbat.consts.other import spells as spell_consts
from dbat.consts.other.spells import MagRoutine, MagSave, SkillFlag, SkillKind, SpellTarget
from dbat.structs import GameWorld
from dbat.systems.spell_parser import mag_assign_spells, unused_spellname

OUT = Path(__file__).resolve().parent.parent / "py" / "src" / "dbat" / "skills.py"
NOT_IDS = {"SKILL_FIRST", "SKILL_TABLE_SIZE", "SKILL_SLOTS"}
# Constants the code uses as spells (affect types, the routines' branches) that the table never filled: members with
# the unused label and no data, as the table had them. (The SKILL_LANG_* are languages, not skills: they stay.)
UNFILLED_SPELLS = ("SPELL_POISON", "SPELL_STONESKIN", "SPELL_GROUP_RECALL")


def member_name(label: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", label.upper()).strip("_")


def flags_expr(v: object) -> str:
    """A GameFlag value as source: `Family.A | Family.B`, or `Family(0)`."""
    fam = type(v).__name__
    names = [m.name for m in type(v) if m.value and m in v and m.name]  # type: ignore[attr-defined, operator]
    return " | ".join(f"{fam}.{n}" for n in names) if names else f"{fam}(0)"


def main() -> int:
    g = GameWorld()
    mag_assign_spells(g)
    skills: list[tuple[int, str, str]] = []  # id, member, source of the remaining arguments
    spells: list[tuple[int, str, str]] = []
    for i in range(SKILL_TABLE_SIZE):
        s = g.spell_info[i]
        if s.name == unused_spellname:
            assert s.skilltype == SkillKind(0), i
            continue
        if s.skilltype == SkillKind.SKILL:
            assert not (s.targets or s.routines or s.violent or s.save_flags or s.wear_off_msg or s.spell_level), i
            skills.append((i, member_name(s.name), f"{s.name!r}, {flags_expr(s.flags)}"))
        elif s.skilltype == SkillKind.SPELL:
            assert s.flags == SkillFlag(0), i
            args = [repr(s.name), flags_expr(s.targets), flags_expr(s.routines), repr(s.violent),
                    flags_expr(s.save_flags), repr(s.wear_off_msg), str(s.spell_level)]  # fmt: skip
            spells.append((i, member_name(s.name), ", ".join(args)))
        else:
            raise AssertionError(f"{i}: kind {s.skilltype!r}")
    for name in UNFILLED_SPELLS:
        n = getattr(spell_consts, name)
        assert g.spell_info[n].name == unused_spellname, name
        spells.append((n, name.removeprefix("SPELL_"),
                       f"{unused_spellname!r}, SpellTarget(0), MagRoutine(0), False, MagSave(0), '', 0"))  # fmt: skip
    spells.sort()
    for fam in (skills, spells):
        names = [m for _, m, _ in fam]
        assert len(names) == len(set(names)), [n for n in names if names.count(n) > 1]

    by_id = {i: ("Skill", m) for i, m, _ in skills} | {i: ("Spell", m) for i, m, _ in spells}
    renames: dict[str, str] = {}
    orphans: list[str] = []
    for mod in (skill_consts, spell_consts):
        for name in mod.__all__:
            if not re.fullmatch(r"(SKILL|SPELL)_[A-Z0-9_]+", name) or name in NOT_IDS:
                continue
            if name.startswith(("SPELL_LEVEL", "SPELL_TYPE_", "SKILL_LANG_")):
                continue
            n = getattr(mod, name)
            if not isinstance(n, int):
                continue
            if n in by_id:
                renames[name] = "{}.{}".format(*by_id[n])
            else:
                orphans.append(f"{name}={n}")

    if "--print" in sys.argv:
        for old, new in sorted(renames.items()):
            if old.split("_", 1)[1] != new.split(".", 1)[1]:
                print(f"{old:28} {new}")
        print("constants without an entry:", orphans)
        return 0

    lines = [HEADER]
    lines.append("class Skill(_Ability):\n    \"\"\"A skill. A member is `NAME = id, label, flags`.\"\"\"\n")
    lines.append("    flags: SkillFlag\n")
    lines.append(SKILL_NEW)
    for i, m, args in skills:
        lines.append(f"    {m} = {i}, {args}")
    lines.append("\n\nclass Spell(_Ability):")
    lines.append('    """A spell (most are the d20 game\'s). A member is `NAME = id, label, targets, routines, violent,')
    lines.append('    save_flags, wear_off_msg, spell_level`."""\n')
    lines.append(SPELL_NEW)
    for i, m, args in spells:
        lines.append(f"    {m} = {i}, {args}")
    lines.append(FOOTER)
    lines.append("# The old C names (the scene files, shared with the C++, still use them) -> the members.")
    lines.append("C_NAMES: Final[dict[str, Ability]] = {")
    for old, new in sorted(renames.items()):
        lines.append(f"    {old!r}: {new},")
    lines.append("}\n")
    OUT.write_text("\n".join(lines))
    print(f"{OUT.name}: {len(skills)} skills, {len(spells)} spells, {len(renames)} old names; orphans: {orphans}")
    return 0


HEADER = '''"""Skills and spells (PORT_HISTORY.md §8.7): `Skill.ZANZOKEN`, `Spell.POISON`, each carrying its label and the
data the game reads. The ids are only for the files and scripts (`Skill.by_id(539)`, `.id`).

First generated by tools/gen_skill_enums.py from the table the C++'s spello()/skillo() calls built; maintained by hand
since.
"""

from __future__ import annotations

from enum import Enum
from typing import Final, Self

from dbat.consts.other.spells import MagRoutine, MagSave, SkillFlag, SpellTarget

__all__ = ["C_NAMES", "UNUSED_LABEL", "Ability", "Skill", "Spell", "ability_by_id"]

UNUSED_LABEL: Final = "!UNUSED!"  # the label of an id the old table never filled


class _Ability(Enum):
    """What Skill and Spell share: an id (the files' number) and a label (the name players see and type)."""

    label: str

    @property
    def id(self) -> int:
        n: int = self.value
        return n

    def __str__(self) -> str:
        return self.label

    @classmethod
    def by_id(cls, n: int) -> Self | None:
        """The member numbered n in the files; None for a number without one."""
        try:
            return cls(n)
        except ValueError:
            return None

    @classmethod
    def find(cls, name: str) -> Self | None:
        """The first member, by id, whose label name abbreviates, or each of whose words a word of name abbreviates
        in turn (find_skill_num's rule); None for none."""
        from dbat.util.args import take_word
        from dbat.util.stringutils import is_abbrev

        for m in cls:
            if m.label == UNUSED_LABEL:  # never filled: not a spell anyone can name
                continue
            if is_abbrev(name, m.label):
                return m
            ok = True
            first, label_rest = take_word(m.label)
            first2, name_rest = take_word(name)
            while first and first2 and ok:
                if not is_abbrev(first2, first):
                    ok = False
                first, label_rest = take_word(label_rest)
                first2, name_rest = take_word(name_rest)
            if ok and not first2:
                return m
        return None

'''

SKILL_NEW = '''    def __new__(cls, id: int, label: str, flags: SkillFlag) -> Self:
        obj = object.__new__(cls)
        obj._value_ = id
        obj.label = label
        obj.flags = flags
        return obj
'''

SPELL_NEW = '''    targets: SpellTarget
    routines: MagRoutine
    violent: bool
    save_flags: MagSave
    wear_off_msg: str
    spell_level: int

    def __new__(cls, id: int, label: str, targets: SpellTarget, routines: MagRoutine, violent: bool,
                save_flags: MagSave, wear_off_msg: str, spell_level: int) -> Self:  # fmt: skip
        obj = object.__new__(cls)
        obj._value_ = id
        obj.label = label
        obj.targets = targets
        obj.routines = routines
        obj.violent = violent
        obj.save_flags = save_flags
        obj.wear_off_msg = wear_off_msg
        obj.spell_level = spell_level
        return obj
'''

FOOTER = '''

type Ability = Skill | Spell  # what an affect's type is


def ability_by_id(n: int) -> Ability | None:
    """The skill or spell numbered n in the files (their numbers don't overlap); None for neither."""
    return Skill.by_id(n) or Spell.by_id(n)

'''

if __name__ == "__main__":
    sys.exit(main())
