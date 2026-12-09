"""Character methods: skills (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: SIM102 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

from dataclasses import dataclass
lazy import copy

from dbat.consts import BonusTrait
lazy from dbat.consts import SKILL_LANG_COMMON, AffFlag, MobFlag, PlayerFlag
lazy from dbat.entities import Character, MobTemplate
lazy from dbat.entities.character_utils import HOSHIJIN_SKILLS, MAJIN_SKILLS, NPC_SKILLS
lazy from dbat.entities.flags import has_flag
lazy from dbat.races import Race
lazy from dbat.skills import Skill
lazy from dbat.util.formatting import str_format
lazy from dbat.util.rng import rand_number

__all__ = ["SkillLevel", "Skills", "SkillsTemplate"]


@dataclass(slots=True, eq=False)
class SkillLevel:
    """dbat/characters.hpp"""

    base: int = 0
    mod: int = 0
    perf: int = 0


class Skills:
    __slots__ = ()

    def _has_skills(self: Character) -> bool:
        return not self.is_npc() and self.player_specials is not None

    def _skill_of(self: Character, skill: Skill) -> SkillLevel:
        """The skill's values (a copy, as the C++ returns one), all 0 for one not set or an NPC."""
        if not self._has_skills():
            return SkillLevel()
        assert self.player_specials is not None
        found = self.player_specials.skills.get(skill)
        return copy.copy(found) if found is not None else SkillLevel()

    def _change_skill(self: Character, skill: Skill, field: str, v: int) -> None:
        """Changes the skill's field, dropping the skill once nothing is set."""
        if not self._has_skills():
            return
        assert self.player_specials is not None
        skills = self.player_specials.skills
        key = skill
        s = skills.get(key)
        if s is None:
            s = skills[key] = SkillLevel()
        setattr(s, field, v)
        if not s.base and not s.mod and not s.perf:
            del skills[key]

    def skill(self: Character, i: Skill) -> int:
        return self.skill_base(i) + self.skill_mod(i)

    def skill_base(self: Character, i: Skill) -> int:
        return self._skill_of(i).base

    def skill_mod(self: Character, i: Skill) -> int:
        return self._skill_of(i).mod

    def skill_perfection(self: Character, i: Skill) -> int:
        return self._skill_of(i).perf

    def set_skill_base(self: Character, i: Skill, v: int) -> None:
        self._change_skill(i, "base", v)

    def set_skill_mod(self: Character, i: Skill, v: int) -> None:
        self._change_skill(i, "mod", v)

    def set_skill_perfection(self: Character, i: Skill, v: int) -> None:
        self._change_skill(i, "perf", v)

    def improve_skill(self: Character, skill: Skill, num: int) -> None:
        """A chance, as ch uses the skill, of learning a point more of it. (roll is an int: each step with a share of it
        is truncated, as C++ stores it back.)"""
        g = self.world
        from dbat.commands.informative.status import perf_skill
        from dbat.systems.class_ import level_exp
        from dbat.util.rng import rand_number

        percent = self.skill(skill)
        roll = 1200
        if self.is_npc():
            return
        if not num:
            num = 2
        if has_flag(self, AffFlag.SHOCKED):
            return
        if self.forgeting == skill:
            return
        if self.skill_base(skill) >= 90:
            roll += 800
        elif self.skill_base(skill) >= 75:
            roll += 600
        elif self.skill_base(skill) >= 50:
            roll += 400
        if skill in (Skill.PARRY, Skill.DODGE, Skill.BARRIER, Skill.BLOCK, Skill.ZANZOKEN, Skill.TOUGH_SKIN):
            if self.has_bonus(BonusTrait.MASOCHISTIC):
                return
        if not self.spar_trains():
            if num == 0:
                roll -= 400
            elif num == 1:
                roll -= 200
        elif num == 0:
            roll -= 500
        elif num == 1:
            roll -= 400
        else:
            roll -= 200
        f = self.fighting
        if f is not None and f.is_npc() and has_flag(f, MobFlag.DUMMY):
            roll -= 100
        if self.race is Race.TRUFFLE or self.has_genome(Race.ARLIAN):
            roll = int(roll * 0.5)
        elif self.race is Race.MAJIN:
            roll = int(roll + roll * 0.3)
        elif self.race is Race.BIO and skill == Skill.ABSORB:
            roll = int(roll - roll * 0.15)
        elif self.race is Race.HOSHIJIN and skill in HOSHIJIN_SKILLS:
            roll = int(roll * 0.30)
        f = self.fighting
        if f is not None and f.is_npc() and has_flag(f, MobFlag.DUMMY):
            roll -= 100
        if self.has_bonus(BonusTrait.QUICK_STUDY):
            roll = int(roll - roll * 0.25)
        elif self.has_bonus(BonusTrait.SLOW_LEARNER):
            roll = int(roll + roll * 0.25)
        if self.asb > 0:
            roll = int(roll - (roll * 0.01) * self.asb)
        roll = max(roll, 300)
        if rand_number(g, 1, roll) > (self.aff_abils.intel * 2) + self.aff_abils.wis:
            return
        if percent > 99 or percent <= 0:
            return
        if self.race is Race.MAJIN and self.skill(skill) >= 75:
            if skill not in MAJIN_SKILLS:
                return
        elif self.race is Race.MAJIN and skill is Skill.REGENERATE:
            roll += 250
        newpercent = 1
        percent += newpercent
        self.set_skill_base(skill, percent)
        if newpercent >= 1:
            self.send(str_format("@WYou feel you have learned something new about @G{}@W.@n\r\n",
                                           skill.label))  # fmt: skip
            if self.skill_base(skill) >= 100:
                self.send("You learned a lot by mastering that skill.\r\n")
                if perf_skill(skill):
                    self.send("You can now choose a perfection for this skill (help perfection).\r\n")
                if self.race is Race.KONATSU and skill == Skill.PARRY:
                    self.set_skill_base(skill, self.skill_base(skill) + 5)
                if self.total_level() < 100:
                    self.exp = self.exp + level_exp(self, self.total_level() + 1) // 20
                else:
                    from dbat.systems.local_limits import gain_exp

                    gain_exp(self, 5000000)

    def check_skill(self: Character, skill: Skill) -> bool:
        """Whether they know the skill they are trying to use (an NPC always does)"""
        return not (not self.knows_skill(skill) and not self.is_npc())

    def skill_for_attempt(self: Character, snum: Skill) -> int:
        """ch's skill at snum for a try at it: a player's own (up to 118), or an NPC's roll by level."""
        g = self.world
        if not self.is_npc():
            skill = self.skill(snum)
            if has_flag(self, PlayerFlag.TRANSMISSION):
                skill += 4
            return min(skill, 118)
        level = self.total_level()
        low, high = next(((lo, hi) for most, lo, hi in NPC_SKILLS if level <= most), (100, 110))
        return rand_number(g, low, high)

    def knows_skill(self: Character, skill: Skill) -> bool:
        """Whether ch has skill, telling them they don't."""
        if self.skill(skill) > 0:
            return True
        self.send("You do not know how to perform {}.\r\n", skill.label)
        return False

    def language(self: Character, language: int) -> int:
        """How well ch knows a language: never at all (quirk: the languages' numbers, SKILL_LANG_COMMON's 141 and the
        rest, are below the skills', so a character's skills never held one, and the C++'s lookup gave 0)."""
        return 0

    def speaking(self: Character) -> int:
        return self.player_specials.speaking if self.player_specials is not None else SKILL_LANG_COMMON

    def set_speaking(self: Character, v: int) -> None:
        if self.player_specials is not None:
            self.player_specials.speaking = v


class SkillsTemplate:
    __slots__ = ()

    def can_grand_master(self: MobTemplate) -> bool:
        return self.race is Race.HUMAN
