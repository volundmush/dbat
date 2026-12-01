"""Character methods: affects (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

lazy from dbat.consts import (
    APPLY_AC,
    APPLY_ACCURACY,
    APPLY_AGE,
    APPLY_ALL_STATS,
    APPLY_ALLSAVES,
    APPLY_CHA,
    APPLY_CHAR_HEIGHT,
    APPLY_CHAR_WEIGHT,
    APPLY_CLASS,
    APPLY_CON,
    APPLY_DAMAGE,
    APPLY_DEX,
    APPLY_EXP,
    APPLY_FEAT,
    APPLY_FORTITUDE,
    APPLY_GOLD,
    APPLY_HIT,
    APPLY_INT,
    APPLY_KI,
    APPLY_LEVEL,
    APPLY_LIFEMAX,
    APPLY_MANA,
    APPLY_MOVE,
    APPLY_NONE,
    APPLY_RACE,
    APPLY_REFLEX,
    APPLY_REGEN,
    APPLY_RESISTANCE,
    APPLY_SKILL,
    APPLY_SPELL_LVL_0,
    APPLY_SPELL_LVL_9,
    APPLY_STR,
    APPLY_TRAIN,
    APPLY_TURN_LEVEL,
    APPLY_UNUSED3,
    APPLY_UNUSED4,
    APPLY_WILL,
    APPLY_WIS,
    BONUS_CLUMSY,
    BONUS_DULL,
    BONUS_FOOLISH,
    BONUS_FRAIL,
    BONUS_SLOW,
    BONUS_WIMP,
    FLAG_BITS,
    MAX_OBJ_AFFECT,
    NUM_WEARS,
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

    def modify_affect(self: Character, loc: int, mod: int, spec: int, bitv: AffFlag, add: bool) -> None:
        if bitv != AffFlag.INFRAVISION or self.race is not Race.ANDROID:
            set_flag(self, bitv, add)
        if not add:
            mod = -mod
        self._apply_modifier(loc, mod, spec, "affect_modify")

    def modify_object_affect(self: Character, loc: int, mod: int, spec: int, bitv: AffFlag, add: bool) -> None:
        """An object's affect: every bit the object sets, those past the affects too, as the file had them."""
        for n in range(FLAG_BITS):
            if bitv.has_bit(n) and (n != AffFlag.INFRAVISION.bit or self.race is not Race.ANDROID):
                self.affected_by = self.affected_by.with_bit(n, add)
        if not add:
            mod = -mod
        self._apply_modifier(loc, mod, spec, "affect_modify_ar")

    def _apply_modifier(self: Character, loc: int, mod: int, spec: int, msg: str) -> None:
        a = self.aff_abils
        if loc == APPLY_STR:
            self.aff_abils.str = a.str + mod
        elif loc == APPLY_DEX:
            self.aff_abils.dex = a.dex + mod
        elif loc == APPLY_INT:
            self.aff_abils.intel = a.intel + mod
        elif loc == APPLY_WIS:
            self.aff_abils.wis = a.wis + mod
        elif loc == APPLY_CON:
            self.aff_abils.con = a.con + mod
        elif loc == APPLY_CHA:
            self.aff_abils.cha = a.cha + mod
        elif loc == APPLY_AGE:
            self.time.birth = self.time.birth - mod * SECS_PER_MUD_YEAR
        elif loc == APPLY_CHAR_WEIGHT:
            self.weight = self.weight + mod
        elif loc == APPLY_CHAR_HEIGHT:
            self.height = self.height + mod
        elif loc in (APPLY_MANA, APPLY_KI):
            self.max_ki = self.max_ki + mod
        elif loc == APPLY_HIT:
            self.max_hit = self.max_hit + mod
        elif loc == APPLY_MOVE:
            self.max_move = self.max_move + mod
        elif loc == APPLY_AC:
            self.armor = self.armor + mod
        elif loc == APPLY_ACCURACY:
            self.accuracy = self.accuracy + mod
        elif loc == APPLY_REGEN:
            self.regen = self.regen + mod
        elif loc == APPLY_TRAIN:
            self.asb = self.asb + mod
        elif loc == APPLY_LIFEMAX:
            self.lifebonus = self.lifebonus + mod
        elif loc == APPLY_TURN_LEVEL:
            self.tlevel = self.tlevel + mod
        elif loc == APPLY_SKILL:
            skill = Skill.by_id(spec)  # (a number that's no skill changes nothing a character keeps)
            if skill is not None:
                self.set_skill_mod(skill, self.skill_mod(skill) + mod)
        elif loc == APPLY_ALL_STATS:
            self._add_to_all_abilities(mod)
        elif (
            loc
            in (
                APPLY_NONE,
                APPLY_CLASS,  # ??? GET_CLASS(ch) += mod
                APPLY_LEVEL,  # ??? GET_LEVEL(ch) += mod
                APPLY_GOLD,
                APPLY_EXP,
                APPLY_DAMAGE,  # the damage mod it adjusted no longer exists
                APPLY_UNUSED3,
                APPLY_UNUSED4,
                APPLY_RACE,  # ??? GET_RACE(ch) += mod
                APPLY_FORTITUDE,
                APPLY_REFLEX,
                APPLY_WILL,
                APPLY_FEAT,
                APPLY_ALLSAVES,
                APPLY_RESISTANCE,
            )
            or APPLY_SPELL_LVL_0 <= loc <= APPLY_SPELL_LVL_9
        ):
            pass
        else:
            mud_log("SYSERR: Unknown apply adjust {:d} attempt ({}, affect_modify).", loc, "src/entities/affect.cpp")

    def _add_to_all_abilities(self: Character, mod: int) -> None:
        a = self.aff_abils
        self.aff_abils.str = a.str + mod
        self.aff_abils.intel = a.intel + mod
        self.aff_abils.wis = a.wis + mod
        self.aff_abils.dex = a.dex + mod
        self.aff_abils.con = a.con + mod
        self.aff_abils.cha = a.cha + mod

    def _equipment_affects(self: Character, add: bool) -> None:
        for i in range(NUM_WEARS):
            obj = self.worn[i]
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
            changes = [(0, APPLY_NONE)]
        else:
            changes = [
                (m, loc)
                for m, loc in (
                    (str_, APPLY_STR),
                    (con, APPLY_CON),
                    (intel, APPLY_INT),
                    (agl, APPLY_DEX),
                    (spd, APPLY_CHA),
                    (wis, APPLY_WIS),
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
            if af.location == APPLY_NONE and af.bitvector == flag:
                self.remove_affect(af)


class AffectsTemplate:
    __slots__ = ()

    def has_affect_setting(self: MobTemplate, flag: AffFlag) -> bool:
        from dbat.consts import APPLY_NONE

        return any(af.location == APPLY_NONE and af.bitvector == flag for af in self.affected)
