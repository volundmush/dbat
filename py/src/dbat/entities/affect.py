"""Affects, as libs/dbat/src/entities/affect.cpp: what a character's spells, skills and equipment add to it."""

from __future__ import annotations

from dbat.consts import (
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
    NUM_FEATS_DEFINED,
    NUM_WEARS,
    SECS_PER_MUD_YEAR,
    SKILL_TABLE_SIZE,
    AffFlag,
)
from dbat.entities import Character
from dbat.entities.accessors import (
    char_affects,
    char_get_tlevel,
    char_set_aff_abils_cha,
    char_set_aff_abils_con,
    char_set_aff_abils_dex,
    char_set_aff_abils_intel,
    char_set_aff_abils_str,
    char_set_aff_abils_wis,
    char_set_tlevel,
)
from dbat.entities.character_utils import (
    char_get_skills_mod,
    char_reset_aff_abils,
    char_set_skills_mod,
    char_unlink_from_affect_list,
)
from dbat.entities.flags import set_flag
from dbat.races import Race
from dbat.skills import Ability, Skill
from dbat.structs import GameWorld, affected_type
from dbat.util.log import mud_log

__all__ = [
    "affect_checked_specific",
    "affect_from_char",
    "affect_is_loadable",
    "affect_join",
    "affect_modify",
    "affect_modify_ar",
    "affect_remove",
    "affect_to_char",
    "affect_total",
    "affected_by_spell",
]


def _add_all(ch: Character, mod: int) -> None:
    a = ch.aff_abils
    char_set_aff_abils_str(ch, a.str + mod)
    char_set_aff_abils_intel(ch, a.intel + mod)
    char_set_aff_abils_wis(ch, a.wis + mod)
    char_set_aff_abils_dex(ch, a.dex + mod)
    char_set_aff_abils_con(ch, a.con + mod)
    char_set_aff_abils_cha(ch, a.cha + mod)


def aff_apply_modify(g: GameWorld, ch: Character, loc: int, mod: int, spec: int, msg: str) -> None:
    a = ch.aff_abils
    if loc == APPLY_STR:
        char_set_aff_abils_str(ch, a.str + mod)
    elif loc == APPLY_DEX:
        char_set_aff_abils_dex(ch, a.dex + mod)
    elif loc == APPLY_INT:
        char_set_aff_abils_intel(ch, a.intel + mod)
    elif loc == APPLY_WIS:
        char_set_aff_abils_wis(ch, a.wis + mod)
    elif loc == APPLY_CON:
        char_set_aff_abils_con(ch, a.con + mod)
    elif loc == APPLY_CHA:
        char_set_aff_abils_cha(ch, a.cha + mod)
    elif loc == APPLY_AGE:
        ch.time.birth = ch.time.birth - mod * SECS_PER_MUD_YEAR
    elif loc == APPLY_CHAR_WEIGHT:
        ch.weight = ch.weight + mod
    elif loc == APPLY_CHAR_HEIGHT:
        ch.height = ch.height + mod
    elif loc in (APPLY_MANA, APPLY_KI):
        ch.max_ki = ch.max_ki + mod
    elif loc == APPLY_HIT:
        ch.max_hit = ch.max_hit + mod
    elif loc == APPLY_MOVE:
        ch.max_move = ch.max_move + mod
    elif loc == APPLY_AC:
        ch.armor = ch.armor + mod
    elif loc == APPLY_ACCURACY:
        ch.accuracy = ch.accuracy + mod
    elif loc == APPLY_REGEN:
        ch.regen = ch.regen + mod
    elif loc == APPLY_TRAIN:
        ch.asb = ch.asb + mod
    elif loc == APPLY_LIFEMAX:
        ch.lifebonus = ch.lifebonus + mod
    elif loc == APPLY_TURN_LEVEL:
        char_set_tlevel(g, ch, char_get_tlevel(g, ch) + mod)
    elif loc == APPLY_SKILL:
        skill = Skill.by_id(spec)  # (a number that's no skill changes nothing a character keeps)
        if skill is not None:
            char_set_skills_mod(ch, skill, char_get_skills_mod(ch, skill) + mod)
    elif loc == APPLY_ALL_STATS:
        _add_all(ch, mod)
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


def affect_checked_specific(location: int, specific: int) -> int:
    """An affect's specific (the skill or feat it changes), or 0 where its location takes none or it's out of
    range."""
    if location == APPLY_SKILL and 0 <= specific < SKILL_TABLE_SIZE:
        return specific
    if location == APPLY_FEAT and 0 <= specific < NUM_FEATS_DEFINED:
        return specific
    return 0


def affect_is_loadable(af: affected_type) -> bool:
    """Whether a saved affect is one that can be: a skill or spell there is, an affect bit there is, a location there
    is, and a modifier too small to overflow a stat."""
    max_loaded_modifier = 100000000  # far past any real one, and too small to overflow a stat
    return (
        af.type is not None
        and af.bitvector.bit < AffFlag.count()
        and 0 <= af.location <= APPLY_ALL_STATS
        and abs(af.modifier) <= max_loaded_modifier
    )


def affect_modify(g: GameWorld, ch: Character, loc: int, mod: int, spec: int, bitv: AffFlag, add: bool) -> None:
    if bitv != AffFlag.INFRAVISION or ch.race is not Race.ANDROID:
        set_flag(ch, bitv, add)
    if not add:
        mod = -mod
    aff_apply_modify(g, ch, loc, mod, spec, "affect_modify")


def affect_modify_ar(g: GameWorld, ch: Character, loc: int, mod: int, spec: int, bitv: AffFlag, add: bool) -> None:
    """An object's affect: every bit the object sets, those past the affects too, as the file had them."""
    for n in range(FLAG_BITS):
        if bitv.has_bit(n) and (n != AffFlag.INFRAVISION.bit or ch.race is not Race.ANDROID):
            ch.affected_by = ch.affected_by.with_bit(n, add)
    if not add:
        mod = -mod
    aff_apply_modify(g, ch, loc, mod, spec, "affect_modify_ar")


def _equipment_affects(g: GameWorld, ch: Character, add: bool) -> None:
    for i in range(NUM_WEARS):
        obj = ch.equipment[i]
        if obj is not None:
            for j in range(MAX_OBJ_AFFECT):
                af = obj.affected[j]
                affect_modify_ar(g, ch, af.location, af.modifier, af.specific, obj.bitvector, add)


def affect_total(g: GameWorld, ch: Character) -> None:
    """Takes away everything the character is affected by, restores its real abilities, and affects it all again."""
    _equipment_affects(g, ch, False)
    for a in ch.affected:
        affect_modify(g, ch, a.location, a.modifier, a.specific, a.bitvector, False)
    char_reset_aff_abils(ch)
    _equipment_affects(g, ch, True)
    for a in ch.affected:
        affect_modify(g, ch, a.location, a.modifier, a.specific, a.bitvector, True)

    # Make certain values are between 0..100, not < 0 and not > 100!
    b, a = ch.bonuses, ch.aff_abils
    char_set_aff_abils_str(ch, max(0, min(a.str, 70 if b[BONUS_WIMP] > 0 else 100)))
    char_set_aff_abils_intel(ch, max(0, min(a.intel, 70 if b[BONUS_DULL] > 0 else 100)))
    char_set_aff_abils_wis(ch, max(0, min(a.wis, 70 if b[BONUS_FOOLISH] > 0 else 100)))
    char_set_aff_abils_cha(ch, max(0, min(a.cha, 70 if b[BONUS_SLOW] > 0 else 100)))
    char_set_aff_abils_dex(ch, max(0, min(a.dex, 70 if b[BONUS_CLUMSY] > 0 else 100)))
    char_set_aff_abils_con(ch, max(0, min(a.con, 70 if b[BONUS_FRAIL] > 0 else 100)))


def affect_to_char(g: GameWorld, ch: Character, af: affected_type) -> None:
    """Adds a copy of af to ch's affects, newest first, and applies it."""
    if not ch.affected:
        g.affect_list.add(ch.id, ch)
    added = affected_type(
        type=af.type,
        duration=af.duration,
        modifier=af.modifier,
        location=af.location,
        specific=af.specific,
        bitvector=af.bitvector,
    )
    ch.affected.insert(0, added)
    affect_modify(g, ch, af.location, af.modifier, af.specific, af.bitvector, True)
    affect_total(g, ch)


def affect_remove(g: GameWorld, ch: Character, af: affected_type) -> None:
    """Removes af, one of ch's own affects (the object itself), and takes its effect away."""
    i = next((n for n, a in enumerate(ch.affected) if a is af), None)
    if i is None:
        mud_log("SYSERR: Assertion failed at affect_remove()!")  # the C++'s core_dump()
        return
    affect_modify(g, ch, af.location, af.modifier, af.specific, af.bitvector, False)
    del ch.affected[i]
    affect_total(g, ch)
    if not ch.affected:
        char_unlink_from_affect_list(g, ch)


def affect_from_char(g: GameWorld, ch: Character, type_: Ability) -> None:
    """Calls affect_remove() with every affect of ch's of spelltype type_."""
    for hjp in list(ch.affected):
        if hjp.type == type_:
            affect_remove(g, ch, hjp)


def affected_by_spell(ch: Character, type_: Ability) -> bool:
    """Whether ch is affected by a spell (SPELL_XXX)."""
    return any(hjp.type == type_ for hjp in ch.affected)


def affect_join(
    g: GameWorld, ch: Character, af: affected_type, add_dur: bool, avg_dur: bool, add_mod: bool, avg_mod: bool
) -> None:
    """af added to ch, in place of the first affect of the same type, location and specific (af's duration and
    modifier first added to or averaged with that one's, as asked)."""
    for hjp in list(char_affects(ch)):
        if hjp.type == af.type and hjp.location == af.location and hjp.specific == af.specific:
            if add_dur:
                af.duration += hjp.duration
            if avg_dur:
                af.duration = af.duration // 2
            if add_mod:
                af.modifier += hjp.modifier
            if avg_mod:
                af.modifier = af.modifier // 2
            affect_remove(g, ch, hjp)
            affect_to_char(g, ch, af)
            return
    affect_to_char(g, ch, af)
