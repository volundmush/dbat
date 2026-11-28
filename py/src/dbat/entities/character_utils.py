"""Character accessors with logic in them, as libs/dbat/src/entities/character_utils.cpp: so far what loading and
saving use. (One-line accessors aren't ported: the field is read or written, PYTHON_PORT.md §9.1.)"""

from __future__ import annotations

import copy

from dbat.consts import (
    ADMLVL_IMMORT,
    CLASS_ANDSIX,
    CLASS_BARDOCK,
    CLASS_BLACKGUARD,
    CLASS_DABURA,
    CLASS_DRAGON_DISCIPLE,
    CLASS_DUELIST,
    CLASS_DWARVEN_DEFENDER,
    CLASS_ELDRITCH_KNIGHT,
    CLASS_GINYU,
    CLASS_HIEROPHANT,
    CLASS_HORIZON_WALKER,
    CLASS_JINTO,
    CLASS_KABITO,
    CLASS_KRANE,
    CLASS_KURZAK,
    CLASS_LOREMASTER,
    CLASS_MYSTIC_THEURGE,
    CLASS_NAIL,
    CLASS_PICCOLO,
    CLASS_ROSHI,
    CLASS_SHADOWDANCER,
    CLASS_TAPION,
    CLASS_THAUMATURGIST,
    CLASS_TSUNA,
    CON_PLAYING,
    INTRO_FILE,
    LOG_BRF,
    NUM_WEARS,
    POS_SLEEPING,
    RACE_ANDROID,
    RACE_ANIMAL,
    RACE_ARLIAN,
    RACE_BIO,
    RACE_DEMON,
    RACE_DRAGON,
    RACE_HALFBREED,
    RACE_HOSHIJIN,
    RACE_HUMAN,
    RACE_ICER,
    RACE_KAI,
    RACE_KANASSAN,
    RACE_KONATSU,
    RACE_MAJIN,
    RACE_MUTANT,
    RACE_NAMEK,
    RACE_OGRE,
    RACE_SAIBA,
    RACE_SAIYAN,
    RACE_SERPENT,
    RACE_SPIRIT,
    RACE_TRUFFLE,
    SENSE_FILE,
    SEX_MALE,
    SIZE_FINE,
    SIZE_LARGE,
    SIZE_MEDIUM,
    SIZE_SMALL,
    SIZE_TINY,
    SKILL_FIRST,
    SKILL_LANG_COMMON,
    SKILL_TABLE_SIZE,
    admin_flag,
    admin_level_names,
    aff_flag,
    body_part,
    extra_flag,
    mob_flag,
    pc_race_types,
    player_flag,
    pref_flag,
    race_names,
    room_flag,
)
from dbat.entities.accessors import char_by_id, char_get_invis_level, char_set_conditions, ps_of
from dbat.entities.room_utils import room_flagged, room_is_light
from dbat.flag_set import flag_from_index, flag_set
from dbat.structs import GameWorld, alias_data, char_data, mob_index_data, obj_data, skill_data
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, int8, int64
from dbat.util.formatting import Formattable, str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import str_eq_nocase
from dbat.vnum import mob_vnum, raw_or_none, room_vnum
lazy from dbat.systems.races import race_current_form

__all__ = [
    "MOON_TIMECHECK",
    "admin_set",
    "char_adm_flagged",
    "char_aff_flagged",
    "char_aff_set",
    "char_aliases",
    "char_body_flagged",
    "char_body_set",
    "char_by_id",
    "char_can_carry_n",
    "char_can_see",
    "char_can_see_obj",
    "char_ether_stream",
    "char_get_carried_by",
    "char_get_carrying",
    "char_get_class",
    "char_get_class_ranks",
    "char_get_level",
    "char_get_mob_spec",
    "char_get_mob_vnum",
    "char_get_name",
    "char_get_original",
    "char_get_player_flags",
    "char_get_pref",
    "char_get_racial_pref",
    "char_get_skill",
    "char_get_skills_base",
    "char_get_skills_mod",
    "char_get_skills_perf",
    "char_get_speaking",
    "char_get_suppressed",
    "char_get_user",
    "char_has_genome",
    "char_has_moon",
    "char_hmhr",
    "char_hshr",
    "char_hssh",
    "char_in_arena",
    "char_is_android",
    "char_is_andsix",
    "char_is_animal",
    "char_is_arlian",
    "char_is_awake",
    "char_is_bardock",
    "char_is_bio",
    "char_is_blackguard",
    "char_is_dabura",
    "char_is_dead",
    "char_is_demon",
    "char_is_dragon",
    "char_is_dragon_disciple",
    "char_is_duelist",
    "char_is_dwarven_defender",
    "char_is_eldritch_knight",
    "char_is_evil",
    "char_is_ginyu",
    "char_is_good",
    "char_is_halfbreed",
    "char_is_hierophant",
    "char_is_horizon_walker",
    "char_is_hoshijin",
    "char_is_human",
    "char_is_humanoid",
    "char_is_icer",
    "char_is_jinto",
    "char_is_kabito",
    "char_is_kai",
    "char_is_kanassan",
    "char_is_konatsu",
    "char_is_krane",
    "char_is_kurzak",
    "char_is_loremaster",
    "char_is_majin",
    "char_is_mob",
    "char_is_mutant",
    "char_is_mystic_theurge",
    "char_is_nail",
    "char_is_namek",
    "char_is_neutral",
    "char_is_npc",
    "char_is_piccolo",
    "char_is_roshi",
    "char_is_saiyan",
    "char_is_serpent",
    "char_is_shadowdancer",
    "char_is_tapion",
    "char_is_thaumaturgist",
    "char_is_transformed",
    "char_is_truffle",
    "char_is_tsuna",
    "char_mafe",
    "char_mob_flagged",
    "char_mob_set",
    "char_moon_ok",
    "char_pers",
    "char_plr_flagged",
    "char_plr_set",
    "char_prf_flagged",
    "char_prf_set",
    "char_reset_aff_abils",
    "char_set_carried_by",
    "char_set_carrying",
    "char_set_ki",
    "char_set_skills_base",
    "char_set_skills_mod",
    "char_set_skills_perf",
    "char_set_speaking",
    "char_set_suppressed",
    "char_true_race_name",
    "char_unlink_from_affect_list",
    "circle_follow",
    "clampHealth",
    "decCurHealth",
    "decCurKI",
    "decCurST",
    "gainBaseKI",
    "gainBasePL",
    "gainBaseST",
    "getCurCarriedWeight",
    "getCurKI",
    "getCurPL",
    "getCurST",
    "getEffBaseKI",
    "getEffBasePL",
    "getEffBaseST",
    "getEffMaxPL",
    "getMaxCarryWeight",
    "getMaxKI",
    "getMaxPL",
    "getMaxPLTrans",
    "getMaxST",
    "get_i_name",
    "incCurHealthPercent",
    "incCurKIPercent",
    "incCurSTPercent",
    "introd_calc",
    "isFullHealth",
    "isFullKI",
    "isFullST",
    "juggleRaceName",
    "mob_index_of",
    "mob_proto_of",
    "obj_fname_for",
    "obj_shortdesc_for",
    "race_get_size",
    "read_sense_memory",
    "restoreHealth",
    "restoreKI",
    "restoreST",
    "restoreVitals",
    "room_planet_zenith",
    "send_to_char",
    "send_to_imm",
    "senseCreate",
    "speednar",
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


def _has_skills(ch: char_data, i: int) -> bool:
    return not char_is_npc(ch) and ch.player_specials is not None and SKILL_FIRST <= i < SKILL_TABLE_SIZE


def _skill_of(ch: char_data, i: int) -> skill_data:
    """Skill i's values (a copy, as the C++ returns one), all 0 for one not set or an NPC."""
    if not _has_skills(ch, i):
        return skill_data()
    assert ch.player_specials is not None
    found = ch.player_specials.skills.get(i & 0xFFFF)
    return copy.copy(found) if found is not None else skill_data()


def _change_skill(ch: char_data, i: int, field: str, v: int) -> None:
    """Changes skill i's field, dropping the skill once nothing is set."""
    if not _has_skills(ch, i):
        return
    assert ch.player_specials is not None
    skills = ch.player_specials.skills
    key = i & 0xFFFF
    s = skills.get(key)
    if s is None:
        s = skills[key] = skill_data()
    setattr(s, field, v)
    if not s.base and not s.mod and not s.perf:
        del skills[key]


def char_get_skills_base(ch: char_data, i: int) -> int:
    return _skill_of(ch, i).base


def char_get_skills_mod(ch: char_data, i: int) -> int:
    return _skill_of(ch, i).mod


def char_get_skills_perf(ch: char_data, i: int) -> int:
    return _skill_of(ch, i).perf


def char_set_skills_base(ch: char_data, i: int, v: int) -> None:
    _change_skill(ch, i, "base", int8(v))


def char_set_skills_mod(ch: char_data, i: int, v: int) -> None:
    _change_skill(ch, i, "mod", int8(v))


def char_set_skills_perf(ch: char_data, i: int, v: int) -> None:
    _change_skill(ch, i, "perf", int8(v))


def char_get_name(ch: char_data) -> str:
    """An NPC's short description, a PC's name."""
    return ch.short_descr if char_is_npc(ch) else ch.name


def char_get_user(ch: char_data) -> str:
    """The account the character's connection is logged in to, or "NOUSER"."""
    if ch.desc is not None and ch.desc.acct.user:
        return ch.desc.acct.user
    return "NOUSER"


def char_plr_flagged(ch: char_data, flag: player_flag) -> bool:
    return ch.player_specials is not None and ch.player_specials.player_flags.test(flag)


def char_aff_set(ch: char_data, flag: aff_flag, on: bool) -> None:
    ch.affected_by.set(flag, on)


def char_get_player_flags(g: GameWorld, ch: char_data) -> flag_set[player_flag]:
    """A PC's player flags; an NPC's read as none (and what's written to them is lost, as the C++'s static is)."""
    ps = ps_of(g, ch, "player_flags")
    return ps.player_flags if ps is not None else flag_set(player_flag)


def char_get_pref(g: GameWorld, ch: char_data) -> flag_set[pref_flag]:
    """A PC's preferences; an NPC's read as none (and what's written to them is lost)."""
    ps = ps_of(g, ch, "pref")
    return ps.pref if ps is not None else flag_set(pref_flag)


def char_get_racial_pref(ch: char_data) -> int:
    return ch.player_specials.racial_pref if ch.player_specials is not None else 0


def char_aliases(g: GameWorld, ch: char_data) -> list[alias_data] | None:
    ps = ps_of(g, ch, "aliases")
    return ps.aliases if ps is not None else None


def char_set_ki(ch: char_data, v: int) -> None:
    """Does nothing: the C++'s is empty."""


def char_get_suppressed(ch: char_data) -> int:
    return 0


def char_set_suppressed(ch: char_data, v: int) -> None:
    """Does nothing: the C++'s is empty."""


def char_is_mob(g: GameWorld, ch: char_data) -> bool:
    """An NPC with a prototype (a prototype goes only after every copy of it)."""
    return char_is_npc(ch) and ch.nr is not None


def char_get_mob_vnum(g: GameWorld, mob: char_data) -> mob_vnum | None:
    return mob.nr if char_is_mob(g, mob) else None


def char_unlink_from_affect_list(g: GameWorld, ch: char_data) -> None:
    g.affect_list.remove(ch.id, ch)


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


def getMaxCarryWeight(g: GameWorld, ch: char_data) -> int:
    return max(1, cdiv(getMaxPL(g, ch), 200) + ch.aff_abils.str * 50)


def _getCurGearWeight(ch: char_data) -> int:
    total_weight = 0
    for i in range(NUM_WEARS):
        eq = ch.equipment[i]
        if eq is not None:
            total_weight += eq.weight
    return total_weight


def getCurCarriedWeight(ch: char_data) -> int:
    return _getCurGearWeight(ch) + ch.carry_weight


# speednar()'s steps: the share of what ch can carry that they carry, down to the step at or below it
_SPEEDNAR_STEPS = (0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60, 0.55, 0.50, 0.45, 0.40, 0.35, 0.30, 0.25, 0.20,
                   0.15, 0.10, 0.05, 0.01)  # fmt: skip


def speednar(g: GameWorld, ch: char_data) -> float:
    """How much of their power ch's load takes away: 1.0 at what they can carry, in steps of 0.05 below it."""
    carried = getCurCarriedWeight(ch)
    can_carry = getMaxCarryWeight(g, ch)
    if carried >= can_carry:
        return 1.0
    for step in _SPEEDNAR_STEPS:
        if carried >= can_carry * step:
            return step
    return 0.0


def getEffMaxPL(g: GameWorld, ch: char_data) -> int:
    maxpl = getMaxPL(g, ch)
    if char_is_npc(ch):
        return maxpl
    snar = speednar(g, ch)
    return int64(int(maxpl * (1.0 - snar)))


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


def char_get_class_ranks(ch: char_data, whichclass: int) -> int:
    """quirk: every class's ranks are the character's level."""
    return char_get_level(ch)


def char_aff_flagged(ch: char_data, flag: aff_flag) -> bool:
    return ch.affected_by.test(flag)


def char_plr_set(ch: char_data, flag: player_flag, on: bool) -> None:
    if ch.player_specials is not None:
        ch.player_specials.player_flags.set(flag, on)


def char_is_good(ch: char_data) -> bool:
    return ch.alignment >= 50


def char_is_evil(ch: char_data) -> bool:
    return ch.alignment <= -50


def char_is_neutral(ch: char_data) -> bool:
    return not char_is_good(ch) and not char_is_evil(ch)


def char_is_andsix(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_ANDSIX


def char_is_bardock(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_BARDOCK


def char_is_dabura(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_DABURA


def char_is_ginyu(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_GINYU


def char_is_jinto(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_JINTO


def char_is_kabito(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_KABITO


def char_is_krane(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_KRANE


def char_is_kurzak(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_KURZAK


def char_is_nail(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_NAIL


def char_is_piccolo(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_PICCOLO


def char_is_roshi(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_ROSHI


def char_is_tapion(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_TAPION


def char_is_tsuna(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_TSUNA


def char_is_blackguard(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_BLACKGUARD) > 0


def char_is_dragon_disciple(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_DRAGON_DISCIPLE) > 0


def char_is_duelist(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_DUELIST) > 0


def char_is_dwarven_defender(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_DWARVEN_DEFENDER) > 0


def char_is_eldritch_knight(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_ELDRITCH_KNIGHT) > 0


def char_is_hierophant(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_HIEROPHANT) > 0


def char_is_horizon_walker(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_HORIZON_WALKER) > 0


def char_is_loremaster(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_LOREMASTER) > 0


def char_is_mystic_theurge(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_MYSTIC_THEURGE) > 0


def char_is_shadowdancer(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_SHADOWDANCER) > 0


def char_is_thaumaturgist(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_THAUMATURGIST) > 0


def send_to_char(g: GameWorld, ch: char_data, fmt: str, *args: Formattable) -> int:
    """Sends ch the text (formatted as str_format() formats it, if there are args): nothing for a character with no
    descriptor. Writing to a descriptor is networking (P4)."""
    text = str_format(fmt, *args) if args else fmt
    if ch.desc is not None and text:
        from dbat.net.output import write_to_output

        return write_to_output(g, ch.desc, text)
    return 0


def char_get_skill(ch: char_data, i: int) -> int:
    return char_get_skills_base(ch, i) + char_get_skills_mod(ch, i)


def char_body_set(ch: char_data, where: int, on: bool) -> None:
    part = flag_from_index(body_part, where)
    if part is not None:
        ch.bodyparts.set(part, on)


def char_body_flagged(ch: char_data, where: int) -> bool:
    part = flag_from_index(body_part, where)
    return part is not None and ch.bodyparts.test(part)


def char_mob_flagged(ch: char_data, flag: mob_flag) -> bool:
    return char_is_npc(ch) and ch.mob_flags.test(flag)


def char_is_halfbreed(ch: char_data) -> bool:
    return ch.race == RACE_HALFBREED


def char_is_namek(ch: char_data) -> bool:
    return ch.race == RACE_NAMEK


def char_is_dragon(ch: char_data) -> bool:
    return ch.race == RACE_DRAGON


def char_is_bio(ch: char_data) -> bool:
    return ch.race == RACE_BIO


def char_is_demon(ch: char_data) -> bool:
    return ch.race == RACE_DEMON


def char_prf_flagged(g: GameWorld, ch: char_data, flag: pref_flag) -> bool:
    return char_get_pref(g, ch).test(flag)


def char_prf_set(g: GameWorld, ch: char_data, flag: pref_flag, on: bool) -> None:
    char_get_pref(g, ch).set(flag, on)


def char_get_mob_spec(g: GameWorld, ch: char_data) -> object | None:
    """The special procedure of ch's prototype, if ch is a mob."""
    if not char_is_mob(g, ch):
        return None
    ix = mob_index_of(g, ch.nr)
    assert ix is not None
    return ix.func


def room_planet_zenith(g: GameWorld, room: room_vnum | None) -> bool:
    """(room_utils.cpp) Whether room is on Zenith."""
    if room is None:
        return False
    v = room.value
    return 3400 <= v <= 3599 or 62900 <= v <= 62999 or v == 19600


def char_ether_stream(g: GameWorld, ch: char_data) -> bool:
    """Whether ch is where the ether stream flows (Earth, Aether, Namek or Zenith)."""
    # race_current_form() gets here for characters not in a room, such as saving during logout
    if ch.in_room is None:
        return False
    r = ch.in_room
    return (
        room_flagged(g, r, room_flag.earth)
        or room_flagged(g, r, room_flag.aether)
        or room_flagged(g, r, room_flag.namek)
        or room_planet_zenith(g, r)
    )


def gainBasePL(ch: char_data, amt: int, trans_mult: bool) -> int:
    ch.basepl = ch.basepl + amt
    return ch.basepl


def gainBaseKI(ch: char_data, amt: int, trans_mult: bool) -> int:
    ch.baseki = ch.baseki + amt
    return ch.baseki


def gainBaseST(ch: char_data, amt: int, trans_mult: bool) -> int:
    ch.basest = ch.basest + amt
    return ch.basest


def isFullHealth(ch: char_data) -> bool:
    return ch.health >= 1.0


def isFullKI(ch: char_data) -> bool:
    return ch.energy >= 1.0


def isFullST(ch: char_data) -> bool:
    return ch.stamina >= 1


def restoreHealth(ch: char_data, announce: bool) -> None:
    if not isFullHealth(ch):
        ch.health = 1


def restoreKI(ch: char_data, announce: bool) -> None:
    if not isFullKI(ch):
        ch.energy = 1


def restoreST(ch: char_data, announce: bool) -> None:
    if not isFullST(ch):
        ch.stamina = 1


def restoreVitals(ch: char_data, announce: bool) -> None:
    restoreHealth(ch, announce)
    restoreKI(ch, announce)
    restoreST(ch, announce)


def char_has_genome(ch: char_data, i: int) -> bool:
    return ch.genome[0] == i or ch.genome[1] == i


def MOON_TIMECHECK(g: GameWorld) -> bool:
    """Whether the moon is up: from 21:00 on day 20 until 04:00 on day 22."""
    t = g.time_info
    if t.day == 20:
        return t.hours >= 21
    if t.day == 21:
        return t.hours < 4 or t.hours >= 21
    if t.day == 22:
        return t.hours < 4
    return False


def char_has_moon(g: GameWorld, ch: char_data) -> bool:
    r = ch.in_room
    return (
        room_flagged(g, r, room_flag.vegeta)
        or room_flagged(g, r, room_flag.earth)
        or room_flagged(g, r, room_flag.frigid)
        or room_flagged(g, r, room_flag.aether)
    )


def char_is_transformed(ch: char_data) -> bool:
    return any(
        char_plr_flagged(ch, f)
        for f in (
            player_flag.trans1,
            player_flag.trans2,
            player_flag.trans3,
            player_flag.trans4,
            player_flag.trans5,
            player_flag.trans6,
            player_flag.oozaru,
        )
    )


def _char_oozaru_ok(ch: char_data) -> bool:
    return (
        (char_is_saiyan(ch) or char_is_halfbreed(ch))
        and char_plr_flagged(ch, player_flag.stail)
        and not (char_is_transformed(ch))
    )


def char_moon_ok(g: GameWorld, ch: char_data) -> bool:
    return char_has_moon(g, ch) and MOON_TIMECHECK(g) and _char_oozaru_ok(ch)


# The admin flags each level gives on promotion to it, and takes away on demotion from it
_DEFAULT_ADMIN_FLAGS: tuple[tuple[admin_flag, ...], ...] = (
    (),  # mortal
    (admin_flag.seeinv, admin_flag.seesecret, admin_flag.fullwhere, admin_flag.nopoison, admin_flag.walkanywhere,
     admin_flag.nodamage, admin_flag.nosteal),  # immortal
    (),  # builder
    (admin_flag.allshops, admin_flag.tellall, admin_flag.knowweather, admin_flag.money, admin_flag.eatanything,
     admin_flag.nokeys),  # god
    (),  # vice
    (admin_flag.transall, admin_flag.forcemass, admin_flag.allhouses),  # greater god
    (admin_flag.switchmortal, admin_flag.instantkill, admin_flag.cedit),  # implementor
)  # fmt: skip


def admin_set(g: GameWorld, ch: char_data, value: int) -> None:
    """ch promoted or demoted to admin level value, a level at a time, with each level's flags."""
    from dbat.systems.local_limits import run_autowiz

    orig = ch.admlevel
    if ch.admlevel == value:
        return
    if ch.admlevel < value:  # Promotion
        mudlog(g, LOG_BRF, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True, "{} promoted from {} to {}",
               char_get_name(ch), admin_level_names[ch.admlevel], admin_level_names[value])  # fmt: skip
        while ch.admlevel < value:
            ch.admlevel += 1
            for f in _DEFAULT_ADMIN_FLAGS[ch.admlevel]:
                ch.admflags.set(f, True)
        run_autowiz(g)
        if orig < ADMLVL_IMMORT <= value:
            for f in (pref_flag.log2, pref_flag.holylight, pref_flag.roomflags, pref_flag.autoexit):
                char_prf_set(g, ch, f, True)
        if ch.admlevel >= ADMLVL_IMMORT:
            for i in range(3):
                char_set_conditions(g, ch, i, -1)
            char_prf_set(g, ch, pref_flag.holylight, True)
        return
    # Demotion
    mudlog(g, LOG_BRF, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True, "{} demoted from {} to {}",
           char_get_name(ch), admin_level_names[ch.admlevel], admin_level_names[value])  # fmt: skip
    while ch.admlevel > value:
        for f in _DEFAULT_ADMIN_FLAGS[ch.admlevel]:
            ch.admflags.set(f, False)
        ch.admlevel -= 1
    run_autowiz(g)
    if orig >= ADMLVL_IMMORT > value:
        for f in (pref_flag.log1, pref_flag.log2, pref_flag.nohassle, pref_flag.holylight, pref_flag.roomflags):
            char_prf_set(g, ch, f, False)


def send_to_imm(g: GameWorld, text: str) -> None:
    """(broadcast.cpp) text to the immortals playing who log, and to the log."""
    if not text:
        return
    from dbat.net.output import write_to_output

    for _, i in g.descriptors.visit():
        c = i.character
        if i.connected != CON_PLAYING or c is None:
            continue
        if c.admlevel == 0 or not char_prf_flagged(g, c, pref_flag.log2) or char_plr_flagged(c, player_flag.writing):
            continue
        write_to_output(g, i, "@g[ Log: ")
        write_to_output(g, i, text)
        write_to_output(g, i, " ]@n\n")
    mud_log("{}", text)


def char_is_kai(ch: char_data) -> bool:
    return ch.race == RACE_KAI


def char_is_kanassan(ch: char_data) -> bool:
    return ch.race == RACE_KANASSAN


def char_is_arlian(ch: char_data) -> bool:
    return ch.race == RACE_ARLIAN


def char_is_mutant(ch: char_data) -> bool:
    return ch.race == RACE_MUTANT


def senseCreate(ch: char_data) -> None:
    from dbat.db.fileop import player_path
    from dbat.io.writer import text_writer

    path = player_path(SENSE_FILE, char_get_name(ch))
    if path is None:
        return
    out = text_writer(path, True)
    out.write("0\n")
    if not out.commit():
        mud_log("ERROR: could not save sense memory of, {}, to filename, {}.", char_get_name(ch), path)


def read_sense_memory(g: GameWorld, ch: char_data, vict: char_data | None) -> int:
    """Whether ch has sensed vict before (1) or not (0), or has no sense file (2)."""
    from dbat.db.fileop import player_path
    from dbat.io.load_error import load_error
    from dbat.io.reader import line_cursor, scan_ints, text_reader

    if vict is None:
        mud_log("Noone.")
        return 0
    path = player_path(SENSE_FILE, char_get_name(ch))
    if path is None:
        senseCreate(ch)
        return 2
    try:
        file = text_reader.open(path)
    except load_error:
        return 2
    if vict is ch:
        return 0
    known = False
    idnums = [-1337]  # a player's id or a mob's vnum
    lines = line_cursor(file)
    while not lines.eof:
        lines.next()
        scan_ints(lines.line.split("\0", 1)[0], idnums)
        if char_is_npc(vict):
            if idnums[0] == raw_or_none(char_get_mob_vnum(g, vict)):
                known = True
        elif idnums[0] == vict.id:
            known = True
    return 1 if known else 0


def _char_light_ok(g: GameWorld, sub: char_data) -> bool:
    return (
        not char_aff_flagged(sub, aff_flag.blind)
        and not char_plr_flagged(sub, player_flag.eyec)
        and (
            room_is_light(g, sub.in_room)
            or char_aff_flagged(sub, aff_flag.infravision)
            or (char_is_mutant(sub) and char_has_genome(sub, 4))
            or char_plr_flagged(sub, player_flag.auralight)
        )
    )


def _char_invis_ok(sub: char_data, obj: char_data) -> bool:
    return not char_aff_flagged(obj, aff_flag.invisible) or char_aff_flagged(sub, aff_flag.detect_invis)


def _char_mort_can_see(g: GameWorld, sub: char_data, obj: char_data) -> bool:
    return _char_light_ok(g, sub) and _char_invis_ok(sub, obj)


def _char_imm_can_see(g: GameWorld, sub: char_data, obj: char_data) -> bool:
    return _char_mort_can_see(g, sub, obj) or (not char_is_npc(sub) and char_prf_flagged(g, sub, pref_flag.holylight))


def char_can_see(g: GameWorld, sub: char_data, obj: char_data) -> bool:
    """Whether sub can see obj: itself always; otherwise by obj's invisibility level, the light, and hiding."""
    return sub is obj or (
        sub.admlevel >= (0 if char_is_npc(obj) else char_get_invis_level(g, obj))
        and _char_imm_can_see(g, sub, obj)
        and (not char_aff_flagged(obj, aff_flag.hide) or sub.admlevel > 0)
    )


def char_is_awake(ch: char_data) -> bool:
    return ch.position > POS_SLEEPING


def char_is_dead(ch: char_data) -> bool:
    return char_plr_flagged(ch, player_flag.notdeadyet) or char_mob_flagged(ch, mob_flag.notdeadyet)


def _char_invis_ok_obj(sub: char_data, obj: obj_data) -> bool:
    return not obj.extra_flags.test(extra_flag.invisible) or char_aff_flagged(sub, aff_flag.detect_invis)


def _char_can_see_obj_carrier(g: GameWorld, sub: char_data, obj: obj_data) -> bool:
    return (obj.carried_by is None or char_can_see(g, sub, obj.carried_by)) and (
        obj.worn_by is None or char_can_see(g, sub, obj.worn_by)
    )


def char_can_see_obj(g: GameWorld, sub: char_data, obj: obj_data) -> bool:
    mort = (
        (_char_light_ok(g, sub) or obj.carried_by is sub or obj.worn_by is not None)
        and _char_invis_ok_obj(sub, obj)
        and _char_can_see_obj_carrier(g, sub, obj)
    )
    return mort or (not char_is_npc(sub) and char_prf_flagged(g, sub, pref_flag.holylight))


def juggleRaceName(ch: char_data, capitalized: bool) -> str:
    """The race ch seems to be: a Hoshijin's mimicked one, a halfbreed's or android's chosen look, a Saiyan with a
    hidden tail as a human."""
    apparent = ch.race
    if apparent == RACE_HOSHIJIN:
        if ch.mimic > -1:
            apparent = ch.mimic
    elif apparent == RACE_HALFBREED:
        pref = char_get_racial_pref(ch)
        if pref == 1:
            apparent = RACE_HUMAN
        elif pref == 2:
            apparent = RACE_SAIYAN
    elif apparent == RACE_ANDROID:
        pref = char_get_racial_pref(ch)
        if pref == 2:
            apparent = RACE_HUMAN
        elif pref == 3:
            return "Robotic-Humanoid" if capitalized else "robotic-humanoid"
    elif apparent == RACE_SAIYAN and char_plr_flagged(ch, player_flag.tailhide):
        apparent = RACE_HUMAN
    return pc_race_types[apparent] if capitalized else race_names[apparent]


def get_i_name(ch: char_data, vict: char_data | None) -> str:
    """What ch knows vict as, by their introductions file: the last line naming vict (quirk: a line short of a word
    keeps the last line's, as sscanf() left them), or vict's apparent race."""
    from dbat.db.fileop import player_path
    from dbat.io.load_error import load_error
    from dbat.io.reader import fields, line_cursor, text_reader

    if vict is None or vict is ch:
        return ""
    if char_is_npc(ch) or char_is_npc(vict):
        return juggleRaceName(vict, True)
    path = player_path(INTRO_FILE, char_get_name(ch))
    if path is None:
        return juggleRaceName(vict, True)
    try:
        file = text_reader.open(path)
    except load_error:
        return juggleRaceName(vict, True)
    filler = scrap = ""
    known: str | None = None
    lines = line_cursor(file)
    while not lines.eof:
        lines.next()
        f = fields(lines.line)
        filler = f.word(filler, 49)
        if f.count == 1:
            scrap = f.word(scrap, 99)
        if str_eq_nocase(char_get_name(vict), filler):
            known = scrap[:49]  # as it fit in the name returned
    return known if known is not None else juggleRaceName(vict, True)


def char_in_arena(g: GameWorld, ch: char_data) -> bool:
    return ch.in_room is not None and 17800 <= ch.in_room.value <= 17874


def char_hshr(ch: char_data) -> str:
    return ("his" if ch.sex == SEX_MALE else "her") if ch.sex else "its"


def char_hssh(ch: char_data) -> str:
    return ("he" if ch.sex == SEX_MALE else "she") if ch.sex else "it"


def char_hmhr(ch: char_data) -> str:
    return ("him" if ch.sex == SEX_MALE else "her") if ch.sex else "it"


def char_mafe(ch: char_data) -> str:
    return ("male" if ch.sex == SEX_MALE else "female") if ch.sex else "questionably gendered"


def char_true_race_name(ch: char_data) -> str:
    return pc_race_types[ch.race]


def introd_calc(ch: char_data) -> str:
    """How ch looks to someone it hasn't been introduced to: "a male saiyan"."""
    from dbat.util.stringutils import AN

    if char_is_npc(ch):  # How the hell...
        return "IAMERROR"
    sex = char_mafe(ch)
    race = juggleRaceName(ch, True)
    if char_is_halfbreed(ch):
        if char_get_racial_pref(ch) == 1:
            race = "human"
        elif char_get_racial_pref(ch) == 2:
            race = "saiyan"
    elif char_is_android(ch):
        if char_get_racial_pref(ch) == 1:
            race = "android"
        elif char_get_racial_pref(ch) == 2:
            race = "human"
        elif char_get_racial_pref(ch) == 3:
            race = "robotic-humanoid"
    return str_format("{} {} {}", AN(sex), sex, race)


def char_pers(g: GameWorld, ch: char_data, vict: char_data) -> str:
    """What vict sees ch as: its true race through a disguise, Someone, how it looks before an introduction, the
    name vict knows it by, or its name."""
    from dbat.commands.informative.rp import readIntro

    disguised = char_plr_flagged(ch, player_flag.disguised)
    if disguised and not (vict.admlevel > 0 or char_is_npc(vict)):
        return char_true_race_name(ch)
    if not char_can_see(g, vict, ch):
        return "Someone"
    introd = (
        vict is ch
        or readIntro(vict, ch) == 1
        or (char_is_npc(ch) or char_is_npc(vict) or (vict.admlevel > 0 or ch.admlevel > 0))
    )
    if not introd:
        return introd_calc(ch)
    iswiz = ch is vict or ch.admlevel > 0 or vict.admlevel > 0 or char_is_npc(vict) or char_is_npc(ch)
    if not iswiz:
        return get_i_name(vict, ch)
    return char_get_name(ch)  # empty for a mob with no short description


def obj_shortdesc_for(g: GameWorld, obj: obj_data, vict: char_data) -> str:
    return obj.short_description if char_can_see_obj(g, vict, obj) else "something"


def obj_fname_for(g: GameWorld, obj: obj_data, vict: char_data) -> str:
    from dbat.util.stringutils import fname

    return fname(obj.name) if char_can_see_obj(g, vict, obj) else "something"


def char_adm_flagged(ch: char_data, flag: admin_flag) -> bool:
    return ch.admflags.test(flag)


def decCurHealth(g: GameWorld, ch: char_data, amt: int, floor: int) -> int:
    """ch's health down by amt (as a part of their effective max PL), not below floor; their PL after."""
    fl = 0.0
    eff = float(getEffMaxPL(g, ch))
    if floor > 0:
        fl = 0.0 if eff == 0.0 else float(floor) / eff
    loss = 0.0 if eff == 0.0 else float(abs(amt)) / eff
    newhealth = ch.health - loss
    if newhealth != newhealth:
        newhealth = 0.0
    ch.health = fl if fl > newhealth else newhealth  # MAX(): the second when they're equal
    ch.health = clampHealth(ch.health)
    return getCurPL(g, ch)


def circle_follow(g: GameWorld, ch: char_data, victim: char_data) -> bool:
    """Whether ch following victim would make a circle."""
    from dbat.entities.accessors import char_get_master

    k: char_data | None = victim
    while k is not None:
        if k is ch:
            return True
        k = char_get_master(g, k)
    return False


def _min1(x: float) -> float:
    """MIN(1.0, x): x unless 1.0 is less (so NaN stays NaN)."""
    return 1.0 if x > 1.0 else x


def incCurHealthPercent(g: GameWorld, ch: char_data, amt: float, limit_max: bool) -> int:
    ch.health += abs(amt)
    if limit_max:
        ch.health = _min1(ch.health)
    if ch.health != ch.health:
        ch.health = 0.0
    return getCurPL(g, ch)


def incCurKIPercent(g: GameWorld, ch: char_data, amt: float, limit_max: bool) -> int:
    if limit_max:
        ch.energy = _min1(ch.energy + abs(amt))
    else:
        ch.energy += abs(amt)
    return getCurKI(g, ch)


def incCurSTPercent(g: GameWorld, ch: char_data, amt: float, limit_max: bool) -> int:
    if limit_max:
        ch.stamina = _min1(ch.stamina + abs(amt))
    else:
        ch.stamina += abs(amt)
    return getMaxST(g, ch)


def _dec_share(current: float, amt: int, floor: int, most: int) -> float:
    """decCur*()'s new share of most: current less amt's share, not below floor's (MAX(): the second when equal),
    held to 0 to 1."""
    fl = 0.0
    if floor > 0:
        fl = 0.0 if most == 0 else float(floor) / float(most)
    new = current - (0.0 if most == 0 else float(abs(amt)) / float(most))
    if new != new:
        new = 0.0
    return clampHealth(fl if fl > new else new)


def decCurKI(g: GameWorld, ch: char_data, amt: int, floor: int) -> int:
    ch.energy = _dec_share(ch.energy, amt, floor, getMaxKI(g, ch))
    return getCurKI(g, ch)


def decCurST(g: GameWorld, ch: char_data, amt: int, floor: int) -> int:
    ch.stamina = _dec_share(ch.stamina, amt, floor, getMaxST(g, ch))
    return getCurST(g, ch)


def char_can_carry_n(ch: char_data) -> int:
    return 50


def char_get_carrying(g: GameWorld, ch: char_data) -> char_data | None:
    ps = ch.player_specials
    return char_by_id(g, ps.carrying_uid) if ps is not None and ps.carrying_uid else None


def char_set_carrying(g: GameWorld, ch: char_data, v: char_data | None) -> None:
    from dbat.entities.accessors import ps_of

    ps = ps_of(g, ch, "carrying")
    if ps is not None:
        ps.carrying_uid = v.id if v is not None else 0


def char_get_carried_by(g: GameWorld, ch: char_data) -> char_data | None:
    ps = ch.player_specials
    return char_by_id(g, ps.carried_by_uid) if ps is not None and ps.carried_by_uid else None


def char_set_carried_by(g: GameWorld, ch: char_data, v: char_data | None) -> None:
    from dbat.entities.accessors import ps_of

    ps = ps_of(g, ch, "carried_by")
    if ps is not None:
        ps.carried_by_uid = v.id if v is not None else 0
