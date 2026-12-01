"""Character methods: appearance (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

lazy from dbat.consts import SEX_MALE, PlayerFlag
lazy from dbat.entities import Character, MobTemplate
lazy from dbat.entities.character_utils import align_name
lazy from dbat.entities.flags import has_flag
lazy from dbat.races import Race
lazy from dbat.structs import time_info_data

__all__ = ["Appearance", "AppearanceTemplate"]


class Appearance:
    __slots__ = ()

    def account_name(self: Character) -> str:
        """The account the character's connection is logged in to, or "NOUSER"."""
        if self.desc is not None and self.desc.acct.user:
            return self.desc.acct.user
        return "NOUSER"

    def display_title(self: Character) -> str:
        if self.desc is None:
            return "@D[@GNew User@D]"
        return self.desc.title if self.desc.title else "[Unset Title]"

    def alignment_name(self: Character) -> str:
        return align_name(self.alignment)

    def is_neutral(self: Character) -> bool:
        return not self.is_good() and not self.is_evil()

    def measure(self: Character, height: int, weight: int) -> int:
        """A height or weight (whichever is given) as a form changes it."""
        by: tuple[float, float] | None = None
        oozaru = has_flag(self, PlayerFlag.OOZARU)
        if not oozaru and (self.race is not Race.ICER or not self.is_transformed()) and self.genome[(0)] < 9:
            by = (1, 1)
        elif self.race is Race.ICER and has_flag(self, PlayerFlag.TRANS1):
            by = (3, 4)
        elif self.race is Race.ICER and has_flag(self, PlayerFlag.TRANS2):
            by = (3, 5)
        elif self.race is Race.ICER and has_flag(self, PlayerFlag.TRANS3):
            by = (1.5, 2)
        elif self.race is Race.ICER and has_flag(self, PlayerFlag.TRANS4):
            by = (2, 3)
        elif oozaru or self.genome[(0)] == 9:
            by = (10, 50)
        if by is None:
            return 0
        if height > 0:
            return int(height * by[0])
        if weight > 0:
            return int(weight * by[1])
        return 0

    def _sized(self: Character, v: int, shares: tuple[float, float, float, float]) -> int:
        """char_get_pc_height() and char_get_pc_weight(): a young player's height or weight, a share of the grown one."""
        if self.is_npc():
            return v
        years = self.age().year
        for limit, share in zip((10, 12, 14, 16), shares, strict=True):
            if years <= limit:
                return int(v * share)
        return v

    def pc_height(self: Character) -> int:
        return self._sized(self.height, (0.68, 0.72, 0.85, 0.92))

    def pc_weight(self: Character) -> int:
        return self._sized(self.weight, (0.48, 0.55, 0.7, 0.85))

    def age(self: Character) -> time_info_data:
        """ch's age in game time."""
        g = self.world
        from dbat.entities.game_world import game_now
        from dbat.systems.time import mud_time_passed

        return mud_time_passed(game_now(g), self.time.birth)

    def age_years(self: Character) -> int:
        return self.age().year


class AppearanceTemplate:
    __slots__ = ()

    def display_name(self: MobTemplate) -> str:
        """An NPC's short description, a PC's name."""
        return self.short_descr if self.is_npc() else self.name

    def is_female(self: MobTemplate) -> bool:
        from dbat.consts import SEX_FEMALE

        return self.sex == SEX_FEMALE

    def is_male(self: MobTemplate) -> bool:
        from dbat.consts import SEX_MALE

        return self.sex == SEX_MALE

    def his_her(self: MobTemplate) -> str:
        return ("his" if self.sex == SEX_MALE else "her") if self.sex else "its"

    def he_she(self: MobTemplate) -> str:
        return ("he" if self.sex == SEX_MALE else "she") if self.sex else "it"

    def him_her(self: MobTemplate) -> str:
        return ("him" if self.sex == SEX_MALE else "her") if self.sex else "it"

    def male_female(self: MobTemplate) -> str:
        return ("male" if self.sex == SEX_MALE else "female") if self.sex else "questionably gendered"

    def true_race_name(self: MobTemplate) -> str:
        return self.race.pc_name

    def sensei_name(self: MobTemplate) -> str:
        return self.sensei.pc_name

    def sensei_abbreviation(self: MobTemplate) -> str:
        return self.sensei.abbrev

    def race_abbreviation(self: MobTemplate) -> str:
        return self.race.abbrev

    def is_good(self: MobTemplate) -> bool:
        return self.alignment >= 50

    def is_evil(self: MobTemplate) -> bool:
        return self.alignment <= -50

    def is_humanoid(self: MobTemplate) -> bool:
        return self.race is not Race.SERPENT and self.race is not Race.ANIMAL

    def is_restricted_race(self: MobTemplate) -> bool:
        return (
            self.race is Race.MAJIN or self.race is Race.SAIYAN or self.race is Race.BIO or self.race is Race.HOSHIJIN
        )

    def is_cheap_race(self: MobTemplate) -> bool:
        return (
            self.race is Race.TRUFFLE
            or self.race is Race.MUTANT
            or self.race is Race.KONATSU
            or self.race is Race.DEMON
            or self.race is Race.KANASSAN
        )
