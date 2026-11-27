"""Character accessors with logic in them, as libs/dbat/src/entities/character_utils.cpp: so far what loading and
saving use. (One-line accessors aren't ported: the field is read or written, PYTHON_PORT.md §9.1.)"""

from __future__ import annotations

import copy

from dbat.consts import (
    RACE_ANDROID,
    RACE_ANIMAL,
    RACE_HOSHIJIN,
    RACE_HUMAN,
    RACE_ICER,
    RACE_KONATSU,
    RACE_MAJIN,
    RACE_OGRE,
    RACE_SAIBA,
    RACE_SAIYAN,
    RACE_SERPENT,
    RACE_SPIRIT,
    RACE_TRUFFLE,
    SIZE_FINE,
    SIZE_LARGE,
    SIZE_MEDIUM,
    SIZE_SMALL,
    SIZE_TINY,
    SKILL_FIRST,
    SKILL_LANG_COMMON,
    SKILL_TABLE_SIZE,
    aff_flag,
    mob_flag,
)
from dbat.structs import GameWorld, char_data, mob_index_data
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, int64
from dbat.vnum import mob_vnum
lazy from dbat.systems.races import race_current_form

__all__ = [
    "char_by_id",
    "char_get_class",
    "char_get_level",
    "char_get_original",
    "char_get_skills_base",
    "char_get_speaking",
    "char_is_android",
    "char_is_hoshijin",
    "char_is_human",
    "char_is_humanoid",
    "char_is_icer",
    "char_is_konatsu",
    "char_is_majin",
    "char_is_npc",
    "char_is_saiyan",
    "char_is_truffle",
    "char_mob_set",
    "char_reset_aff_abils",
    "char_set_speaking",
    "clampHealth",
    "getCurKI",
    "getCurPL",
    "getCurST",
    "getEffMaxPL",
    "getMaxKI",
    "getMaxPL",
    "getMaxST",
    "mob_index_of",
    "mob_proto_of",
    "race_get_size",
]


def clampHealth(val: float) -> float:
    """val held to 0 to 1, NaN as 0 (utils.hpp)."""
    if val < 0.0:
        return 0.0
    if val > 1.0:
        return 1.0
    if val != val:
        return 0.0
    return val


def char_is_npc(ch: char_data) -> bool:
    """No player_specials is what makes a character an NPC."""
    return ch.player_specials is None


def char_by_id(g: GameWorld, id_: int) -> char_data | None:
    return g.characters.find(id_)


def char_get_original(g: GameWorld, ch: char_data) -> char_data | None:
    return char_by_id(g, ch.original_uid) if ch.original_uid else None


def char_get_level(ch: char_data) -> int:
    return ch.level + ch.level_adj + ch.race_level


def char_get_class(ch: char_data) -> int:
    return ch.chclass if ch.chclass else 0


def char_is_human(ch: char_data) -> bool:
    return ch.race == RACE_HUMAN


def char_is_saiyan(ch: char_data) -> bool:
    return ch.race == RACE_SAIYAN


def char_is_icer(ch: char_data) -> bool:
    return ch.race == RACE_ICER


def char_is_konatsu(ch: char_data) -> bool:
    return ch.race == RACE_KONATSU


def char_is_android(ch: char_data) -> bool:
    return ch.race == RACE_ANDROID


def char_is_majin(ch: char_data) -> bool:
    return ch.race == RACE_MAJIN


def char_is_truffle(ch: char_data) -> bool:
    return ch.race == RACE_TRUFFLE


def char_is_hoshijin(ch: char_data) -> bool:
    return ch.race == RACE_HOSHIJIN


def char_is_serpent(ch: char_data) -> bool:
    return ch.race == RACE_SERPENT


def char_is_animal(ch: char_data) -> bool:
    return ch.race == RACE_ANIMAL


def char_is_humanoid(ch: char_data) -> bool:
    return not char_is_serpent(ch) and not char_is_animal(ch)


def race_get_size(r_id: int) -> int:
    match r_id:
        case _ if r_id == RACE_ANIMAL:
            return SIZE_FINE
        case _ if r_id in (RACE_SAIBA, RACE_OGRE):
            return SIZE_LARGE
        case _ if r_id == RACE_SPIRIT:
            return SIZE_TINY
        case _ if r_id == RACE_TRUFFLE:
            return SIZE_SMALL
        case _:
            return SIZE_MEDIUM


def char_get_speaking(ch: char_data) -> int:
    return ch.player_specials.speaking if ch.player_specials is not None else SKILL_LANG_COMMON


def char_set_speaking(ch: char_data, v: int) -> None:
    if ch.player_specials is not None:
        ch.player_specials.speaking = v


def char_mob_set(ch: char_data, flag: mob_flag, on: bool) -> None:
    """mob_flag_write(ch, flag, false, on): an NPC's mob flag; a player's only for isnpc (not ported: no player
    has it set)."""
    if char_is_npc(ch):
        ch.mob_flags.set(flag, on)
        return
    if flag is mob_flag.isnpc:
        raise NotImplementedError("mob_flag::isnpc on a player (player_flag::dontset, quirk): P2h")


def char_reset_aff_abils(ch: char_data) -> None:
    """The affected abilities made a copy of the real ones."""
    ch.aff_abils = copy.copy(ch.real_abils)


def char_get_skills_base(ch: char_data, i: int) -> int:
    """Skill i's base, 0 for an NPC or one not set."""
    if char_is_npc(ch) or ch.player_specials is None or not SKILL_FIRST <= i < SKILL_TABLE_SIZE:
        return 0
    skill = ch.player_specials.skills.get(i & 0xFFFF)
    return skill.base if skill is not None else 0


def mob_proto_of(g: GameWorld, vnum: mob_vnum | None) -> char_data | None:
    return g.mob_proto.find(vnum) if vnum is not None else None


def mob_index_of(g: GameWorld, vnum: mob_vnum | None) -> mob_index_data | None:
    return g.mob_index.find(vnum) if vnum is not None else None


# ---- power level, ki and stamina ----
# A form's mult is a long double: (bonus + base) * mult is worked out in 80 bits (long_double_times), where a
# Python float would lose an int64's low bits.


def _base_pl(ch: char_data) -> int:
    return ch.basepl


def getEffBasePL(g: GameWorld, ch: char_data) -> int:
    original = char_get_original(g, ch)
    if original is not None:
        return getEffBasePL(g, original)
    if ch.clones:
        return cdiv(_base_pl(ch), ch.clones + 1)
    return _base_pl(ch)


def getMaxPLTrans(g: GameWorld, ch: char_data) -> int:
    form = race_current_form(g, ch)
    if form.flag is not None:
        total = int64(int(long_double_times(form.bonus + getEffBasePL(g, ch), form.mult)))
    else:
        total = int64(int(long_double_times(getEffBasePL(g, ch), form.mult)))
    return int64(total + ch.max_hit)


def getMaxPL(g: GameWorld, ch: char_data) -> int:
    total = getMaxPLTrans(g, ch)
    if ch.kaioken > 0:
        total += cdiv(total, 10) * ch.kaioken
    if ch.affected_by.test(aff_flag.metamorph):
        total = int64(int(total + total * 0.6))
    return total


def getEffMaxPL(g: GameWorld, ch: char_data) -> int:
    maxpl = getMaxPL(g, ch)
    if char_is_npc(ch):
        return maxpl
    raise NotImplementedError("a player's speednar(): P2h")


def getCurPL(g: GameWorld, ch: char_data) -> int:
    health = clampHealth(ch.health)
    if ch.suppression > 0:
        return int64(int(getEffMaxPL(g, ch) * min(health, ch.suppression / 100)))
    return int64(int(getEffMaxPL(g, ch) * health))


def getEffBaseKI(g: GameWorld, ch: char_data) -> int:
    original = char_get_original(g, ch)
    if original is not None:
        return getEffBaseKI(g, original)
    if ch.clones:
        return cdiv(ch.baseki, ch.clones + 1)
    return ch.baseki


def getMaxKI(g: GameWorld, ch: char_data) -> int:
    form = race_current_form(g, ch)
    if form.flag is not None:
        total = int64(int(long_double_times(form.bonus + getEffBaseKI(g, ch), form.mult)))
    else:
        total = getEffBaseKI(g, ch)
    return int64(total + ch.max_ki)


def getCurKI(g: GameWorld, ch: char_data) -> int:
    return int64(int(getMaxKI(g, ch) * clampHealth(ch.energy)))


def getEffBaseST(g: GameWorld, ch: char_data) -> int:
    original = char_get_original(g, ch)
    if original is not None:
        return getEffBaseST(g, original)
    if ch.clones:
        return cdiv(ch.basest, ch.clones + 1)
    return ch.basest


def getMaxST(g: GameWorld, ch: char_data) -> int:
    form = race_current_form(g, ch)
    if form.flag is not None:
        total = int64(int(long_double_times(form.bonus + getEffBaseST(g, ch), form.mult)))
    else:
        total = getEffBaseST(g, ch)
    return int64(total + ch.max_move)


def getCurST(g: GameWorld, ch: char_data) -> int:
    return int64(int(getMaxST(g, ch) * clampHealth(ch.stamina)))
