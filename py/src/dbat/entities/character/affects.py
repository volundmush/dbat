"""Character methods: affects (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

from dbat.consts import Apply
lazy from dbat.consts import (
    BONUS_CLUMSY,
    BONUS_DULL,
    BONUS_FOOLISH,
    BONUS_FRAIL,
    BONUS_SLOW,
    BONUS_WIMP,
    FLAG_BITS,
    MAX_OBJ_AFFECT,
    SECS_PER_MUD_YEAR,
    AffFlag,
)
lazy from dbat.entities import Character, MobTemplate
lazy from dbat.entities.flags import set_flag
lazy from dbat.races import Race
lazy from dbat.skills import Ability, Skill
lazy from dbat.structs import affected_type
lazy from dbat.util.log import mud_log

__all__ = ["Affects", "AffectsTemplate"]


class Affects:
    __slots__ = ()

    def add_affect(self: Character, af: affected_type) -> None:
        """Adds a copy of af to ch's affects, newest first, and applies it."""
        g = self.world
        if not self.affected:
            g.affect_list.add(self.id, self)
        added = affected_type(
            type=af.type,
            duration=af.duration,
            modifier=af.modifier,
            location=af.location,
            specific=af.specific,
            bitvector=af.bitvector,
        )
        self.affected.insert(0, added)
        self.modify_affect(af.location, af.modifier, af.specific, af.bitvector, True)
        self.affect_total()

    def remove_affect(self: Character, af: affected_type) -> None:
        """Removes af, one of ch's own affects (the object itself), and takes its effect away."""
        i = next((n for n, a in enumerate(self.affected) if a is af), None)
        if i is None:
            mud_log("SYSERR: Assertion failed at affect_remove()!")  # the C++'s core_dump()
            return
        self.modify_affect(af.location, af.modifier, af.specific, af.bitvector, False)
        del self.affected[i]
        self.affect_total()
        if not self.affected:
            self.unlink_from_affect_list()

    def remove_affects_of(self: Character, type_: Ability) -> None:
        """Calls affect_remove() with every affect of ch's of spelltype type_."""
        for hjp in list(self.affected):
            if hjp.type == type_:
                self.remove_affect(hjp)

    def is_affected_by(self: Character, type_: Ability) -> bool:
        """Whether ch is affected by a spell (SPELL_XXX)."""
        return any(hjp.type == type_ for hjp in self.affected)

    def join_affect(
        self: Character, af: affected_type, add_dur: bool, avg_dur: bool, add_mod: bool, avg_mod: bool
    ) -> None:
        """af added to ch, in place of the first affect of the same type, location and specific (af's duration and
        modifier first added to or averaged with that one's, as asked)."""
        for hjp in list(self.affected):
            if hjp.type == af.type and hjp.location == af.location and hjp.specific == af.specific:
                if add_dur:
                    af.duration += hjp.duration
                if avg_dur:
                    af.duration = af.duration // 2
                if add_mod:
                    af.modifier += hjp.modifier
                if avg_mod:
                    af.modifier = af.modifier // 2
                self.remove_affect(hjp)
                self.add_affect(af)
                return
        self.add_affect(af)

    def affect_total(self: Character) -> None:
        """Takes away everything the character is affected by, restores its real abilities, and affects it all again."""
        self._equipment_affects(False)
        for a in self.affected:
            self.modify_affect(a.location, a.modifier, a.specific, a.bitvector, False)
        self.reset_affected_abilities()
        self._equipment_affects(True)
        for a in self.affected:
            self.modify_affect(a.location, a.modifier, a.specific, a.bitvector, True)

        # Make certain values are between 0..100, not < 0 and not > 100!
        b, a = self.bonuses, self.aff_abils
        self.aff_abils.str = max(0, min(a.str, 70 if b[BONUS_WIMP] > 0 else 100))
        self.aff_abils.intel = max(0, min(a.intel, 70 if b[BONUS_DULL] > 0 else 100))
        self.aff_abils.wis = max(0, min(a.wis, 70 if b[BONUS_FOOLISH] > 0 else 100))
        self.aff_abils.cha = max(0, min(a.cha, 70 if b[BONUS_SLOW] > 0 else 100))
        self.aff_abils.dex = max(0, min(a.dex, 70 if b[BONUS_CLUMSY] > 0 else 100))
        self.aff_abils.con = max(0, min(a.con, 70 if b[BONUS_FRAIL] > 0 else 100))

    def modify_affect(self: Character, loc: Apply, mod: int, spec: int, bitv: AffFlag, add: bool) -> None:
        if bitv != AffFlag.INFRAVISION or self.race is not Race.ANDROID:
            set_flag(self, bitv, add)
        if not add:
            mod = -mod
        self._apply_modifier(loc, mod, spec)

    def modify_object_affect(self: Character, loc: Apply, mod: int, spec: int, bitv: AffFlag, add: bool) -> None:
        """An object's affect: every bit the object sets, those past the affects too, as the file had them."""
        for n in range(FLAG_BITS):
            if bitv.has_bit(n) and (n != AffFlag.INFRAVISION.bit or self.race is not Race.ANDROID):
                self.affected_by = self.affected_by.with_bit(n, add)
        if not add:
            mod = -mod
        self._apply_modifier(loc, mod, spec)

    def _apply_modifier(self: Character, loc: Apply, mod: int, spec: int) -> None:
        a = self.aff_abils
        if loc == Apply.STRENGTH:
            self.aff_abils.str = a.str + mod
        elif loc == Apply.AGILITY:
            self.aff_abils.dex = a.dex + mod
        elif loc == Apply.INTELLIGENCE:
            self.aff_abils.intel = a.intel + mod
        elif loc == Apply.WISDOM:
            self.aff_abils.wis = a.wis + mod
        elif loc == Apply.CONSTITUTION:
            self.aff_abils.con = a.con + mod
        elif loc == Apply.SPEED:
            self.aff_abils.cha = a.cha + mod
        elif loc == Apply.AGE:
            self.time.birth = self.time.birth - mod * SECS_PER_MUD_YEAR
        elif loc == Apply.CHAR_WEIGHT:
            self.weight = self.weight + mod
        elif loc == Apply.CHAR_HEIGHT:
            self.height = self.height + mod
        elif loc in (Apply.MAX_KI, Apply.KI):
            self.max_ki = self.max_ki + mod
        elif loc == Apply.MAX_POWERLEVEL:
            self.max_hit = self.max_hit + mod
        elif loc == Apply.MAX_STAMINA:
            self.max_move = self.max_move + mod
        elif loc == Apply.ARMOR:
            self.armor = self.armor + mod
        elif loc == Apply.FISHING:
            self.accuracy = self.accuracy + mod
        elif loc == Apply.REGENERATION:
            self.regen = self.regen + mod
        elif loc == Apply.AUTO_TRAIN:
            self.asb = self.asb + mod
        elif loc == Apply.LIFEFORCE:
            self.lifebonus = self.lifebonus + mod
        elif loc == Apply.TURN_LEVEL:
            self.tlevel = self.tlevel + mod
        elif loc == Apply.SKILL:
            skill = Skill.by_id(spec)  # (a number that's no skill changes nothing a character keeps)
            if skill is not None:
                self.set_skill_mod(skill, self.skill_mod(skill) + mod)
        elif loc == Apply.ALL_STATS:
            self._add_to_all_abilities(mod)
        # (the rest change nothing a character has now)

    def _add_to_all_abilities(self: Character, mod: int) -> None:
        a = self.aff_abils
        self.aff_abils.str = a.str + mod
        self.aff_abils.intel = a.intel + mod
        self.aff_abils.wis = a.wis + mod
        self.aff_abils.dex = a.dex + mod
        self.aff_abils.con = a.con + mod
        self.aff_abils.cha = a.cha + mod

    def _equipment_affects(self: Character, add: bool) -> None:
        for obj in self.worn:
            if obj is not None:
                for j in range(MAX_OBJ_AFFECT):
                    af = obj.affected[j]
                    self.modify_object_affect(af.location, af.modifier, af.specific, obj.bitvector, add)

    def assign_affect(
        self: Character,
        flag: AffFlag,
        skill: Ability | None,
        dur: int,
        str_: int,
        con: int,
        intel: int,
        agl: int,
        wis: int,
        spd: int,
    ) -> None:
        """An affect setting flag on ch for each ability changed (in this order), or one changing none if none is."""

        if str_ == 0 and con == 0 and wis == 0 and intel == 0 and agl == 0 and spd == 0:
            changes = [(0, Apply.NONE)]
        else:
            changes = [
                (m, loc)
                for m, loc in (
                    (str_, Apply.STRENGTH),
                    (con, Apply.CONSTITUTION),
                    (intel, Apply.INTELLIGENCE),
                    (agl, Apply.AGILITY),
                    (spd, Apply.SPEED),
                    (wis, Apply.WISDOM),
                )
                if m != 0
            ]
        for modifier, location in changes:
            af = affected_type(type=skill, duration=dur, modifier=modifier, location=location, bitvector=flag)
            self.join_affect(af, False, False, False, False)

    def remove_affects_setting(self: Character, flag: AffFlag) -> None:
        """Every affect on ch that sets flag, taken off."""

        for af in list(self.affected):
            if af.bitvector == flag:
                self.remove_affect(af)

    def remove_empty_affects_setting(self: Character, flag: AffFlag) -> None:
        """Every affect on ch that sets flag and changes nothing, taken off."""

        for af in list(self.affected):
            if af.location == Apply.NONE and af.bitvector == flag:
                self.remove_affect(af)


class AffectsTemplate:
    __slots__ = ()

    def has_affect_setting(self: MobTemplate, flag: AffFlag) -> bool:

        return any(af.location == Apply.NONE and af.bitvector == flag for af in self.affected)
