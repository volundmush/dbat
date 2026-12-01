"""Character methods: carrying (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

from typing import TYPE_CHECKING

lazy from dbat.consts import NUM_WEARS, WearFlag
lazy from dbat.entities import Character, Object
lazy from dbat.entities.accessors import char_by_id
lazy from dbat.entities.character_utils import SPEEDNAR_STEPS
lazy from dbat.entities.flags import has_flag

if TYPE_CHECKING:
    pass

__all__ = ["Carrying"]


class Carrying:
    __slots__ = ()

    def maximum_carry_weight(self: Character) -> int:
        return max(1, self.maximum_power_level() // 200 + self.aff_abils.str * 50)

    def _gear_weight(self: Character) -> int:
        total_weight = 0
        for i in range(NUM_WEARS):
            eq = self.worn[i]
            if eq is not None:
                total_weight += eq.weight
        return total_weight

    def carried_weight(self: Character) -> int:
        return self._gear_weight() + self.carry_weight

    def encumbrance(self: Character) -> float:
        """How much of their power ch's load takes away: 1.0 at what they can carry, in steps of 0.05 below it."""
        carried = self.carried_weight()
        can_carry = self.maximum_carry_weight()
        if carried >= can_carry:
            return 1.0
        for step in SPEEDNAR_STEPS:
            if carried >= can_carry * step:
                return step
        return 0.0

    def is_weighted_power_level(self: Character) -> bool:
        return self.maximum_power_level() > self.effective_maximum_power_level()

    def is_weighted(self: Character) -> bool:
        """Always false (quirk): it compares the effective max PL with itself."""
        return self.effective_maximum_power_level() < self.effective_maximum_power_level()

    def gear_experience(self: Character, exp: int) -> int:
        if self.is_npc():
            return 0

        ratio = 2 * self.encumbrance()
        ratio += 1.0
        return int(exp * ratio)

    def maximum_carried_items(self: Character) -> int:
        return 50

    def maximum_gold(self: Character) -> int:
        level = self.total_level()
        if level >= 100:
            return 50000000
        return level * 10000 if level < 50 else 500000

    def bank_interest(self: Character) -> int:
        return min(25000, int(self.bank_gold * 0.04))

    def can_get_object(self: Character, obj: Object) -> bool:
        return (
            has_flag(obj, WearFlag.TAKE)
            and obj.sitting is None
            and self._can_carry_object(obj)
            and self.can_see_object(obj)
        )

    def _can_carry_object(self: Character, obj: Object) -> bool:
        return (
            self.carry_weight + obj.weight <= self.maximum_carry_weight()
            and self.carry_items + 1 <= self.maximum_carried_items()
        )

    def carried_character(self: Character) -> Character | None:
        g = self.world
        ps = self.player_specials
        return char_by_id(g, ps.carrying_uid) if ps is not None and ps.carrying_uid else None

    def set_carried_character(self: Character, v: Character | None) -> None:
        g = self.world
        from dbat.entities.accessors import ps_of

        ps = ps_of(g, self, "carrying")
        if ps is not None:
            ps.carrying_uid = v.id if v is not None else 0

    def carrier(self: Character) -> Character | None:
        g = self.world
        ps = self.player_specials
        return char_by_id(g, ps.carried_by_uid) if ps is not None and ps.carried_by_uid else None

    def set_carrier(self: Character, v: Character | None) -> None:
        g = self.world
        from dbat.entities.accessors import ps_of

        ps = ps_of(g, self, "carried_by")
        if ps is not None:
            ps.carried_by_uid = v.id if v is not None else 0
