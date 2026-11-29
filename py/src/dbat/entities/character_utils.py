"""Character accessors with logic in them, as libs/dbat/src/entities/character_utils.cpp: so far what loading and
saving use. (One-line accessors aren't ported: the field is read or written, PYTHON_PORT.md §9.1.)"""

# ruff: noqa: E501, SIM102, SIM108 - made from the C++ one for one

from __future__ import annotations

import copy
import math

from dbat.consts import (
    ADMLVL_IMMORT,
    APPLY_CHA,
    APPLY_CON,
    APPLY_DEX,
    APPLY_INT,
    APPLY_NONE,
    APPLY_STR,
    APPLY_WIS,
    BONUS_COWARD,
    BONUS_HARDWORKER,
    BONUS_SLACKER,
    CLASS_ANDSIX,
    CLASS_ASSASSIN,
    CLASS_BARDOCK,
    CLASS_BLACKGUARD,
    CLASS_DABURA,
    CLASS_DRAGON_DISCIPLE,
    CLASS_DUELIST,
    CLASS_DWARVEN_DEFENDER,
    CLASS_ELDRITCH_KNIGHT,
    CLASS_FRIEZA,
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
    CON_MENU,
    CON_PLAYING,
    DRUNK,
    INTRO_FILE,
    LOG_BRF,
    NUM_WEARS,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    PREFERENCE_H2H,
    PULSE_1SEC,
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
    RACE_MECHANICAL,
    RACE_MUTANT,
    RACE_NAMEK,
    RACE_OGRE,
    RACE_SAIBA,
    RACE_SAIYAN,
    RACE_SERPENT,
    RACE_SPIRIT,
    RACE_TRUFFLE,
    RACE_YARDRATIAN,
    SENSE_FILE,
    SEX_MALE,
    SHADOW_DRAGON1_VNUM,
    SHADOW_DRAGON2_VNUM,
    SHADOW_DRAGON3_VNUM,
    SHADOW_DRAGON4_VNUM,
    SHADOW_DRAGON5_VNUM,
    SHADOW_DRAGON6_VNUM,
    SHADOW_DRAGON7_VNUM,
    SIZE_FINE,
    SIZE_LARGE,
    SIZE_MEDIUM,
    SIZE_SMALL,
    SIZE_TINY,
    SKILL_ELBOW,
    SKILL_ESCAPE_ARTIST,
    SKILL_FIRST,
    SKILL_HEELDROP,
    SKILL_KICK,
    SKILL_KNEE,
    SKILL_LANG_COMMON,
    SKILL_POSE,
    SKILL_PUNCH,
    SKILL_PURSUIT,
    SKILL_ROUNDHOUSE,
    SKILL_SLAM,
    SKILL_STYLE,
    SKILL_TABLE_SIZE,
    SKILL_UPPERCUT,
    SKILL_WARP,
    SPELL_POISON,
    WEAR_WIELD1,
    WEAR_WIELD2,
    act_to,
    admin_flag,
    admin_level_names,
    aff_flag,
    alignments,
    body_part,
    class_abbrevs,
    extra_flag,
    mob_flag,
    pc_class_types,
    pc_race_types,
    player_flag,
    pref_flag,
    race_abbrevs,
    race_names,
    room_flag,
    sensei_style,
    wear_flag,
)
from dbat.entities.accessors import (
    char_by_id,
    char_get_absorbby,
    char_get_absorbing,
    char_get_admlevel,
    char_get_aff_abils_cha,
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_alignment,
    char_get_altitude,
    char_get_bank_gold,
    char_get_blesslvl,
    char_get_blocked,
    char_get_bonuses,
    char_get_carry_items,
    char_get_carry_weight,
    char_get_charge,
    char_get_combatexpertise,
    char_get_conditions,
    char_get_droom,
    char_get_equipment,
    char_get_fighting,
    char_get_genome,
    char_get_grap,
    char_get_grappled,
    char_get_grappling,
    char_get_id,
    char_get_in_room,
    char_get_invis_level,
    char_get_kaioken,
    char_get_limb_condition,
    char_get_majinize,
    char_get_master,
    char_get_moltlevel,
    char_get_position,
    char_get_powerattack,
    char_get_practice_points,
    char_get_preference,
    char_get_speedboost,
    char_get_transclass,
    char_set_altitude,
    char_set_blocked,
    char_set_blocks,
    char_set_combatexpertise,
    char_set_conditions,
    char_set_deathtime,
    char_set_kaioken,
    char_set_limb_condition,
    char_set_master,
    char_set_position,
    char_set_practice_points,
    char_set_tail_growth,
    char_set_wait,
    getBaseKI,
    getBasePL,
    getBaseST,
    obj_get_sitting,
    obj_get_target,
    obj_get_user,
    obj_get_weight,
    ps_of,
)
from dbat.entities.iterate import char_followers, room_people
from dbat.entities.object_utils import obj_wear_flagged
from dbat.entities.room_utils import room_flagged, room_is_light
from dbat.flag_set import flag_from_index, flag_set
from dbat.structs import (
    GameWorld,
    affected_type,
    alias_data,
    char_data,
    mob_index_data,
    obj_data,
    player_special_data,
    room_direction_data,
    skill_data,
    time_info_data,
    zone_data,
)
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, int8, int32, int64, nn, uint16
from dbat.util.formatting import Formattable, str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, str_eq_nocase, until_nul
from dbat.vnum import mob_vnum, obj_vnum, opt_gt, opt_lt, raw_or_none, room_vnum, zone_vnum
lazy from dbat.net.messages import act, act_target
lazy from dbat.systems.races import race_current_form

__all__ = [
    "MOON_TIMECHECK",
    "add_follower",
    "admin_set",
    "age",
    "align_name",
    "apply_kaioken",
    "assign_affect",
    "block_calc",
    "calcGravCost",
    "can_grav",
    "can_kill",
    "chance_to_hit",
    "char_adm_flagged",
    "char_adm_set",
    "char_aff_flagged",
    "char_aff_set",
    "char_aff_toggle",
    "char_aliases",
    "char_body_flagged",
    "char_body_set",
    "char_by_id",
    "char_can_carry_n",
    "char_can_get_obj",
    "char_can_go",
    "char_can_grand_master",
    "char_can_see",
    "char_can_see_in_dark",
    "char_can_see_obj",
    "char_class_abbr",
    "char_ether_stream",
    "char_exit_level",
    "char_gain_tail",
    "char_get_age_years",
    "char_get_bank_interest",
    "char_get_blessbonus",
    "char_get_carried_by",
    "char_get_carrying",
    "char_get_class",
    "char_get_class_ranks",
    "char_get_equipment_array",
    "char_get_exit",
    "char_get_exit2",
    "char_get_level",
    "char_get_lifebonus",
    "char_get_lifebonuses",
    "char_get_mob_spec",
    "char_get_mob_vnum",
    "char_get_mutboost",
    "char_get_name",
    "char_get_original",
    "char_get_pc_height",
    "char_get_pc_weight",
    "char_get_player_flags",
    "char_get_player_specials",
    "char_get_posebonus",
    "char_get_poself",
    "char_get_pref",
    "char_get_racial_pref",
    "char_get_skill",
    "char_get_skills_base",
    "char_get_skills_mod",
    "char_get_skills_perf",
    "char_get_speaking",
    "char_get_speedbonus",
    "char_get_speedcalc",
    "char_get_speedi",
    "char_get_speedint",
    "char_get_speedvar",
    "char_get_speedvem",
    "char_get_suppressed",
    "char_get_title",
    "char_get_user",
    "char_gold_carry",
    "char_has_arms",
    "char_has_genome",
    "char_has_moon",
    "char_has_tail",
    "char_hmhr",
    "char_hshr",
    "char_hssh",
    "char_in_arena",
    "char_in_zone",
    "char_is_affected",
    "char_is_android",
    "char_is_andsix",
    "char_is_animal",
    "char_is_arlian",
    "char_is_assassin",
    "char_is_awake",
    "char_is_bardock",
    "char_is_bio",
    "char_is_blackguard",
    "char_is_cheap_race",
    "char_is_dabura",
    "char_is_dead",
    "char_is_demon",
    "char_is_dragon",
    "char_is_dragon_disciple",
    "char_is_duelist",
    "char_is_dwarven_defender",
    "char_is_eldritch_knight",
    "char_is_evil",
    "char_is_female",
    "char_is_frieza",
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
    "char_is_male",
    "char_is_mechanical",
    "char_is_mob",
    "char_is_mutant",
    "char_is_mystic_theurge",
    "char_is_nail",
    "char_is_namek",
    "char_is_neutral",
    "char_is_nonptrans",
    "char_is_npc",
    "char_is_ogre",
    "char_is_outside",
    "char_is_piccolo",
    "char_is_restricted_race",
    "char_is_roshi",
    "char_is_saiba",
    "char_is_saiyan",
    "char_is_serpent",
    "char_is_shadow_dragon1",
    "char_is_shadow_dragon2",
    "char_is_shadow_dragon3",
    "char_is_shadow_dragon4",
    "char_is_shadow_dragon5",
    "char_is_shadow_dragon6",
    "char_is_shadow_dragon7",
    "char_is_shadowdancer",
    "char_is_tapion",
    "char_is_thaumaturgist",
    "char_is_transformed",
    "char_is_truffle",
    "char_is_tsuna",
    "char_is_weighted",
    "char_is_yardratian",
    "char_lose_tail",
    "char_mafe",
    "char_mob_flagged",
    "char_mob_set",
    "char_moon_ok",
    "char_pers",
    "char_plr_flagged",
    "char_plr_set",
    "char_plr_toggle",
    "char_prf_flagged",
    "char_prf_set",
    "char_prf_toggle",
    "char_race_abbr",
    "char_reset_aff_abils",
    "char_sensei_name",
    "char_sensei_style",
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
    "check_points",
    "check_skill",
    "circle_follow",
    "clampHealth",
    "cureStatusKnockedOut",
    "decCurHealth",
    "decCurHealthPercent",
    "decCurKI",
    "decCurKIPercent",
    "decCurLF",
    "decCurLFPercent",
    "decCurST",
    "decCurSTPercent",
    "demon_refill_lf",
    "die_follower",
    "disp_align",
    "dispel_ash",
    "find_zone",
    "gainBaseAllPercent",
    "gainBaseKI",
    "gainBasePL",
    "gainBasePLPercent",
    "gainBaseST",
    "gear_exp",
    "getCurCarriedWeight",
    "getCurHealth",
    "getCurHealthPercent",
    "getCurKI",
    "getCurKIPercent",
    "getCurLF",
    "getCurPL",
    "getCurST",
    "getCurSTPercent",
    "getEffBaseKI",
    "getEffBasePL",
    "getEffBaseST",
    "getEffMaxPL",
    "getMaxCarryWeight",
    "getMaxHealth",
    "getMaxKI",
    "getMaxLF",
    "getMaxPL",
    "getMaxPLTrans",
    "getMaxST",
    "getPercentOfMaxHealth",
    "getPercentOfMaxKI",
    "get_i_name",
    "get_measure",
    "ghostify",
    "handle_evolution",
    "handle_speed",
    "has_group",
    "improve_skill",
    "in_northran",
    "in_past",
    "incCurHealth",
    "incCurHealthPercent",
    "incCurKI",
    "incCurKIPercent",
    "incCurLF",
    "incCurLFPercent",
    "incCurST",
    "incCurSTPercent",
    "init_skill",
    "introd_calc",
    "isFullHealth",
    "isFullKI",
    "isFullLF",
    "isFullST",
    "isFullVitals",
    "isWeightedPL",
    "is_affected",
    "is_newbie",
    "is_soft_cap",
    "is_sparring",
    "juggleRaceName",
    "know_skill",
    "limb_ok",
    "loseBasePL",
    "loseBasePLPercent",
    "mob_index_of",
    "mob_proto_of",
    "molt_threshold",
    "null_affect",
    "obj_fname_for",
    "obj_shortdesc_for",
    "pcost",
    "physical_cost",
    "planet_check",
    "playing_song",
    "purge_homing",
    "race_get_size",
    "read_sense_memory",
    "remove_affect",
    "remove_kaioken",
    "report_party_health",
    "restore",
    "restoreHealth",
    "restoreKI",
    "restoreLF",
    "restoreST",
    "restoreVitals",
    "restore_by",
    "resurrect",
    "reveal_hiding",
    "roll_pursue",
    "roll_stats",
    "room_planet_zenith",
    "sec_roll_check",
    "send_to_char",
    "send_to_imm",
    "senseCreate",
    "sense_location",
    "sense_memory_write",
    "sensei_location_id",
    "sensei_start_room",
    "setCurHealth",
    "setCurHealthPercent",
    "setCurKIPercent",
    "setCurSTPercent",
    "setStatusKnockedOut",
    "speednar",
    "stop_follower",
    "teleport_to",
    "trans_req",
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
    """mob_flag_write(ch, flag, false, on): an NPC's mob flag; a player's only for isnpc."""
    if char_is_npc(ch):
        ch.mob_flags.set(flag, on)
        return
    if flag is mob_flag.isnpc:
        # quirk: writes player_flag.dontset, meant mob_flag.isnpc (they were one bit of act; nothing sets it on a
        # player today)
        nn(ch.player_specials).player_flags.set_bit(mob_flag.isnpc.value, on)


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


def char_get_ki(ch: char_data) -> int:
    """Always 0: the C++'s returns that."""
    return 0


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


def char_is_frieza(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_FRIEZA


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


def age(g: GameWorld, ch: char_data) -> time_info_data:
    """ch's age in game time."""
    from dbat.entities.game_world import game_now
    from dbat.systems.time import mud_time_passed

    return mud_time_passed(game_now(g), ch.time.birth)


def char_get_age_years(g: GameWorld, ch: char_data) -> int:
    return age(g, ch).year


def _sized(g: GameWorld, ch: char_data, v: int, shares: tuple[float, float, float, float]) -> int:
    """char_get_pc_height() and char_get_pc_weight(): a young player's height or weight, a share of the grown one."""
    if char_is_npc(ch):
        return v
    years = age(g, ch).year
    for limit, share in zip((10, 12, 14, 16), shares, strict=True):
        if years <= limit:
            return int(v * share)
    return v


def char_get_pc_height(g: GameWorld, ch: char_data) -> int:
    return _sized(g, ch, ch.height, (0.68, 0.72, 0.85, 0.92))


def char_get_pc_weight(g: GameWorld, ch: char_data) -> int:
    return _sized(g, ch, ch.weight, (0.48, 0.55, 0.7, 0.85))


def char_can_see_in_dark(g: GameWorld, ch: char_data) -> bool:
    return (
        char_aff_flagged(ch, aff_flag.infravision)
        or (not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.holylight))
        or (char_is_mutant(ch) and (ch.genome[0] == 4 or ch.genome[1] == 4))
        or char_plr_flagged(ch, player_flag.auralight)
    )


def is_affected(ch: char_data, flag: aff_flag) -> bool:
    from dbat.consts import APPLY_NONE

    return any(af.location == APPLY_NONE and af.bitvector == flag for af in ch.affected)


def is_sparring(ch: char_data) -> bool:
    if char_is_npc(ch) and char_mob_flagged(ch, mob_flag.spar):
        return True
    return not char_is_npc(ch) and char_plr_flagged(ch, player_flag.spar)


def _char_spar_train(g: GameWorld, ch: char_data) -> bool:
    from dbat.entities.accessors import char_get_fighting

    f = char_get_fighting(g, ch)
    return (f is not None and not char_is_npc(ch) and char_plr_flagged(ch, player_flag.spar) and not char_is_npc(f)
            and char_plr_flagged(f, player_flag.spar))  # fmt: skip


_MAJIN_SKILLS = (407, 408, 409, 425, 431, 449, 450, 451, 452, 453, 454, 455, 456, 465, 466, 467, 468, 469, 470, 499, 501,
                 530, 531, 538)  # fmt: skip
_HOSHIJIN_SKILLS = ("SKILL_PUNCH", "SKILL_KICK", "SKILL_KNEE", "SKILL_ELBOW", "SKILL_UPPERCUT", "SKILL_ROUNDHOUSE",
                    "SKILL_SLAM", "SKILL_HEELDROP", "SKILL_DAGGER", "SKILL_SWORD", "SKILL_CLUB", "SKILL_GUN",
                    "SKILL_SPEAR", "SKILL_BRAWL")  # fmt: skip


def improve_skill(g: GameWorld, ch: char_data, skill: int, num: int) -> None:
    """A chance, as ch uses the skill, of learning a point more of it. (roll is an int: each step with a share of it
    is truncated, as C++ stores it back.)"""
    from dbat import consts as c
    from dbat.commands.informative.status import perf_skill
    from dbat.entities.accessors import char_get_asb, char_get_bonuses, char_get_fighting, char_get_forgeting
    from dbat.systems.class_ import level_exp
    from dbat.util.rng import rand_number

    percent = char_get_skill(ch, skill)
    roll = 1200
    if char_is_npc(ch):
        return
    if not num:
        num = 2
    if char_aff_flagged(ch, aff_flag.shocked):
        return
    if char_get_forgeting(ch) == skill:
        return
    if char_get_skills_base(ch, skill) >= 90:
        roll += 800
    elif char_get_skills_base(ch, skill) >= 75:
        roll += 600
    elif char_get_skills_base(ch, skill) >= 50:
        roll += 400
    if skill in (c.SKILL_PARRY, c.SKILL_DODGE, c.SKILL_BARRIER, c.SKILL_BLOCK, c.SKILL_ZANZOKEN, c.SKILL_TSKIN):
        if char_get_bonuses(ch, c.BONUS_MASOCHISTIC) > 0:
            return
    if not _char_spar_train(g, ch):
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
    f = char_get_fighting(g, ch)
    if f is not None and char_is_npc(f) and char_mob_flagged(f, mob_flag.dummy):
        roll -= 100
    if char_is_truffle(ch) or (char_is_bio(ch) and (ch.genome[0] == 6 or ch.genome[1] == 6)):
        roll = int(roll * 0.5)
    elif char_is_majin(ch):
        roll = int(roll + roll * 0.3)
    elif char_is_bio(ch) and skill == c.SKILL_ABSORB:
        roll = int(roll - roll * 0.15)
    elif char_is_hoshijin(ch) and skill in tuple(getattr(c, n) for n in _HOSHIJIN_SKILLS):
        roll = int(roll * 0.30)
    f = char_get_fighting(g, ch)
    if f is not None and char_is_npc(f) and char_mob_flagged(f, mob_flag.dummy):
        roll -= 100
    if char_get_bonuses(ch, c.BONUS_QUICK_STUDY) > 0:
        roll = int(roll - roll * 0.25)
    elif char_get_bonuses(ch, c.BONUS_SLOW_LEARNER) > 0:
        roll = int(roll + roll * 0.25)
    if char_get_asb(ch) > 0:
        roll = int(roll - (roll * 0.01) * char_get_asb(ch))
    roll = max(roll, 300)
    if rand_number(g, 1, roll) > (ch.aff_abils.intel * 2) + ch.aff_abils.wis:
        return
    if percent > 99 or percent <= 0:
        return
    if char_is_majin(ch) and char_get_skill(ch, skill) >= 75:
        if skill not in _MAJIN_SKILLS:
            return
    elif char_is_majin(ch) and skill == 425:
        roll += 250
    newpercent = 1
    percent += newpercent
    char_set_skills_base(ch, skill, percent)
    if newpercent >= 1:
        send_to_char(g, ch, str_format("@WYou feel you have learned something new about @G{}@W.@n\r\n",
                                       g.spell_info[skill].name))  # fmt: skip
        if char_get_skills_base(ch, skill) >= 100:
            send_to_char(g, ch, "You learned a lot by mastering that skill.\r\n")
            if perf_skill(skill):
                send_to_char(g, ch, "You can now choose a perfection for this skill (help perfection).\r\n")
            if char_is_konatsu(ch) and skill == c.SKILL_PARRY:
                char_set_skills_base(ch, skill, char_get_skills_base(ch, skill) + 5)
            if char_get_level(ch) < 100:
                ch.exp = ch.exp + cdiv(level_exp(ch, char_get_level(ch) + 1), 20)
            else:
                from dbat.systems.local_limits import gain_exp

                gain_exp(g, ch, 5000000)


def char_get_exit(g: GameWorld, ch: char_data, door: int) -> room_direction_data | None:
    from dbat.entities.room_utils import room_get_dir_option

    return room_get_dir_option(g, ch.in_room, door)


def char_exit_level(g: GameWorld, ch: char_data) -> int:
    """0 off, 1 normal, 3 complete (2 alone can't be set)."""
    if char_is_npc(ch):
        return 0
    return (1 if char_prf_flagged(g, ch, pref_flag.autoexit) else 0) + (
        2 if char_prf_flagged(g, ch, pref_flag.full_exit) else 0
    )


def char_is_affected(ch: char_data, flag: aff_flag) -> bool:
    return char_aff_flagged(ch, flag)


def char_is_female(ch: char_data) -> bool:
    from dbat.consts import SEX_FEMALE

    return ch.sex == SEX_FEMALE


def char_is_outside(g: GameWorld, ch: char_data) -> bool:
    """Under the open sky: no roof by the room's flags, nor by its sector."""
    from dbat.consts import SECT_IMPORTANT, SECT_INSIDE, SECT_SHOP, SECT_SPACE, SECT_UNDERWATER, room_flag
    from dbat.entities.room_utils import room_flagged, room_sect

    roomflag = (not room_flagged(g, ch.in_room, room_flag.indoors) and not room_flagged(g, ch.in_room, room_flag.underground)
                and not room_flagged(g, ch.in_room, room_flag.space))  # fmt: skip
    sect = room_sect(g, ch.in_room)
    return roomflag and sect not in (SECT_INSIDE, SECT_UNDERWATER, SECT_IMPORTANT, SECT_SHOP, SECT_SPACE)


def char_get_exit2(g: GameWorld, ch: char_data, door: int) -> room_direction_data | None:
    """The exit the same way from the room past ch's exit that way."""
    from dbat.entities.room_utils import room_get_dir_option

    first = char_get_exit(g, ch, door)
    assert first is not None
    return room_get_dir_option(g, first.to_room, door)


def char_can_go(g: GameWorld, ch: char_data, door: int) -> bool:
    from dbat.consts import exit_flag

    exit_ = char_get_exit(g, ch, door)
    return exit_ is not None and exit_.to_room is not None and not exit_.exit_info.test(exit_flag.closed)


def decCurKIPercent(g: GameWorld, ch: char_data, amt: float, floor: int) -> int:
    """ch's ki down by a share (not held to 0 to 1, unlike decCurKI()); a debugging line for one player kept."""
    if str_eq_nocase(until_nul(ch.name), "Wayland"):
        send_to_char(g, ch, "decCurKIPercent called with: {:f}\r\n", amt)
    fl = 0.0
    if floor > 0:
        fl = float(floor) / float(getMaxKI(g, ch))
    new = ch.energy - abs(amt)
    ch.energy = fl if fl > new else new
    return getCurKI(g, ch)


def decCurLF(g: GameWorld, ch: char_data, amt: int, floor: int) -> int:
    ch.life = _dec_share(ch.life, amt, floor, getMaxLF(g, ch))
    return getCurLF(g, ch)


def decCurLFPercent(g: GameWorld, ch: char_data, amt: float, floor: int) -> int:
    """ch's life force down by a share (not held to 0 to 1)."""
    fl = 0.0
    if floor > 0:
        fl = float(floor) / float(getMaxLF(g, ch))
    new = ch.life - abs(amt)
    ch.life = fl if fl > new else new
    return getCurLF(g, ch)


def getPercentOfMaxKI(g: GameWorld, ch: char_data, amt: float) -> int:
    return int64(int(getMaxKI(g, ch) * abs(amt)))


def getMaxHealth(g: GameWorld, ch: char_data) -> int:
    return getMaxPL(g, ch)


def loseBasePL(ch: char_data, amt: int, trans_mult: bool) -> int:
    ch.basepl = max(1, ch.basepl - amt)
    return ch.basepl


def gainBasePLPercent(ch: char_data, amt: float, trans_mult: bool) -> int:
    return gainBasePL(ch, int(ch.basepl * amt), trans_mult)


def gainBaseAllPercent(ch: char_data, amt: float, trans_mult: bool) -> None:
    """ch's base PL, ki and stamina each up by a share of itself."""
    gainBasePL(ch, int(ch.basepl * amt), trans_mult)
    gainBaseKI(ch, int(ch.baseki * amt), trans_mult)
    gainBaseST(ch, int(ch.basest * amt), trans_mult)


def apply_kaioken(g: GameWorld, ch: char_data, times: int, announce: bool) -> None:
    from dbat.net.messages import act, act_target

    char_set_kaioken(ch, times)
    char_plr_set(ch, player_flag.powerup, False)
    if announce:
        send_to_char(g, ch, "@rA dark red aura bursts up around your body as you achieve Kaioken x {:d}!@n\r\n", times)
        act(g, "@rA dark red aura bursts up around @R$n@r as they achieve a level of Kaioken!@n", True, ch, None, None,
            act_target(act_to.room))  # fmt: skip


def remove_kaioken(g: GameWorld, ch: char_data, announce: int) -> None:
    """ch out of kaioken, if in it: announce 1 dropping out, 2 losing focus, else nothing said."""
    from dbat.net.messages import act, act_target

    if not char_get_kaioken(ch):
        return
    char_set_kaioken(ch, 0)
    if announce == 1:
        send_to_char(g, ch, "You drop out of kaioken.\r\n")
        act(g, "$n@w drops out of kaioken.@n", True, ch, None, None, act_target(act_to.room))
    elif announce == 2:
        send_to_char(g, ch, "You lose focus and your kaioken disappears.\r\n")
        act(g, "$n loses focus and $s kaioken aura disappears.", True, ch, None, None, act_target(act_to.room))


def decCurSTPercent(g: GameWorld, ch: char_data, amt: float, floor: int) -> int:
    """ch's stamina down by a share (not held to 0 to 1, unlike decCurST())."""
    fl = 0.0
    if floor > 0:
        fl = float(floor) / float(getMaxST(g, ch))
    new = ch.stamina - abs(amt)
    ch.stamina = fl if fl > new else new
    return getCurST(g, ch)


def reveal_hiding(g: GameWorld, ch: char_data, type_: int) -> None:
    """Whether what ch did gave away their hiding spot: 0 surely, 1 by a roll, 2 to a player who spots them, 3 a
    scouter's beeping heard, 4 surely and quietly."""
    from dbat.consts import CON_PLAYING, SKILL_HIDE, SKILL_LISTEN, SKILL_SPOT, act_to
    from dbat.entities.iterate import each_desc
    from dbat.net.messages import act, act_target
    from dbat.util.rng import axion_dice, rand_number

    if char_is_npc(ch) or not char_aff_flagged(ch, aff_flag.hide):
        return
    rand1 = rand_number(g, -5, 5)
    rand2 = rand_number(g, -5, 5)
    bonus = 10 if char_aff_flagged(ch, aff_flag.liquefied) else 0
    revealed = "@MYou feel as though what you just did may have revealed your hiding spot...@n"
    if type_ == 0:
        act(g, revealed, True, ch, None, None, act_target(act_to.actor))
        act(g, "@M$n moves a little and you notice them!@n", True, ch, None, None, act_target(act_to.room))
        char_aff_set(ch, aff_flag.hide, False)
    elif type_ == 1:
        if char_get_skill(ch, SKILL_HIDE) + bonus < axion_dice(g, 0):
            act(g, revealed, True, ch, None, None, act_target(act_to.actor))
            act(g, "@M$n moves a little and you notice them!@n", True, ch, None, None, act_target(act_to.room))
            char_aff_set(ch, aff_flag.hide, False)
    elif type_ == 2:
        for d in each_desc(g):
            if d.connected != CON_PLAYING:
                continue
            tch = d.character
            assert tch is not None
            if tch is ch or tch.in_room != ch.in_room:
                continue
            if char_get_skill(tch, SKILL_SPOT) + rand1 >= char_get_skill(ch, SKILL_HIDE) + rand2:
                char_aff_set(ch, aff_flag.hide, False)
                act(g, "@M$N seems to notice you!@n", True, ch, None, tch, act_target(act_to.actor))
                act(
                    g,
                    "@MYou notice $n's movements reveal $s hiding spot!@n",
                    True,
                    ch,
                    None,
                    tch,
                    act_target(act_to.vict),
                )
                act(g, "@MYou notice $N look keenly somewhere nearby. At that spot you see $n hiding!@n", True, ch, None,
                    tch, act_target(act_to.notvict))  # fmt: skip
                return
    elif type_ == 3:
        act(g, "@MThe scouter makes some beeping sounds as you tinker with its buttons.@n", True, ch, None, None,
            act_target(act_to.actor))  # fmt: skip
        for d in each_desc(g):
            if d.connected != CON_PLAYING:
                continue
            tch = d.character
            assert tch is not None
            if tch is ch or tch.in_room != ch.in_room:
                continue
            if char_get_skill(tch, SKILL_LISTEN) > axion_dice(g, 0):
                act(g, "@MYou notice some beeping sounds that sound really close by.@n", True, ch, None, tch,
                    act_target(act_to.vict))  # fmt: skip
                break
    elif type_ == 4:
        char_aff_set(ch, aff_flag.hide, False)


def char_get_bank_interest(ch: char_data) -> int:
    return min(25000, int(char_get_bank_gold(ch) * 0.04))


def char_get_title(ch: char_data) -> str:
    if ch.desc is None:
        return "@D[@GNew User@D]"
    return ch.desc.title if ch.desc.title else "[Unset Title]"


def char_gold_carry(ch: char_data) -> int:
    level = char_get_level(ch)
    if level >= 100:
        return 50000000
    return level * 10000 if level < 50 else 500000


def char_sensei_name(ch: char_data) -> str:
    return pc_class_types[ch.chclass]


def char_sensei_style(ch: char_data) -> str:
    return sensei_style[ch.chclass]


def align_name(alignment: int) -> str:
    """The alignment's name, by the band it falls in."""
    bands = (-800, -600, -300, -50, 51, 300, 600, 800)
    align = next((8 - i for i, top in enumerate(bands) if alignment < top), 0)
    return alignments[align]


def disp_align(ch: char_data) -> str:
    return align_name(char_get_alignment(ch))


def _char_is_grap(g: GameWorld, ch: char_data) -> bool:
    return char_get_grappling(g, ch) is not None or char_get_grappled(g, ch) is not None


def _char_is_inferior(ch: char_data) -> bool:
    return char_is_konatsu(ch) or char_is_demon(ch)


def char_get_speedint(g: GameWorld, ch: char_data) -> int:
    cha = char_get_aff_abils_cha(ch)
    per = 1200 if char_is_bio(ch) else 1000
    return cdiv((cha * char_get_aff_abils_dex(ch)) * cdiv(getEffMaxPL(g, ch), per), per) + (
        cha * (char_get_kaioken(ch) * 100)
    )


def char_get_speedvem(g: GameWorld, ch: char_data) -> float:
    return char_get_speedint(g, ch) - (char_get_speedint(g, ch) * speednar(g, ch))


def char_get_speedvar(g: GameWorld, ch: char_data) -> float:
    return (
        char_get_speedvem(g, ch)
        if char_get_speedvem(g, ch) > char_get_aff_abils_cha(ch)
        else char_get_aff_abils_cha(ch)
    )


def char_get_speedcalc(g: GameWorld, ch: char_data) -> float:
    if _char_is_grap(g, ch):
        return char_get_aff_abils_cha(ch)
    if _char_is_inferior(ch) and char_aff_flagged(ch, aff_flag.flying):
        return char_get_speedvar(g, ch) * 1.25
    return char_get_speedvar(g, ch)


def char_get_speedbonus(g: GameWorld, ch: char_data) -> float:
    if not char_is_arlian(ch):
        return 0
    if char_aff_flagged(ch, aff_flag.shell):
        return char_get_speedvar(g, ch) * -0.5
    return char_get_speedvar(g, ch) * 0.5 if char_is_male(ch) and char_aff_flagged(ch, aff_flag.flying) else 0


def char_get_mutboost(g: GameWorld, ch: char_data) -> float:
    if char_is_mutant(ch) and (char_get_genome(ch, 0) == 1 or char_get_genome(ch, 1) == 1):
        return (char_get_speedcalc(g, ch) + char_get_speedbonus(g, ch) + char_get_speedboost(ch)) * 0.3
    return 0


def char_get_speedi(g: GameWorld, ch: char_data) -> float:
    return char_get_speedcalc(g, ch) + char_get_speedbonus(g, ch) + char_get_speedboost(ch) + char_get_mutboost(g, ch)


def _half_ki_st(g: GameWorld, ch: char_data) -> float:
    return (getMaxKI(g, ch) * 0.5) + (getMaxST(g, ch) * 0.5)


def char_get_blessbonus(g: GameWorld, ch: char_data) -> float:
    if not char_aff_flagged(ch, aff_flag.bless):
        return 0
    lvl = char_get_blesslvl(ch)
    if lvl >= 100:
        return _half_ki_st(g, ch) * 0.1
    if lvl >= 60:
        return _half_ki_st(g, ch) * 0.05
    return _half_ki_st(g, ch) * 0.02 if lvl >= 40 else 0


def char_get_poself(ch: char_data) -> float:
    if char_is_npc(ch) or not is_affected(ch, aff_flag.special_pose):
        return 0
    skill = char_get_skill(ch, SKILL_POSE)
    return 0.15 if skill >= 100 else 0.1 if skill >= 60 else 0.05 if skill >= 40 else 0


def char_get_posebonus(g: GameWorld, ch: char_data) -> float:
    return _half_ki_st(g, ch) * char_get_poself(ch)


def char_get_lifebonus(g: GameWorld, ch: char_data) -> float:
    if not char_is_arlian(ch):
        return 0
    molt = cdiv(char_get_moltlevel(ch), 100)  # int division, as the C++
    return ((getMaxKI(g, ch) * 0.01) * molt) + ((getMaxST(g, ch) * 0.01) * molt)


def char_get_lifebonuses(g: GameWorld, ch: char_data) -> float:
    total = char_get_lifebonus(g, ch) + char_get_blessbonus(g, ch) + char_get_posebonus(g, ch)
    return total * ((ch.lifebonus + 100) * 0.01) if ch.lifebonus > 0 else total


def getMaxLF(g: GameWorld, ch: char_data) -> int:
    if char_is_demon(ch):
        return int((_half_ki_st(g, ch) * 0.75) + char_get_lifebonuses(g, ch))
    if char_is_konatsu(ch):
        return int((_half_ki_st(g, ch) * 0.85) + char_get_lifebonuses(g, ch))
    return int(_half_ki_st(g, ch) + char_get_lifebonuses(g, ch))


def getCurLF(g: GameWorld, ch: char_data) -> int:
    return int(getMaxLF(g, ch) * clampHealth(ch.life))


def get_measure(ch: char_data, height: int, weight: int) -> int:
    """A height or weight (whichever is given) as a form changes it."""
    by: tuple[float, float] | None = None
    oozaru = char_plr_flagged(ch, player_flag.oozaru)
    if not oozaru and (not char_is_icer(ch) or not char_is_transformed(ch)) and char_get_genome(ch, 0) < 9:
        by = (1, 1)
    elif char_is_icer(ch) and char_plr_flagged(ch, player_flag.trans1):
        by = (3, 4)
    elif char_is_icer(ch) and char_plr_flagged(ch, player_flag.trans2):
        by = (3, 5)
    elif char_is_icer(ch) and char_plr_flagged(ch, player_flag.trans3):
        by = (1.5, 2)
    elif char_is_icer(ch) and char_plr_flagged(ch, player_flag.trans4):
        by = (2, 3)
    elif oozaru or char_get_genome(ch, 0) == 9:
        by = (10, 50)
    if by is None:
        return 0
    if height > 0:
        return int32(int(height * by[0]))
    if weight > 0:
        return int32(int(weight * by[1]))
    return 0


def has_group(g: GameWorld, ch: char_data) -> bool:
    if not char_aff_flagged(ch, aff_flag.group):
        return False
    if ch.followers:
        from dbat.entities.iterate import char_followers

        return any(char_aff_flagged(fol, aff_flag.group) for fol in char_followers(g, ch))
    master = char_get_master(g, ch)
    if master is not None:
        return char_aff_flagged(master, aff_flag.group)
    return False


def molt_threshold(ch: char_data) -> int:
    """How many evolution points an arlian's next molt takes."""
    max_ = 2000000000 * 250
    if not char_is_arlian(ch):
        return 0
    molt = char_get_moltlevel(ch)
    base = ((molt + 1) * (getBasePL(ch) * 0.02)) * char_get_aff_abils_con(ch)
    if molt < 100:
        threshold = int(int(base / 4) * 0.25)
    elif molt < 200:
        threshold = int(int(base / 2) * 0.20)
    elif molt < 400:
        threshold = int(int(base) * 0.17)
    elif molt < 800:
        threshold = int(int(base * 2) * 0.15)
    else:
        threshold = int(int(base * 4) * 0.12)
    return min(threshold, max_)


def char_is_male(ch: char_data) -> bool:
    from dbat.consts import SEX_MALE

    return ch.sex == SEX_MALE


def remove_affect(g: GameWorld, ch: char_data, flag: aff_flag) -> None:
    """Every affect on ch that sets flag, taken off."""
    from dbat.entities.affect import affect_remove

    for af in list(ch.affected):
        if af.bitvector == flag:
            affect_remove(g, ch, af)


def null_affect(g: GameWorld, ch: char_data, flag: aff_flag) -> None:
    """Every affect on ch that sets flag and changes nothing, taken off."""
    from dbat.entities.affect import affect_remove

    for af in list(ch.affected):
        if af.location == APPLY_NONE and af.bitvector == flag:
            affect_remove(g, ch, af)


def can_kill(g: GameWorld, ch: char_data, vict: char_data | None, obj: obj_data | None, num: int) -> bool:
    """Whether ch may attack vict (or obj), telling them why not. num: 0 a melee attack, 2 a ki one (which the
    afterlife allows), 3 a tier 4 or area one (which a spiral can't stop)."""
    from dbat.entities.object_utils import obj_extra_flagged
    from dbat.entities.objects import obj_get_vnum
    from dbat.net.messages import act, act_target

    # Target Related
    if not char_is_npc(ch) and char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return False
    if char_get_carry_weight(ch) > getMaxCarryWeight(g, ch):
        send_to_char(g, ch, "You are weighted down too much!\r\n")
        return False
    if vict is not None:
        if getCurPL(g, vict) <= 0 and char_get_fighting(g, vict):
            return False
        if room_flagged(g, char_get_in_room(ch), room_flag.peaceful):
            send_to_char(g, ch, "This room just has such a peaceful, easy feeling...\r\n")
            return False
        if vict is ch:
            send_to_char(g, ch, "That's insane, don't hurt yourself. Hurt others! That's the key to life ^_^\r\n")
            return False
        if vict.gooptime > 0:
            send_to_char(g, ch, "It seems like it'll be hard to kill them right now...\r\n")
            return False
        if char_get_carrying(g, ch):
            send_to_char(g, ch, "You are too busy protecting the person on your shoulder!\r\n")
            return False
        if char_get_carried_by(g, vict):
            send_to_char(g, ch, "They are being protected by someone else!\r\n")
            return False
        if char_aff_flagged(vict, aff_flag.paralyze):
            send_to_char(g, ch, "They are a statue, just leave them alone...\r\n")
            return False
        if char_mob_flagged(vict, mob_flag.nokill):
            send_to_char(g, ch, "But they are not to be killed!\r\n")
            return False
        if char_get_majinize(ch) == char_get_id(vict):
            send_to_char(g, ch, "You can not harm your master!\r\n")
            return False
        if (char_get_bonuses(ch, BONUS_COWARD) > 0
                and float(getEffMaxPL(g, vict)) > float(getEffMaxPL(g, ch)) + (getEffMaxPL(g, ch) * 0.5)
                and not char_get_fighting(g, ch)):  # fmt: skip
            send_to_char(
                g, ch, "You are too cowardly to start anything with someone so much stronger than yourself!\r\n"
            )
            return False
        if char_get_majinize(vict) == char_get_id(ch):
            send_to_char(g, ch, "You can not harm your servant.\r\n")
            return False
        if ((char_get_grappling(g, ch) and char_get_grap(ch) != 3)
                or (char_get_grappled(g, ch) and char_get_grap(ch) in (1, 4))):  # fmt: skip
            send_to_char(g, ch, "You are too busy grappling!{}\r\n",
                         " Try 'escape'!" if char_get_grappled(g, ch) is not None else "")  # fmt: skip
            return False
        if char_get_grappling(g, ch) and char_get_grappling(g, ch) is not vict:
            send_to_char(g, ch, "You can't reach that far in your current position!\r\n")
            return False
        if char_get_grappled(g, ch) and char_get_grappled(g, ch) is not vict:
            send_to_char(g, ch, "You can't reach that far in your current position!\r\n")
            return False
        if (not char_is_npc(ch) and not char_is_npc(vict) and char_aff_flagged(ch, aff_flag.spirit)
                and (not is_sparring(ch) or not is_sparring(vict)) and num != 2):  # fmt: skip
            send_to_char(g, ch, "You can not fight other players in AL/Hell.\r\n")
            return False
        if (char_get_level(vict) <= 8 and not char_is_npc(ch) and not char_is_npc(vict)
                and (not is_sparring(ch) or not is_sparring(vict))):  # fmt: skip
            send_to_char(g, ch, "Newbie Shield Protects them!\r\n")
            return False
        if (char_get_level(ch) <= 8 and not char_is_npc(ch) and not char_is_npc(vict)
                and (not is_sparring(ch) or not is_sparring(vict))):  # fmt: skip
            send_to_char(g, ch, "Newbie Shield Protects you until level 8.\r\n")
            return False
        if char_plr_flagged(vict, player_flag.spiral) and num != 3:
            send_to_char(
                g,
                ch,
                "Due to the nature of their current technique anything less than a Tier 4 or AOE attack will not work on them.\r\n",
            )
            return False
        absorbing = char_get_absorbing(g, ch)
        if absorbing is not None:
            send_to_char(g, ch, "You are too busy absorbing {}!\r\n", char_get_name(absorbing))
            return False
        absorbby = char_get_absorbby(g, ch)
        if absorbby is not None:
            send_to_char(g, ch, "You are too busy being absorbed by {}!\r\n", char_get_name(absorbby))
            return False
        if char_get_altitude(vict) != char_get_altitude(ch) and char_is_namek(ch):
            act(g, "@GYou stretch your limbs toward @g$N@G in an attempt to hit $M!@n", True, ch, None, vict,
                act_target(act_to.actor))  # fmt: skip
            act(g, "@g$n@G stretches $s limbs toward @RYOU@G in an attempt to land a hit!@n", True, ch, None, vict,
                act_target(act_to.vict))  # fmt: skip
            act(g, "@g$n@G stretches $s limbs toward @g$N@G in an attempt to hit $M!@n", True, ch, None, vict,
                act_target(act_to.notvict))  # fmt: skip
            return True
        if char_aff_flagged(ch, aff_flag.flying) and not char_aff_flagged(vict, aff_flag.flying) and num == 0:
            send_to_char(g, ch, "You are too far above them.\r\n")
            return False
        if not char_aff_flagged(ch, aff_flag.flying) and char_aff_flagged(vict, aff_flag.flying) and num == 0:
            send_to_char(g, ch, "They are too far above you.\r\n")
            return False
        if (
            not char_is_npc(ch)
            and char_get_altitude(ch) > char_get_altitude(vict)
            and not char_is_npc(vict)
            and num == 0
        ):
            if char_get_altitude(vict) < 0:
                char_set_altitude(vict, char_get_altitude(ch))
                return True
            send_to_char(g, ch, "You are too far above them.\r\n")
            return False
        if (
            not char_is_npc(ch)
            and char_get_altitude(ch) < char_get_altitude(vict)
            and not char_is_npc(vict)
            and num == 0
        ):
            if char_get_altitude(vict) > 2:
                char_set_altitude(vict, char_get_altitude(ch))
                return True
            send_to_char(g, ch, "They are too far above you.\r\n")
            return False
        return True
    if obj is not None:
        if room_flagged(g, char_get_in_room(ch), room_flag.peaceful):
            send_to_char(g, ch, "This room just has such a peaceful, easy feeling...\r\n")
            return False
        if obj_extra_flagged(obj, extra_flag.unbreakable) and obj_get_vnum(g, obj) not in _BREAKABLE_UNBREAKABLES:
            send_to_char(g, ch, "You can't hit that, it is protected by the immortals!\r\n")
            return False
        if char_aff_flagged(ch, aff_flag.flying):
            send_to_char(g, ch, "You are too far above it.\r\n")
            return False
        if obj_extra_flagged(obj, extra_flag.broken):
            send_to_char(g, ch, "It is already broken!\r\n")
            return False
        return True
    send_to_char(g, ch, "Error: Report to imm.")
    return False


# The unbreakable things can_kill() lets be hit all the same
_BREAKABLE_UNBREAKABLES = (obj_vnum(87), obj_vnum(80), obj_vnum(81), obj_vnum(82), obj_vnum(83))


def assign_affect(
    g: GameWorld,
    ch: char_data,
    flag: aff_flag,
    skill: int,
    dur: int,
    str_: int,
    con: int,
    intel: int,
    agl: int,
    wis: int,
    spd: int,
) -> None:
    """An affect setting flag on ch for each ability changed (in this order), or one changing none if none is."""
    from dbat.entities.affect import affect_join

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
        affect_join(g, ch, af, False, False, False, False)


def getCurHealth(g: GameWorld, ch: char_data) -> int:
    return getCurPL(g, ch)


def decCurHealthPercent(g: GameWorld, ch: char_data, amt: float, floor: int) -> int:
    """ch's health down by amt (a share of the whole), not below floor; their health after."""
    fl = 0.0
    if floor > 0:
        eff = float(getEffMaxPL(g, ch))
        fl = 0.0 if eff == 0.0 else float(floor) / eff
    newhealth = ch.health - abs(amt)
    if newhealth != newhealth:  # fixnan()
        newhealth = 0.0
    ch.health = clampHealth(fl if fl > newhealth else newhealth)  # MAX(): the second when they're equal
    return getCurHealth(g, ch)


def incCurLFPercent(g: GameWorld, ch: char_data, amt: float, limit_max: bool) -> int:
    if limit_max:
        ch.life = min(1.0, ch.life + abs(amt))
    else:
        ch.life += abs(amt)
    return getCurLF(g, ch)


def char_get_equipment_array(ch: char_data) -> list[obj_data | None]:
    return ch.equipment


def stop_follower(g: GameWorld, ch: char_data) -> None:
    """Called when stop following persons, or stopping charm. This will NOT do if a character quits/dies!!"""
    from dbat.net.messages import act, act_target

    master = char_get_master(g, ch)
    if master is None:
        mud_log("SYSERR: Assertion failed at stop_follower()!")  # the C++'s core_dump()
        return

    act(g, "You stop following $N.", False, ch, None, master, act_target(act_to.actor))
    act(g, "$n stops following $N.", True, ch, None, master, act_target(act_to.notvict))
    if not (char_is_dead(master) or (master.desc is not None and master.desc.connected == CON_MENU)):
        act(g, "$n stops following you.", True, ch, None, master, act_target(act_to.vict))

    if has_group(g, ch):
        char_set_combatexpertise(ch, 0)

    master.followers.remove(ch.id)
    char_set_master(ch, None)


def add_follower(g: GameWorld, ch: char_data, leader: char_data) -> None:
    """ch follows leader. Do NOT call this before having checked if a circle of followers will arise."""
    from dbat.net.messages import act, act_target

    if char_get_master(g, ch) is not None:
        mud_log("SYSERR: Assertion failed at add_follower()!")  # the C++'s core_dump()
        return

    char_set_master(ch, leader)
    leader.followers.add(ch.id)

    act(g, "You now follow $N.", False, ch, None, leader, act_target(act_to.actor))
    if ch.in_room is not None and leader.in_room is not None and char_can_see(g, leader, ch):
        act(g, "$n starts following you.", True, ch, None, leader, act_target(act_to.vict))
        act(g, "\r\n$n starts to follow $N.", True, ch, None, leader, act_target(act_to.notvict))


def _escapes(g: GameWorld, ch: char_data, blocker: char_data, how: str) -> None:
    from dbat.net.messages import act, act_target

    act(g, f"$n proves $s great skill and escapes from $N{how}!", True, ch, None, blocker, act_target(act_to.notvict))
    act(
        g,
        f"$n proves $s great skill and escapes from {'your attempted block' if how else 'you'}!",
        True,
        ch,
        None,
        blocker,
        act_target(act_to.vict),
    )
    act(
        g,
        f"Using your great skill you manage to escape from $N{how}!",
        True,
        ch,
        None,
        blocker,
        act_target(act_to.actor),
    )
    char_set_blocked(ch, None)
    char_set_blocks(blocker, None)


def block_calc(g: GameWorld, ch: char_data) -> bool:
    """Whether ch gets past whoever blocks their way (saying so either way)."""
    from dbat.net.messages import act, act_target

    blocker = char_get_blocked(g, ch)
    if blocker is None:
        return True

    if char_get_speedi(g, ch) < char_get_speedi(g, blocker) and char_get_position(blocker) > POS_SITTING:
        if not char_aff_flagged(blocker, aff_flag.blind) and not char_plr_flagged(blocker, player_flag.eyec):
            minimum = min(char_get_aff_abils_cha(blocker) + rand_number(g, 5, 20), 100)
            escape = char_get_skill(ch, SKILL_ESCAPE_ARTIST)
            if not escape or (escape and escape < rand_number(g, minimum, 120)):
                act(g, "$n tries to leave, but can't outrun $N!", True, ch, None, blocker, act_target(act_to.notvict))
                act(g, "$n tries to leave, but can't outrun you!", True, ch, None, blocker, act_target(act_to.vict))
                act(g, "You try to leave, but can't outrun $N!", True, ch, None, blocker, act_target(act_to.actor))
                if (
                    char_aff_flagged(ch, aff_flag.flying)
                    and not char_aff_flagged(blocker, aff_flag.flying)
                    and char_get_altitude(ch) == 1
                ):
                    send_to_char(g, blocker, "You're now floating in the air.\r\n")
                    char_aff_set(blocker, aff_flag.flying, True)
                    char_set_altitude(blocker, char_get_altitude(ch))
                elif (
                    char_aff_flagged(ch, aff_flag.flying)
                    and not char_aff_flagged(blocker, aff_flag.flying)
                    and char_get_altitude(ch) == 2
                ):
                    send_to_char(g, blocker, "You're now floating high in the sky.\r\n")
                    char_aff_set(blocker, aff_flag.flying, True)
                    char_set_altitude(blocker, char_get_altitude(ch))
                return False
        _escapes(g, ch, blocker, "'s attempted block")
    elif char_get_position(blocker) <= POS_SITTING:
        _escapes(g, ch, blocker, "")
    else:
        _escapes(g, ch, blocker, "'s attempted block")
    return True


def planet_check(g: GameWorld, ch: char_data | None, vict: char_data | None) -> bool:
    """Whether ch and vict (not an immortal) are on the same planet."""
    from dbat.entities.room_utils import room_flagged

    if ch is None:
        mud_log("ERROR: planet_check called without ch!")
        return False
    if vict is None:
        mud_log("ERROR: planet_check called without vict!")
        return False
    if char_get_admlevel(vict) > 0:
        return False
    here, there = ch.in_room, vict.in_room
    for flag in (
        room_flag.earth,
        room_flag.frigid,
        room_flag.namek,
        room_flag.vegeta,
        room_flag.aether,
        room_flag.konack,
    ):
        if room_flagged(g, here, flag) and room_flagged(g, there, flag):
            return True
    if room_planet_zenith(g, here) and room_planet_zenith(g, there):
        return True
    return any(
        room_flagged(g, here, flag) and room_flagged(g, there, flag)
        for flag in (
            room_flag.kanassa,
            room_flag.yardrat,
            room_flag.al,
            room_flag.hell,
            room_flag.arlia,
            room_flag.neo,
            room_flag.cerria,
        )
    )


def sense_location(g: GameWorld, ch: char_data) -> str:
    """The name of the place where ch is, by its zone (and room), as a sense or a scouter tells it."""
    from dbat.entities.zone_utils import zone_place
    from dbat.olc.genzon import find_zone_by_thing

    message: str = ""  # a place none of the cases name
    roomnum = char_get_in_room(ch)
    num = zone_place(g, find_zone_by_thing(g, roomnum))
    if num == 2:
        message = "East of Nexus City"
    elif num in (3, 4, 5, 6, 7):
        if opt_lt(roomnum, room_vnum(795)):
            message = "Nexus City"
        else:
            message = "South Ocean"
    elif num in (8, 9, 10, 11):
        if opt_lt(roomnum, room_vnum(1133)):
            message = "South Ocean"
        elif opt_lt(roomnum, room_vnum(1179)):
            message = "Nexus Field"
        else:
            message = "Cherry Blossom Mountain"
    elif num in (12, 13):
        if opt_lt(roomnum, room_vnum(1287)):
            message = "Cherry Blossom Mountain"
        else:
            message = "Sandy Desert"
    elif num == 14:
        if opt_lt(roomnum, room_vnum(1428)):
            message = "Sandy Desert"
        elif opt_lt(roomnum, room_vnum(1484)):
            message = "Northern Plains"
        elif opt_lt(roomnum, room_vnum(1496)):
            message = "Korin's Tower"
        else:
            message = "Kami's Lookout"
    elif num == 15:
        if opt_lt(roomnum, room_vnum(1577)):
            message = "Kami's Lookout"
        elif opt_lt(roomnum, room_vnum(1580)):
            message = "Northern Plains"
        elif opt_lt(roomnum, room_vnum(1589)):
            message = "Kami's Lookout"
        else:
            message = "Shadow Forest"
    elif num == 16:
        message = "Shadow Forest"
    elif num in (17, 18):
        if opt_lt(roomnum, room_vnum(1715)):
            message = "Decrepit Area"
        else:
            message = "Inside Cherry Blossom Mountain"
    elif num == 19:
        message = "West City"
    elif num == 20:
        if opt_lt(roomnum, room_vnum(2012)) or opt_gt(roomnum, room_vnum(2070)):
            message = "West City"
        else:
            message = "Silver Mine"
    elif num == 21:
        if opt_lt(roomnum, room_vnum(2141)):
            message = "West City"
        else:
            message = "Hercule Beach"
    elif num == 22:
        message = "Vegetos City"
    elif num in (23, 24):
        if opt_lt(roomnum, room_vnum(2334)) or opt_gt(roomnum, room_vnum(2462)):
            message = "Vegetos City"
        else:
            message = "Vegetos Palace"
    elif num in (25, 26):
        if opt_lt(roomnum, room_vnum(2616)):
            message = "Blood Dunes"
        else:
            message = "Ancestral Mountains"
    elif num == 27:
        if opt_lt(roomnum, room_vnum(2709)):
            message = "Ancestral Mountains"
        elif opt_lt(roomnum, room_vnum(2736)):
            message = "Destopa Swamp"
        else:
            message = "Swamp Base"
    elif num == 28:
        message = "Pride Forest"
    elif num in (29, 30, 31):
        message = "Pride Tower"
    elif num == 32:
        message = "Ruby Cave"
    elif num == 34:
        message = "Utatlan City"
    elif num == 35:
        message = "Zenith Jungle"
    elif num in (40, 41, 42):
        message = "Ice Crown City"
    elif num == 43:
        if opt_lt(roomnum, room_vnum(4351)):
            message = "Ice Highway"
        else:
            message = "Topica Snowfield"
    elif num in (44, 45):
        message = "Glug's Volcano"
    elif num in (46, 47):
        message = "Platonic Sea"
    elif num == 48:
        message = "Slave City"
    elif num == 49:
        if opt_lt(roomnum, room_vnum(4915)):
            message = "Descent Down Icecrown"
        elif roomnum != room_vnum(4915) and opt_lt(roomnum, room_vnum(4994)):
            message = "Topica Snowfield"
        else:
            message = "Ice Highway"
    elif num == 50:
        message = "Mirror Shard Maze"
    elif num == 51:
        if opt_lt(roomnum, room_vnum(5150)):
            message = "Acturian Woods"
        elif opt_lt(roomnum, room_vnum(5165)):
            message = "Desolate Demesne"
        else:
            message = "Chateau Ishran"
    elif num == 52:
        message = "Wyrm Spine Mountain"
    elif num in (53, 54):
        message = "Aromina Hunting Preserve"
    elif num == 55:
        message = "Cloud Ruler Temple"
    elif num == 56:
        message = "Koltoan Mine"
    elif num == 78:
        message = "Orium Cave"
    elif num == 79:
        message = "Crystalline Forest"
    elif num in (80, 81, 82):
        message = "Tiranoc City"
    elif num == 83:
        message = "Great Oroist Temple"
    elif num == 84:
        if opt_lt(roomnum, room_vnum(8447)):
            message = "Elsthuan Forest"
        else:
            message = "Mazori Farm"
    elif num == 85:
        message = "Dres"
    elif num == 86:
        message = "Colvian Farm"
    elif num == 87:
        message = "Saint Alucia"
    elif num == 88:
        if opt_lt(roomnum, room_vnum(8847)):
            message = "Meridius Memorial"
        else:
            message = "Battlefields"
    elif num == 89:
        if opt_lt(roomnum, room_vnum(8954)):
            message = "Desert of Illusion"
        else:
            message = "Plains of Confusion"
    elif num == 90:
        message = "Shadowlas Temple"
    elif num == 92:
        message = "Turlon Fair"
    elif num == 97:
        message = "Wetlands"
    elif num == 98:
        if opt_lt(roomnum, room_vnum(9855)):
            message = "Wetlands"
        elif opt_lt(roomnum, room_vnum(9866)):
            message = "Kerberos"
        else:
            message = "Shaeras Mansion"
    elif num == 99:
        if opt_lt(roomnum, room_vnum(9907)):
            message = "Slavinos Ravine"
        elif opt_lt(roomnum, room_vnum(9960)):
            message = "Kerberos"
        else:
            message = "Furian Citadel"
    elif num in (100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115):
        message = "Namekian Wilderness"
    elif num == 116:
        if opt_lt(roomnum, room_vnum(11672)) or (
            opt_gt(roomnum, room_vnum(11672)) and opt_lt(roomnum, room_vnum(11698))
        ):
            message = "Senzu Village"
        else:
            message = "Guru's House"
    elif num in (117, 118, 119):
        message = "Crystalline Cave"
    elif num == 120:
        message = "Haven City"
    elif num == 121:
        if opt_lt(roomnum, room_vnum(12103)):
            message = "Haven City"
        else:
            message = "Serenity Lake"
    elif num == 122:
        message = "Serenity Lake"
    elif num == 123:
        message = "Kaiju Forest"
    elif num == 124:
        if opt_lt(roomnum, room_vnum(12480)):
            message = "Ortusian Temple"
        else:
            message = "Silent Glade"
    elif num == 125:
        message = "Near Serenity Lake"
    elif num in (130, 131):
        if opt_lt(roomnum, room_vnum(13153)):
            message = "Satan City"
        elif roomnum == room_vnum(13153):
            message = "West City"
        elif roomnum == room_vnum(13154):
            message = "Nexus City"
        else:
            message = "South Ocean"
    elif num == 132:
        if opt_lt(roomnum, room_vnum(13232)):
            message = "Frieza's Ship"
        else:
            message = "Namekian Wilderness"
    elif num == 133:
        message = "Elder Village"
    elif num == 134:
        message = "Satan City"
    elif num == 140:
        message = "Yardra City"
    elif num == 141:
        message = "Jade Forest"
    elif num == 142:
        message = "Jade Cliff"
    elif num == 143:
        message = "Mount Valaria"
    elif num in (149, 150):
        message = "Aquis City"
    elif num in (151, 152, 153):
        message = "Kanassan Ocean"
    elif num == 154:
        message = "Kakureta Village"
    elif num == 155:
        message = "Captured Aether City"
    elif num == 156:
        message = "Yunkai Pirate Base"
    elif num in (160, 161):
        message = "Janacre"
    elif num == 165:
        message = "Arlian Wasteland"
    elif num == 166:
        message = "Arlian Mine"
    elif num == 167:
        message = "Kilnak Caverns"
    elif num == 168:
        message = "Kemabra Wastes"
    elif num == 169:
        message = "Dark of Arlia"
    elif num == 174:
        message = "Fistarl Volcano"
    elif num in (175, 176):
        message = "Cerria Colony"
    elif num == 182:
        message = "Below Tiranoc"
    elif num == 196:
        message = "Ancient Castle"
    else:
        message = "Unknown."
    return message


def char_has_arms(g: GameWorld, ch: char_data) -> bool:
    """Whether ch has an arm to use (an NPC's, a sound one, or a cybernetic one), and isn't held so it can't."""
    arms = (
        (char_is_npc(ch) and (char_mob_flagged(ch, mob_flag.larm) or char_mob_flagged(ch, mob_flag.rarm)))
        or char_get_limb_condition(ch, 0) > 0
        or char_get_limb_condition(ch, 1) > 0
        or char_plr_flagged(ch, player_flag.crarm)
        or char_plr_flagged(ch, player_flag.clarm)
    )
    grappling, grappled = char_get_grappling(g, ch), char_get_grappled(g, ch)
    free = (
        (grappling is None and grappled is None)
        or (grappling is not None and char_get_grap(ch) == 3)
        or (grappled is not None and char_get_grap(ch) != 1 and char_get_grap(ch) != 4)
    )
    return arms and free


def _char_has_legs(g: GameWorld, ch: char_data) -> bool:
    """Whether ch has a leg to use, and isn't held so it can't (unlike an arm, a wrap leaves the legs free)."""
    legs = (
        (char_is_npc(ch) and (char_mob_flagged(ch, mob_flag.lleg) or char_mob_flagged(ch, mob_flag.rleg)))
        or char_get_limb_condition(ch, 2) > 0
        or char_get_limb_condition(ch, 3) > 0
        or char_plr_flagged(ch, player_flag.crleg)
        or char_plr_flagged(ch, player_flag.clleg)
    )
    grappling, grappled = char_get_grappling(g, ch), char_get_grappled(g, ch)
    free = (
        (grappling is None and grappled is None)
        or (grappling is not None and char_get_grap(ch) == 3)
        or (grappled is not None and char_get_grap(ch) != 1)
    )
    return legs and free


def limb_ok(g: GameWorld, ch: char_data, type_: int) -> bool:
    """Whether ch can use their arms (type_ 0) or legs (more than 0) just now, telling them why not."""
    from dbat.net.messages import act, act_target

    if char_is_npc(ch):
        return not (char_aff_flagged(ch, aff_flag.ensnared) and rand_number(g, 1, 100) <= 90)
    if char_get_grappling(g, ch) and char_get_grap(ch) != 3:
        send_to_char(g, ch, "You are too busy grappling!\r\n")
        return False
    if char_get_grappled(g, ch) and char_get_grap(ch) in (1, 4):
        send_to_char(g, ch, "You are unable to move while in this hold! Try using 'escape' to get out of it!\r\n")
        return False
    if playing_song(g, ch):
        return False
    if type_ == 0:
        if not char_has_arms(g, ch):
            send_to_char(g, ch, "You have no available arms!\r\n")
            return False
        if char_aff_flagged(ch, aff_flag.ensnared) and rand_number(g, 1, 100) <= 90:
            send_to_char(g, ch, "You are unable to move your arms while bound by this strong silk!\r\n")
            char_set_wait(ch, PULSE_1SEC)
            return False
        if char_aff_flagged(ch, aff_flag.ensnared):
            act(g, "You manage to break the silk ensnaring your arms!", True, ch, None, None, act_target(act_to.actor))
            act(g, "$n manages to break the silk ensnaring $s arms!", True, ch, None, None, act_target(act_to.room))
            char_aff_set(ch, aff_flag.ensnared, False)
        if char_get_equipment(ch, WEAR_WIELD1) and char_get_equipment(ch, WEAR_WIELD2):
            send_to_char(g, ch, "Your hands are full!\r\n")
            return False
    elif type_ > 0 and not _char_has_legs(g, ch):
        send_to_char(g, ch, "You have no working legs!\r\n")
        return False
    return True


# A sensei's room, by class
_SENSEI_ROOMS = {CLASS_ROSHI: 1131, CLASS_KABITO: 12098, CLASS_NAIL: 11683, CLASS_BARDOCK: 2267, CLASS_KRANE: 13012,
                 CLASS_TAPION: 8233, CLASS_PICCOLO: 1662, CLASS_ANDSIX: 1714, CLASS_DABURA: 6487, CLASS_FRIEZA: 4283,
                 CLASS_GINYU: 4290, CLASS_JINTO: 3499, CLASS_KURZAK: 16100, CLASS_TSUNA: 15009}  # fmt: skip


def sensei_location_id(s_id: int) -> room_vnum:
    """Where the sensei of class s_id teaches (300 for none)."""
    return room_vnum(_SENSEI_ROOMS.get(s_id, 300))


def _inc_share(current: float, amt: int, limit_max: bool, most: int) -> float:
    """incCur*()'s new share of most: current more amt's share, held to 1 if limit_max, and to 0 to 1."""
    new = current + (0.0 if most == 0 else float(abs(amt)) / float(most))
    if new != new:
        new = 0.0
    return clampHealth(_min1(new) if limit_max else new)


def incCurKI(g: GameWorld, ch: char_data, amt: int, limit_max: bool) -> int:
    ch.energy = _inc_share(ch.energy, amt, limit_max, getMaxKI(g, ch))
    return getCurKI(g, ch)


def incCurST(g: GameWorld, ch: char_data, amt: int, limit_max: bool) -> int:
    ch.stamina = _inc_share(ch.stamina, amt, limit_max, getMaxST(g, ch))
    return getCurST(g, ch)


def incCurHealth(g: GameWorld, ch: char_data, amt: int, limit_max: bool) -> int:
    """ch's health up by amt (as a part of their effective max PL); their PL after."""
    ch.health = _inc_share(ch.health, amt, limit_max, getEffMaxPL(g, ch))
    return getCurPL(g, ch)


def incCurLF(g: GameWorld, ch: char_data, amt: int, limit_max: bool) -> int:
    ch.life = _inc_share(ch.life, amt, limit_max, getMaxLF(g, ch))
    return getCurLF(g, ch)


def char_in_zone(g: GameWorld, ch: char_data) -> zone_vnum:
    """The number of the zone ch is in (who must be in a room)."""
    from dbat.entities.room_utils import room_get_zone

    return nn(room_get_zone(g, char_get_in_room(ch))).number


def check_skill(g: GameWorld, ch: char_data, skill: int) -> bool:
    """Whether they know the skill they are trying to use (an NPC always does)"""
    return not (not know_skill(g, ch, skill) and not char_is_npc(ch))


def playing_song(g: GameWorld, ch: char_data) -> bool:
    """Whether ch is playing a song, telling them so."""
    if char_get_powerattack(ch) > 0:
        send_to_char(g, ch, "You are currently playing a song! Enter the song command in order to stop!\r\n")
        return True
    return False


# An NPC's skill at anything, by the first level bound it's within
_NPC_SKILLS = ((10, 30, 50), (20, 45, 65), (30, 55, 70), (50, 65, 80), (70, 75, 90), (80, 85, 100), (90, 90, 100),
               (100, 95, 100), (110, 95, 105))  # fmt: skip


def init_skill(g: GameWorld, ch: char_data, snum: int) -> int:
    """ch's skill at snum for a try at it: a player's own (up to 118), or an NPC's roll by level."""
    if not char_is_npc(ch):
        skill = char_get_skill(ch, snum)
        if char_plr_flagged(ch, player_flag.transmission):
            skill += 4
        return min(skill, 118)
    level = char_get_level(ch)
    low, high = next(((lo, hi) for most, lo, hi in _NPC_SKILLS if level <= most), (100, 110))
    return rand_number(g, low, high)


def _race_has_tail(r_id: int) -> bool:
    return r_id in (RACE_ICER, RACE_BIO, RACE_SAIYAN, RACE_HALFBREED)


def char_has_tail(ch: char_data) -> bool:
    if not _race_has_tail(ch.race):
        return False
    if ch.race in (RACE_ICER, RACE_BIO):
        return char_plr_flagged(ch, player_flag.tail)
    return char_plr_flagged(ch, player_flag.stail)


def char_lose_tail(g: GameWorld, ch: char_data) -> None:
    """ch's tail, if they have one, off: left lying in the room, an oozaru reverting."""
    from dbat.systems.fight import remove_limb
    from dbat.systems.weather import oozaru_revert

    if not char_has_tail(ch):
        return
    if ch.race in (RACE_ICER, RACE_BIO):
        char_plr_set(ch, player_flag.tail, False)
        remove_limb(g, ch, 6)
        char_set_tail_growth(ch, 0)
    elif ch.race in (RACE_SAIYAN, RACE_HALFBREED):
        char_plr_set(ch, player_flag.stail, False)
        remove_limb(g, ch, 5)
        if char_plr_flagged(ch, player_flag.oozaru):
            oozaru_revert(g, ch)
        char_set_tail_growth(ch, 0)


def trans_req(ch: char_data, trans: int) -> int:
    """The base PL ch's race needs for its form of tier trans, by their transformation class (0 for none)."""
    requirement: int = 0
    if char_is_human(ch):
        _sw1 = trans
        if _sw1 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 1500000
            elif char_get_transclass(ch) == 2:
                requirement = 1800000
            elif char_get_transclass(ch) == 3:
                requirement = 2100000
        elif _sw1 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 37500000
            elif char_get_transclass(ch) == 2:
                requirement = 35000000
            elif char_get_transclass(ch) == 3:
                requirement = 32500000
        elif _sw1 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 200000000
            elif char_get_transclass(ch) == 2:
                requirement = 190000000
            elif char_get_transclass(ch) == 3:
                requirement = 185000000
        elif _sw1 == 4:
            if char_get_transclass(ch) == 1:
                requirement = 1400000000
            elif char_get_transclass(ch) == 2:
                requirement = 1200000000
            elif char_get_transclass(ch) == 3:
                requirement = 1100000000
    if char_is_halfbreed(ch):
        _sw2 = trans
        if _sw2 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 1500000
            elif char_get_transclass(ch) == 2:
                requirement = 1400000
            elif char_get_transclass(ch) == 3:
                requirement = 1200000
        elif _sw2 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 60000000
            elif char_get_transclass(ch) == 2:
                requirement = 55000000
            elif char_get_transclass(ch) == 3:
                requirement = 50000000
        elif _sw2 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 1200000000
            elif char_get_transclass(ch) == 2:
                requirement = 1050000000
            elif char_get_transclass(ch) == 3:
                requirement = 950000000
    if char_is_saiyan(ch):
        if char_plr_flagged(ch, player_flag.lssj):
            _sw3 = trans
            if _sw3 == 1:
                if char_get_transclass(ch) == 1:
                    requirement = 600000
                elif char_get_transclass(ch) == 2:
                    requirement = 500000
                elif char_get_transclass(ch) == 3:
                    requirement = 450000
            elif _sw3 == 2:
                if char_get_transclass(ch) == 1:
                    requirement = 300000000
                elif char_get_transclass(ch) == 2:
                    requirement = 250000000
                elif char_get_transclass(ch) == 3:
                    requirement = 225000000
        else:
            _sw4 = trans
            if _sw4 == 1:
                if char_get_transclass(ch) == 1:
                    requirement = 1400000
                elif char_get_transclass(ch) == 2:
                    requirement = 1200000
                elif char_get_transclass(ch) == 3:
                    requirement = 1100000
            elif _sw4 == 2:
                if char_get_transclass(ch) == 1:
                    requirement = 60000000
                elif char_get_transclass(ch) == 2:
                    requirement = 55000000
                elif char_get_transclass(ch) == 3:
                    requirement = 50000000
            elif _sw4 == 3:
                if char_get_transclass(ch) == 1:
                    requirement = 160000000
                elif char_get_transclass(ch) == 2:
                    requirement = 150000000
                elif char_get_transclass(ch) == 3:
                    requirement = 140000000
            elif _sw4 == 4:
                if char_get_transclass(ch) == 1:
                    requirement = 1800000000
                elif char_get_transclass(ch) == 2:
                    requirement = 1625000000
                elif char_get_transclass(ch) == 3:
                    requirement = 1400000000
    if char_is_namek(ch):
        _sw5 = trans
        if _sw5 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 400000
            elif char_get_transclass(ch) == 2:
                requirement = 360000
            elif char_get_transclass(ch) == 3:
                requirement = 335000
        elif _sw5 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 10000000
            elif char_get_transclass(ch) == 2:
                requirement = 9500000
            elif char_get_transclass(ch) == 3:
                requirement = 8000000
        elif _sw5 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 240000000
            elif char_get_transclass(ch) == 2:
                requirement = 220000000
            elif char_get_transclass(ch) == 3:
                requirement = 200000000
        elif _sw5 == 4:
            if char_get_transclass(ch) == 1:
                requirement = 950000000
            elif char_get_transclass(ch) == 2:
                requirement = 900000000
            elif char_get_transclass(ch) == 3:
                requirement = 875000000
    if char_is_icer(ch):
        _sw6 = trans
        if _sw6 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 550000
            elif char_get_transclass(ch) == 2:
                requirement = 500000
            elif char_get_transclass(ch) == 3:
                requirement = 450000
        elif _sw6 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 20000000
            elif char_get_transclass(ch) == 2:
                requirement = 17500000
            elif char_get_transclass(ch) == 3:
                requirement = 15000000
        elif _sw6 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 180000000
            elif char_get_transclass(ch) == 2:
                requirement = 150000000
            elif char_get_transclass(ch) == 3:
                requirement = 125000000
        elif _sw6 == 4:
            if char_get_transclass(ch) == 1:
                requirement = 880000000
            elif char_get_transclass(ch) == 2:
                requirement = 850000000
            elif char_get_transclass(ch) == 3:
                requirement = 820000000
    if char_is_majin(ch):
        _sw7 = trans
        if _sw7 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 2400000
            elif char_get_transclass(ch) == 2:
                requirement = 2200000
            elif char_get_transclass(ch) == 3:
                requirement = 2000000
        elif _sw7 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 50000000
            elif char_get_transclass(ch) == 2:
                requirement = 45000000
            elif char_get_transclass(ch) == 3:
                requirement = 40000000
        elif _sw7 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 1800000000
            elif char_get_transclass(ch) == 2:
                requirement = 1550000000
            elif char_get_transclass(ch) == 3:
                requirement = 1300000000
    if char_is_truffle(ch):
        _sw8 = trans
        if _sw8 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 3800000
            elif char_get_transclass(ch) == 2:
                requirement = 3600000
            elif char_get_transclass(ch) == 3:
                requirement = 3500000
        elif _sw8 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 400000000
            elif char_get_transclass(ch) == 2:
                requirement = 300000000
            elif char_get_transclass(ch) == 3:
                requirement = 200000000
        elif _sw8 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 1550000000
            elif char_get_transclass(ch) == 2:
                requirement = 1450000000
            elif char_get_transclass(ch) == 3:
                requirement = 1250000000
    if char_is_mutant(ch):
        _sw9 = trans
        if _sw9 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 200000
            elif char_get_transclass(ch) == 2:
                requirement = 180000
            elif char_get_transclass(ch) == 3:
                requirement = 160000
        elif _sw9 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 30000000
            elif char_get_transclass(ch) == 2:
                requirement = 27500000
            elif char_get_transclass(ch) == 3:
                requirement = 25000000
        elif _sw9 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 750000000
            elif char_get_transclass(ch) == 2:
                requirement = 700000000
            elif char_get_transclass(ch) == 3:
                requirement = 675000000
    if char_is_kai(ch):
        _sw10 = trans
        if _sw10 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 3250000
            elif char_get_transclass(ch) == 2:
                requirement = 3000000
            elif char_get_transclass(ch) == 3:
                requirement = 2850000
        elif _sw10 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 700000000
            elif char_get_transclass(ch) == 2:
                requirement = 650000000
            elif char_get_transclass(ch) == 3:
                requirement = 625000000
        elif _sw10 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 1500000000
            elif char_get_transclass(ch) == 2:
                requirement = 1300000000
            elif char_get_transclass(ch) == 3:
                requirement = 1250000000
    if char_is_konatsu(ch):
        _sw11 = trans
        if _sw11 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 2000000
            elif char_get_transclass(ch) == 2:
                requirement = 1800000
            elif char_get_transclass(ch) == 3:
                requirement = 1600000
        elif _sw11 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 250000000
            elif char_get_transclass(ch) == 2:
                requirement = 225000000
            elif char_get_transclass(ch) == 3:
                requirement = 200000000
        elif _sw11 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 1600000000
            elif char_get_transclass(ch) == 2:
                requirement = 1400000000
            elif char_get_transclass(ch) == 3:
                requirement = 1300000000
    if char_is_android(ch):
        _sw12 = trans
        if _sw12 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 1200000
            elif char_get_transclass(ch) == 2:
                requirement = 1000000
            elif char_get_transclass(ch) == 3:
                requirement = 850000
        elif _sw12 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 8500000
            elif char_get_transclass(ch) == 2:
                requirement = 8000000
            elif char_get_transclass(ch) == 3:
                requirement = 7750000
        elif _sw12 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 55000000
            elif char_get_transclass(ch) == 2:
                requirement = 50000000
            elif char_get_transclass(ch) == 3:
                requirement = 40000000
        elif _sw12 == 4:
            if char_get_transclass(ch) == 1:
                requirement = 325000000
            elif char_get_transclass(ch) == 2:
                requirement = 300000000
            elif char_get_transclass(ch) == 3:
                requirement = 275000000
        elif _sw12 == 5:
            if char_get_transclass(ch) == 1:
                requirement = 900000000
            elif char_get_transclass(ch) == 2:
                requirement = 800000000
            elif char_get_transclass(ch) == 3:
                requirement = 750000000
        elif _sw12 == 6:
            if char_get_transclass(ch) == 1:
                requirement = 1300000000
            elif char_get_transclass(ch) == 2:
                requirement = 1200000000
            elif char_get_transclass(ch) == 3:
                requirement = 1100000000
    if char_is_bio(ch):
        _sw13 = trans
        if _sw13 == 1:
            if char_get_transclass(ch) == 1:
                requirement = 2000000
            elif char_get_transclass(ch) == 2:
                requirement = 1800000
            elif char_get_transclass(ch) == 3:
                requirement = 1700000
        elif _sw13 == 2:
            if char_get_transclass(ch) == 1:
                requirement = 30000000
            elif char_get_transclass(ch) == 2:
                requirement = 25000000
            elif char_get_transclass(ch) == 3:
                requirement = 20000000
        elif _sw13 == 3:
            if char_get_transclass(ch) == 1:
                requirement = 235000000
            elif char_get_transclass(ch) == 2:
                requirement = 220000000
            elif char_get_transclass(ch) == 3:
                requirement = 210000000
        elif _sw13 == 4:
            if char_get_transclass(ch) == 1:
                requirement = 1500000000
            elif char_get_transclass(ch) == 2:
                requirement = 1300000000
            elif char_get_transclass(ch) == 3:
                requirement = 1150000000
    return requirement


def char_gain_tail(g: GameWorld, ch: char_data, announce: bool) -> None:
    """ch's tail back, if their race has one and they lack it (a saiyan's, under a full moon, makes an oozaru)."""
    from dbat.systems.weather import oozaru_transform

    if char_has_tail(ch):
        return
    if ch.race in (RACE_ICER, RACE_BIO):
        char_plr_set(ch, player_flag.tail, True)
    elif ch.race in (RACE_SAIYAN, RACE_HALFBREED):
        char_plr_set(ch, player_flag.stail, True)
        if char_moon_ok(g, ch):
            oozaru_transform(g, ch)


def cureStatusKnockedOut(g: GameWorld, ch: char_data, announce: bool) -> None:
    from dbat.commands.act_movement import carry_drop
    from dbat.net.messages import act, act_target

    if char_aff_flagged(ch, aff_flag.knocked):
        if announce:
            act(g, "@W$n@W is no longer senseless, and wakes up.@n", False, ch, None, None, act_target(act_to.room))
            send_to_char(g, ch, "You are no longer knocked out, and wake up!@n\r\n")
        carrier = char_get_carried_by(g, ch)
        if carrier is not None:
            carry_drop(g, carrier, 0 if char_get_alignment(carrier) > 50 else 1)
        char_aff_set(ch, aff_flag.knocked, False)
        char_set_position(ch, POS_SITTING)


def _cureStatusBurn(g: GameWorld, ch: char_data, announce: bool) -> None:
    from dbat.net.messages import act, act_target

    if char_aff_flagged(ch, aff_flag.burned):
        if announce:
            send_to_char(g, ch, "Your burns are healed now.\r\n")
            act(g, "$n@w's burns are now healed.@n", True, ch, None, None, act_target(act_to.room))
        char_aff_set(ch, aff_flag.burned, False)


def _cureStatusPoison(g: GameWorld, ch: char_data, announce: bool) -> None:
    """(quirk: said whether or not ch was poisoned)"""
    from dbat.entities.affect import affect_from_char
    from dbat.net.messages import act, act_target

    act(g, "@C$n@W suddenly looks a lot better!@b", False, ch, None, None, act_target(act_to.notvict))
    affect_from_char(g, ch, SPELL_POISON)


_LIMB_NAMES = ("", "right arm", "left arm", "right leg", "left leg")


def _restoreLimbs(g: GameWorld, ch: char_data, announce: bool) -> None:
    for limb in range(1, 5):
        if announce:
            if char_get_limb_condition(ch, limb - 1) <= 0:
                send_to_char(g, ch, "Your {} grows back!\r\n", _LIMB_NAMES[limb])
            elif char_get_limb_condition(ch, limb - 1) < 50:
                send_to_char(g, ch, "Your {} is no longer broken!\r\n", _LIMB_NAMES[limb])
        char_set_limb_condition(ch, limb - 1, 100)
    char_gain_tail(g, ch, announce)


def _restoreStatus(g: GameWorld, ch: char_data, announce: bool) -> None:
    cureStatusKnockedOut(g, ch, announce)
    _cureStatusBurn(g, ch, announce)
    _cureStatusPoison(g, ch, announce)


def restoreLF(ch: char_data, announce: bool) -> None:
    if not ch.life >= 1.0:
        ch.life = 1


def restore(g: GameWorld, ch: char_data, announce: bool) -> None:
    """ch whole again: vitals, limbs (and tail), status, life force."""
    restoreVitals(ch, announce)
    _restoreLimbs(g, ch, announce)
    _restoreStatus(g, ch, announce)
    restoreLF(ch, announce)


def restore_by(g: GameWorld, ch: char_data, healer: char_data) -> None:
    from dbat.net.messages import act, act_target

    restore(g, ch, True)
    act(g, "You have been fully healed by $N!", False, ch, None, healer, act_target(act_to.actor, even_asleep=True))


# Where a sensei's students start, by class
_SENSEI_START_ROOMS = {CLASS_ROSHI: 1130, CLASS_KABITO: 12098, CLASS_NAIL: 11683, CLASS_BARDOCK: 2268, CLASS_KRANE: 13009,
                       CLASS_TAPION: 8231, CLASS_PICCOLO: 1659, CLASS_ANDSIX: 1713, CLASS_DABURA: 6486,
                       CLASS_FRIEZA: 4282, CLASS_GINYU: 4289, CLASS_JINTO: 3499, CLASS_KURZAK: 16100,
                       CLASS_TSUNA: 15009}  # fmt: skip


def sensei_start_room(s_id: int) -> room_vnum:
    return room_vnum(_SENSEI_START_ROOMS.get(s_id, 300))


def resurrect(g: GameWorld, ch: char_data, mode: int) -> None:
    """A dead player back among the living: mode 1 an immortal's raising, others leave them weakened (0 for 40 hours,
    2 for 50, any other for 100)."""
    from dbat.commands.informative.look import look_at_room
    from dbat.entities.relocate import char_from_room, char_to_room
    from dbat.net.messages import act, act_target

    restore(g, ch, True)
    char_aff_set(ch, aff_flag.ethereal, False)
    char_aff_set(ch, aff_flag.spirit, False)
    char_plr_set(ch, player_flag.pdeath, False)
    char_from_room(g, ch)
    droom = char_get_droom(ch)
    if droom is not None and droom != room_vnum(0) and droom != room_vnum(1):
        char_to_room(g, ch, droom)
    else:
        char_to_room(g, ch, sensei_start_room(ch.chclass))
    look_at_room(g, char_get_in_room(ch), ch, 0)

    dur = 100
    if mode == 1:
        return
    if mode == 0:
        dur = 40
    elif mode == 2:
        dur = 50

    if char_get_level(ch) > 9:
        losschance = axion_dice(g, 0)
        send_to_char(
            g,
            ch,
            "@RThe the strain of this type of revival has caused you to be in a weakened state for a few hours (Game time)! Strength, constitution, wisdom, intelligence, speed, and agility have been reduced by a fifth for the duration.@n\r\n",
        )
        str_ = -1 * cdiv(ch.real_abils.str, 5)
        intel = -1 * cdiv(ch.real_abils.intel, 5)
        wis = -1 * cdiv(ch.real_abils.wis, 5)
        spd = -1 * cdiv(ch.real_abils.cha, 5)
        con = -1 * cdiv(ch.real_abils.con, 5)
        agl = -1 * cdiv(ch.real_abils.dex, 5)
        assign_affect(g, ch, aff_flag.weakened_state, SKILL_WARP, dur, str_, con, intel, agl, wis, spd)
        if losschance >= 100:
            psloss = rand_number(g, 100, 300)
            char_set_practice_points(g, ch, char_get_practice_points(g, ch) - psloss)
            send_to_char(g, ch, "@R...and a loss of @r{:d}@R PS!@n", psloss)
            if char_get_practice_points(g, ch) < 0:
                char_set_practice_points(g, ch, 0)
    char_set_deathtime(ch, 0)
    act(g, "$n's body forms in a pool of @Bblue light@n.", True, ch, None, None, act_target(act_to.room))


def find_zone(g: GameWorld, vnum: zone_vnum) -> zone_data | None:
    """(zones.cpp)"""
    return g.zones.find(vnum)


def know_skill(g: GameWorld, ch: char_data, skill: int) -> bool:
    """Whether ch has skill, telling them they don't."""
    if char_get_skill(ch, skill) > 0:
        return True
    send_to_char(g, ch, "You do not know how to perform {}.\r\n", g.spell_info[skill].name)
    return False


def is_soft_cap(ch: char_data, type_: int, mult: float) -> bool:
    """Whether ch has reached the soft cap of their level for a power (type 0 PL, 1 ki, 2 stamina), or for all of
    them together, as their race caps; always for an NPC, never at level 100."""
    from dbat.systems.races import SOFTCAP_FIXED, SOFTCAP_VARIABLE, calc_soft_cap, race_soft_cap_type

    if char_is_npc(ch):
        return True
    if ch.level >= 100:
        return False
    cur_cap = calc_soft_cap(ch) * mult
    against = 0
    kind = race_soft_cap_type(ch)
    if kind == SOFTCAP_FIXED:
        against = (getBasePL(ch), getBaseKI(ch), getBaseST(ch))[type_] if 0 <= type_ <= 2 else 0
    elif kind == SOFTCAP_VARIABLE:
        against = getBasePL(ch) + getBaseKI(ch) + getBaseST(ch)
        if char_is_android(ch) and type_ > 0:
            cur_cap += type_
    return against >= cur_cap


def char_is_assassin(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_ASSASSIN) > 0


def char_is_saiba(ch: char_data) -> bool:
    return ch.race == RACE_SAIBA


def char_is_ogre(ch: char_data) -> bool:
    return ch.race == RACE_OGRE


def char_is_yardratian(ch: char_data) -> bool:
    return ch.race == RACE_YARDRATIAN


def char_can_grand_master(ch: char_data) -> bool:
    return char_is_human(ch)


def die_follower(g: GameWorld, ch: char_data) -> None:
    """Called when a character that follows/is followed dies."""
    from dbat.entities.iterate import char_followers

    if char_get_master(g, ch) is not None:
        stop_follower(g, ch)
    for fol in char_followers(g, ch):
        stop_follower(g, fol)


def char_plr_toggle(ch: char_data, flag: player_flag) -> bool:
    if ch.player_specials is None:
        return False
    flags = ch.player_specials.player_flags
    flags.toggle(flag)
    return flags.test(flag)


def char_prf_toggle(g: GameWorld, ch: char_data, flag: pref_flag) -> bool:
    pref = char_get_pref(g, ch)
    pref.toggle(flag)
    return pref.test(flag)


def char_aff_toggle(ch: char_data, flag: aff_flag) -> bool:
    ch.affected_by.toggle(flag)
    return ch.affected_by.test(flag)


def char_class_abbr(ch: char_data) -> str:
    return class_abbrevs[ch.chclass]


def char_race_abbr(ch: char_data) -> str:
    return race_abbrevs[ch.race]


def ghostify(g: GameWorld, ch: char_data) -> None:
    restore(g, ch, True)
    char_aff_set(ch, aff_flag.spirit, True)
    char_aff_set(ch, aff_flag.ethereal, True)

    if not char_prf_flagged(g, ch, pref_flag.lkeep):
        if char_plr_flagged(ch, player_flag.clleg):
            char_plr_set(ch, player_flag.clleg, False)
        if char_plr_flagged(ch, player_flag.crleg):
            char_plr_set(ch, player_flag.crleg, False)
        if char_plr_flagged(ch, player_flag.crarm):
            char_plr_set(ch, player_flag.crarm, False)
        if char_plr_flagged(ch, player_flag.clarm):
            char_plr_set(ch, player_flag.clarm, False)

    char_aff_set(ch, aff_flag.knocked, False)
    char_aff_set(ch, aff_flag.sleep, False)
    char_aff_set(ch, aff_flag.paralyze, False)


def teleport_to(g: GameWorld, ch: char_data, rnum: room_vnum | None) -> None:
    from dbat.commands.informative.look import look_at_room
    from dbat.entities.relocate import char_from_room, char_to_room
    from dbat.systems.fight import update_pos

    char_from_room(g, ch)
    char_to_room(g, ch, rnum)
    look_at_room(g, ch.in_room, ch, 0)
    update_pos(g, ch)


def _in_room_range(g: GameWorld, ch: char_data, low_rnum: int, high_rnum: int) -> bool:
    return ch.in_room is not None and room_vnum(low_rnum) <= ch.in_room <= room_vnum(high_rnum)


def in_past(g: GameWorld, ch: char_data) -> bool:
    from dbat.entities.room_utils import room_flagged

    return room_flagged(g, ch.in_room, room_flag.past)


def is_newbie(ch: char_data) -> bool:
    return char_get_level(ch) < 9


def in_northran(g: GameWorld, ch: char_data) -> bool:
    return _in_room_range(g, ch, 17900, 17999)


def _getCurPLPercent(g: GameWorld, ch: char_data) -> float:
    return float(getCurPL(g, ch)) / float(getMaxPL(g, ch))


def getCurHealthPercent(g: GameWorld, ch: char_data) -> float:
    return _getCurPLPercent(g, ch)


def dispel_ash(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.extract import extract_obj
    from dbat.entities.iterate import room_contents
    from dbat.entities.objects import obj_get_vnum

    ash = None
    for obj in room_contents(g, ch.in_room):
        if obj_get_vnum(g, obj) == obj_vnum(1306):
            ash = obj

    if ash is not None:
        roll = axion_dice(g, 0)
        bonus = {3: 0, 2: 10, 1: 20}.get(ash.cost)
        if bonus is not None and char_get_aff_abils_intel(ch) + bonus > roll:
            act(
                g,
                "@GYou clear the air with the shockwaves of your power!@n",
                True,
                ch,
                ash,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@G clears the air with the shockwaves of $s power!@n",
                True,
                ch,
                ash,
                None,
                act_target(act_to.room),
            )
            extract_obj(g, ash)


def sec_roll_check(g: GameWorld, ch: char_data) -> bool:
    figure = int(10 + char_get_level(ch) * 1.6)

    chance = axion_dice(g, 0) + axion_dice(g, 0) + rand_number(g, 0, 20)

    return figure >= chance


def gear_exp(g: GameWorld, ch: char_data, exp: int) -> int:
    if char_is_npc(ch):
        return 0

    ratio = 2 * speednar(g, ch)
    ratio += 1.0
    return int64(int(exp * ratio))


def purge_homing(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.extract import extract_obj
    from dbat.entities.iterate import room_contents
    from dbat.entities.objects import obj_get_vnum

    for obj in room_contents(g, ch.in_room):
        if obj_get_vnum(g, obj) in (obj_vnum(80), obj_vnum(81)):
            if obj_get_target(g, obj) is ch or obj_get_user(g, obj) is ch:
                act(
                    g,
                    "$p @wloses its target and flies off into the distance.@n",
                    True,
                    None,
                    obj,
                    None,
                    act_target(act_to.room),
                )
                extract_obj(g, obj)
                continue


def _char_is_shadow_dragon(g: GameWorld, ch: char_data, vnum: mob_vnum) -> bool:
    return char_is_npc(ch) and char_get_mob_vnum(g, ch) == vnum


def char_is_shadow_dragon1(g: GameWorld, ch: char_data) -> bool:
    return _char_is_shadow_dragon(g, ch, SHADOW_DRAGON1_VNUM)


def char_is_shadow_dragon2(g: GameWorld, ch: char_data) -> bool:
    return _char_is_shadow_dragon(g, ch, SHADOW_DRAGON2_VNUM)


def char_is_shadow_dragon3(g: GameWorld, ch: char_data) -> bool:
    return _char_is_shadow_dragon(g, ch, SHADOW_DRAGON3_VNUM)


def char_is_shadow_dragon4(g: GameWorld, ch: char_data) -> bool:
    return _char_is_shadow_dragon(g, ch, SHADOW_DRAGON4_VNUM)


def char_is_shadow_dragon5(g: GameWorld, ch: char_data) -> bool:
    return _char_is_shadow_dragon(g, ch, SHADOW_DRAGON5_VNUM)


def char_is_shadow_dragon6(g: GameWorld, ch: char_data) -> bool:
    return _char_is_shadow_dragon(g, ch, SHADOW_DRAGON6_VNUM)


def char_is_shadow_dragon7(g: GameWorld, ch: char_data) -> bool:
    return _char_is_shadow_dragon(g, ch, SHADOW_DRAGON7_VNUM)


def _char_is_fullpssj(ch: char_data) -> bool:
    return (
        (char_is_saiyan(ch) or char_is_halfbreed(ch))
        and char_plr_flagged(ch, player_flag.fpssj)
        and char_plr_flagged(ch, player_flag.trans1)
    )


def char_is_nonptrans(ch: char_data) -> bool:
    return (
        char_is_human(ch)
        or ((char_is_saiyan(ch) or char_is_halfbreed(ch)) and not _char_is_fullpssj(ch) and not char_plr_flagged(ch, player_flag.lssj) and not char_plr_flagged(ch, player_flag.oozaru))
        or char_is_namek(ch) or char_is_mutant(ch) or char_is_icer(ch) or char_is_kai(ch) or char_is_konatsu(ch)
        or char_is_demon(ch) or char_is_kanassan(ch)
    )  # fmt: skip


def char_is_weighted(g: GameWorld, ch: char_data) -> bool:
    """Always false (quirk): it compares the effective max PL with itself."""
    return getEffMaxPL(g, ch) < getEffMaxPL(g, ch)


def roll_pursue(g: GameWorld, ch: char_data | None, vict: char_data | None) -> bool:
    from dbat.entities.iterate import char_followers
    from dbat.entities.relocate import char_from_room, char_to_room
    from dbat.entities.room_utils import room_flagged
    from dbat.systems.fight import stop_fighting

    perc = axion_dice(g, 0)

    if ch is None or vict is None:
        return False

    if not char_is_npc(ch):
        skill = char_get_skill(ch, SKILL_PURSUIT)
    elif char_is_npc(ch) and not char_mob_flagged(ch, mob_flag.sentinel):
        skill = char_get_level(ch)
        if room_flagged(g, vict.in_room, room_flag.nomob):
            skill = -1
    else:
        skill = -1

    if not char_is_npc(vict):
        if char_is_npc(ch) and vict.desc is None:
            skill = -1

    if skill > perc:
        inroom = ch.in_room
        act(g, "@C$n@R pursues after the fleeing @c$N@R!@n", True, ch, None, vict, act_target(act_to.notvict))
        char_from_room(g, ch)
        char_to_room(g, ch, vict.in_room)
        act(g, "@GYou pursue right after @c$N@G!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@C$n@R pursues after you!@n", True, ch, None, vict, act_target(act_to.vict))
        act(g, "@C$n@R pursues after the fleeing @c$N@R!@n", True, ch, None, vict, act_target(act_to.notvict))

        if ch.followers:
            for fol in char_followers(g, ch):
                if (
                    fol.in_room == inroom and fol.position >= POS_STANDING
                    and (not char_aff_flagged(ch, aff_flag.zanzoken) or (char_aff_flagged(ch, aff_flag.group) and char_aff_flagged(fol, aff_flag.group)))
                ):  # fmt: skip
                    act(g, "You follow $N.", True, fol, None, ch, act_target(act_to.actor))
                    act(g, "$n follows after $N.", True, fol, None, ch, act_target(act_to.notvict))
                    act(g, "$n follows after you.", True, fol, None, ch, act_target(act_to.vict))
                    char_from_room(g, fol)
                    char_to_room(g, fol, ch.in_room)
        char_aff_set(vict, aff_flag.pursuit, False)
        return True
    send_to_char(g, ch, "@RYou fail to pursue after them!@n\r\n")
    if char_get_fighting(g, ch) is not None:
        stop_fighting(g, ch)
    if char_get_fighting(g, vict) is not None:
        stop_fighting(g, vict)
    return False


def sense_memory_write(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """This writes a player's sense memory to file: vict, remembered last."""
    from dbat.db.fileop import player_path
    from dbat.io.load_error import load_error
    from dbat.io.reader import line_cursor, scan_ints, text_reader
    from dbat.io.writer import text_writer

    id_sample = [0]

    # Read Sense File
    path = player_path(SENSE_FILE, char_get_name(ch))
    if path is None:
        senseCreate(ch)
        return
    try:
        file = text_reader.open(path)
    except load_error:
        return
    # At least 498 ids are read, the last one standing in for those past the end (quirk); a file of more lines than
    # that is read whole, where the old fixed list ran past its end
    idnums: list[int] = []
    lines = line_cursor(file)
    while not lines.eof or len(idnums) < 498:
        lines.next()
        scan_ints(lines.line.split("\0", 1)[0], id_sample)
        idnums.append(id_sample[0])

    # Write Sense File
    remembered = raw_or_none(char_get_mob_vnum(g, vict)) if char_is_npc(vict) else vict.id
    out = text_writer(path, True)
    for x in range(len(idnums)):
        if (x == 0 or idnums[x - 1] != idnums[x]) and idnums[x] != remembered:
            out.print("{:d}\n", idnums[x])

    out.print("{:d}\n", remembered)

    if not out.commit():
        mud_log("ERROR: could not save sense memory file, {}, to filename, {}.", char_get_name(ch), path)


# The PL a player needs to bear each gravity, as uint16_t (quirk: the C++ truncates the table's thresholds to 16 bits;
# a gravity not in the table needs 0)
_GRAV_THRESHOLDS = {
    10: 5000, 20: 20000, 30: 50000, 40: 100000, 50: 200000, 100: 400000, 200: 1000000, 300: 5000000, 400: 8000000,
    500: 15000000, 1000: 25000000, 5000: 100000000, 10000: 200000000,
}  # fmt: skip


def _sensei_grav_tolerance(s_id: int) -> int:
    return 10 if s_id == CLASS_BARDOCK else 0


def _can_tolerate_gravity(g: GameWorld, ch: char_data, grav: int) -> bool:
    if char_is_npc(ch):
        return True
    tolerance = max(0, _sensei_grav_tolerance(ch.chclass))
    if tolerance >= grav:
        return True
    return getMaxPL(g, ch) >= uint16(_GRAV_THRESHOLDS.get(grav, 0))


def calcGravCost(g: GameWorld, ch: char_data, num: int) -> bool:
    from dbat.entities.room_utils import room_get_gravity

    cost = 0
    if not _can_tolerate_gravity(g, ch, room_get_gravity(g, ch.in_room)):
        cost = room_get_gravity(g, ch.in_room) ^ 2  # (quirk: a bitwise xor, meant a square)

    if not num:
        if cost:
            send_to_char(g, ch, "You sweat bullets straining against the current gravity.\r\n")
        if getCurST(g, ch) > cost:
            decCurST(g, ch, cost, 0)
            return True
        decCurST(g, ch, cost, 0)
        return False
    return getCurST(g, ch) > cost + num


_CHARGE_NEEDED = (49, 44, 39, 34, 29, 24, 19, 14, 9, 4)


def check_points(g: GameWorld, ch: char_data, ki: int, st: int) -> bool:
    """Whether they have enough stamina or charged ki to preform the skill"""
    if char_get_preference(ch) == PREFERENCE_H2H and ch.charge >= getMaxKI(g, ch) * 0.1:
        st = int(st - st * 0.5)

    fail = False
    if char_is_npc(ch):
        if getCurKI(g, ch) < ki:
            send_to_char(g, ch, "You do not have enough ki!\r\n")
            fail = True
        if getCurST(g, ch) < st:
            send_to_char(g, ch, "You do not have enough stamina!\r\n")
            fail = True
    else:
        if not calcGravCost(g, ch, st) and ki <= 0:
            send_to_char(g, ch, "You do not have enough stamina to perform it in this gravity!\r\n")
            return False
        if ch.charge < ki:
            send_to_char(g, ch, "You do not have enough ki charged.\r\n")
            perc = int(getMaxKI(g, ch) * 0.01)
            for times in _CHARGE_NEEDED:
                if ki >= perc * times:
                    send_to_char(g, ch, str_format("You need at least {:d} percent charged.\r\n", times + 1))
                    break
            else:
                if ki >= 1:
                    send_to_char(g, ch, "You need at least 1 percent charged.\r\n")
            fail = True
        if char_is_nonptrans(ch):
            if char_plr_flagged(ch, player_flag.trans1):
                st = int(st - st * 0.2)
            elif char_plr_flagged(ch, player_flag.trans2):
                st = int(st - st * 0.4)
            elif char_plr_flagged(ch, player_flag.trans3):
                st = int(st - st * 0.6)
            elif char_plr_flagged(ch, player_flag.trans4):
                st = int(st - st * 0.8)
        if getCurST(g, ch) < st:
            send_to_char(g, ch, "You do not have enough stamina.\r\n@C{}@n needed.\r\n", add_commas(st))
            fail = True
    return not fail


def pcost(g: GameWorld, ch: char_data, ki: float, st: int) -> None:
    """Subtract the stamina or ki required"""
    if char_get_level(ch) > 1 and not char_is_npc(ch):
        if ki == 0:
            before = int32(getCurST(g, ch))  # (an int in the C++: the stamina is cut to 32 bits)
            if calcGravCost(g, ch, 0):
                if before > getCurST(g, ch):
                    send_to_char(g, ch, "You exert more stamina in this gravity.\r\n")
        if ch.charge <= getMaxKI(g, ch) * ki:
            ch.charge = 0
        if ch.charge > getMaxKI(g, ch) * ki:
            ch.charge = int(ch.charge - getMaxKI(g, ch) * ki)
        if ch.charge < 0:
            ch.charge = 0
        if ch.kaioken > 0:
            st += cdiv(st, 20) * ch.kaioken
        if char_aff_flagged(ch, aff_flag.hass):
            st = int(st + st * 0.3)
        if not char_is_npc(ch) and char_get_bonuses(ch, BONUS_HARDWORKER) > 0:
            st = int(st - st * 0.25)
        elif not char_is_npc(ch) and char_get_bonuses(ch, BONUS_SLACKER) > 0:
            st = int(st + st * 0.25)
        if char_is_icer(ch):
            for flag, mult in (
                (player_flag.trans1, 1.05),
                (player_flag.trans2, 1.1),
                (player_flag.trans3, 1.15),
                (player_flag.trans4, 1.20),
            ):
                if char_plr_flagged(ch, flag):
                    st = int(st * mult)
                    break
        if char_get_preference(ch) == PREFERENCE_H2H and ch.charge >= getMaxKI(g, ch) * 0.1:
            st = int(st - st * 0.5)
            ch.charge -= st
            if ch.charge < 0:
                ch.charge = 0
        if char_is_nonptrans(ch):
            for flag, cut in (
                (player_flag.trans1, 0.2),
                (player_flag.trans2, 0.4),
                (player_flag.trans3, 0.6),
                (player_flag.trans4, 0.8),
            ):
                if char_plr_flagged(ch, flag):
                    st = int(st - st * cut)
                    break
        decCurST(g, ch, st, 0)
    if char_is_npc(ch):
        decCurKI(g, ch, int(ki), 0)
        decCurST(g, ch, st, 0)


def _armor_evolve(ch: char_data) -> int:
    molt = ch.moltlevel
    for most, value in ((5, 8), (10, 12), (20, 15), (30, 20), (40, 30), (50, 50), (75, 100), (100, 150), (500, 200)):
        if molt <= most:
            return value
    return 220


def handle_evolution(g: GameWorld, ch: char_data, dmg: int) -> None:
    # Reject NPCs and non-arlians
    if char_is_npc(ch) or not char_is_arlian(ch):
        return

    moltgain = int(dmg * 0.5)
    level = char_get_level(ch)
    if level == 100:
        moltgain += 100000
    elif level >= 90:
        moltgain += level * 1000
    elif level >= 75:
        moltgain += level * 500
    elif level >= 50:
        moltgain += level * 250
    elif level >= 10:
        moltgain += level * 50

    ch.moltexp += moltgain

    if char_aff_flagged(ch, aff_flag.spirit):
        send_to_char(
            g,
            ch,
            "You are dead and all evolution experience is reduced. Gains are divided by 100 or reduced to a minimum of 1.\r\n",
        )
        moltgain = cdiv(moltgain, 100)  # (after it was added: quirk)

    if ch.moltexp > molt_threshold(ch):
        if ch.moltlevel <= level * 2 or level >= 100:
            ch.moltexp = 0
            ch.moltlevel += 1
            rand1 = 0.02
            rand2 = 0.03
            if rand_number(g, 1, 4) == 3:
                rand1 += 0.02
                rand2 += 0.02
            elif rand_number(g, 1, 4) >= 3:
                rand1 += 0.01
                rand2 += 0.01
            plgain = int(getBasePL(ch) * rand1)
            stamgain = int(getBaseST(ch) * rand2)
            armorgain = _armor_evolve(ch)
            gainBasePL(ch, plgain, False)
            gainBaseST(ch, stamgain, False)
            ch.armor += armorgain
            if ch.armor > 50000:
                ch.armor = 50000
            act(
                g,
                "@gYour @De@Wx@wo@Ds@Wk@we@Dl@We@wt@Do@Wn@g begins to crack. You quickly shed it and reveal a stronger version that was growing beneath it! At the same time you feel your adrenal sacs to be more efficient@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@G$n's@g @De@Wx@wo@Ds@Wk@we@Dl@We@wt@Do@Wn@g begins to crack. Suddenly $e sheds the damaged @De@Wx@wo@Ds@Wk@we@Dl@We@wt@Do@Wn and reveals a stronger version that had been growing underneath!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            send_to_char(g, ch, "@D[@RPL@W: @G+{}@D] [@gStamina@W: @G+{}@D] [@wArmor Index@W: @G+{}@D]@n\r\n",
                         add_commas(plgain), add_commas(stamgain), "50k CAP" if ch.armor >= 50000 else add_commas(armorgain))  # fmt: skip
        else:
            send_to_char(
                g,
                ch,
                "@gYou are unable to evolve while your evolution level is higher than twice your character level.@n\r\n",
            )


def handle_speed(g: GameWorld, ch: char_data | None, vict: char_data | None) -> int:
    if ch is None or vict is None:  # Ruh roh
        return 0

    mine, theirs = char_get_speedi(g, ch), char_get_speedi(g, vict)
    if mine > theirs * 4:
        return 15
    if mine > theirs * 2:
        return 10
    if mine > theirs:
        return 5
    if mine * 4 < theirs:
        return -15
    if mine * 2 < theirs:
        return -10
    if mine < theirs:
        return -5
    return 0


def setCurHealth(ch: char_data, amt: int) -> int:
    """Changes nothing: the legacy hit field this stored into no longer exists."""
    return max(0, abs(amt))


# What each strike costs in stamina, as a 1/this share of the max PL
_PHYSICAL_COSTS = {
    SKILL_PUNCH: 500, SKILL_KICK: 350, SKILL_ELBOW: 400, SKILL_KNEE: 300, SKILL_UPPERCUT: 200, SKILL_ROUNDHOUSE: 150,
    SKILL_HEELDROP: 80, SKILL_SLAM: 90,
}  # fmt: skip


def physical_cost(g: GameWorld, ch: char_data, skill: int) -> int:
    share = _PHYSICAL_COSTS.get(skill)
    result = cdiv(getEffMaxPL(g, ch), share) if share is not None else 0

    cou1 = 1 + rand_number(g, 1, 20)
    cou2 = cou1 + rand_number(g, 1, 6)

    result += rand_number(g, cou1, cou2)

    style = char_get_skills_base(ch, SKILL_STYLE)
    if style >= 100:
        result = int(result - result * 0.4)
    elif style >= 75:
        if char_is_tsuna(ch):
            result = int(result - result * 0.40)
        elif char_is_tapion(ch) and skill in (SKILL_PUNCH, SKILL_KICK):
            result = int(result - result * 0.35)
        elif char_is_jinto(ch):
            result = int(result - result * (0.45 if char_get_skills_base(ch, skill) >= 100 else 0.25))
        else:
            result = int(result - result * 0.25)
    elif style >= 50:
        result = int(result - result * 0.25)

    if char_is_android(ch):
        result = int(result * 0.25)

    return result


# The PL a fighter needs to move in each gravity (a bardock or an npc in 10 needs none)
_GRAV_NEEDS = {
    10: 5000, 20: 20000, 30: 50000, 40: 100000, 50: 200000, 100: 400000, 200: 1000000, 300: 5000000, 400: 8000000,
    500: 15000000, 1000: 25000000, 5000: 100000000, 10000: 200000000,
}  # fmt: skip


def can_grav(g: GameWorld, ch: char_data) -> bool:
    """Gravity Related"""
    from dbat.entities.room_utils import room_get_gravity

    grav = room_get_gravity(g, ch.in_room)
    need = _GRAV_NEEDS.get(grav)
    if (
        need is not None
        and getEffMaxPL(g, ch) < need
        and (grav != 10 or (not char_is_bardock(ch) and not char_is_npc(ch)))
    ):
        send_to_char(g, ch, "You are hardly able to move in this gravity!\r\n")
        return False
    return True


def chance_to_hit(g: GameWorld, ch: char_data) -> int:
    num = axion_dice(g, 0)

    if char_is_npc(ch):
        return num

    if char_get_conditions(g, ch, DRUNK) > 4:
        num += char_get_conditions(g, ch, DRUNK)

    return num


def setStatusKnockedOut(ch: char_data) -> None:
    char_aff_set(ch, aff_flag.knocked, True)
    if char_aff_flagged(ch, aff_flag.flying):
        char_aff_set(ch, aff_flag.flying, False)
        ch.altitude = 0
    ch.position = POS_SLEEPING


def char_is_mechanical(ch: char_data) -> bool:
    return ch.race == RACE_MECHANICAL


def _char_can_carry_obj(g: GameWorld, ch: char_data, obj: obj_data) -> bool:
    return char_get_carry_weight(ch) + obj_get_weight(obj) <= getMaxCarryWeight(g, ch) and char_get_carry_items(
        ch
    ) + 1 <= char_can_carry_n(ch)


def char_can_get_obj(g: GameWorld, ch: char_data, obj: obj_data) -> bool:
    return (
        obj_wear_flagged(obj, wear_flag.take)
        and obj_get_sitting(g, obj) is None
        and _char_can_carry_obj(g, ch, obj)
        and char_can_see_obj(g, ch, obj)
    )


def char_adm_set(ch: char_data, flag: admin_flag, on: bool) -> None:
    ch.admflags.set(flag, on)


def char_get_player_specials(ch: char_data) -> player_special_data | None:
    return ch.player_specials


def isWeightedPL(g: GameWorld, ch: char_data) -> bool:
    return getMaxPL(g, ch) > getEffMaxPL(g, ch)


_PARTY_PLCOL = ("@r", "@y", "@Y", "@G", "")
_PARTY_EXHAUST = ("Exhausted", "Strained", "Very Tired", "Tired", "Kinda Tired", "Very Winded", "Winded", "Energetic",
                  "?????????")  # fmt: skip
_PARTY_EXCOL = ("@r", "@R", "@R", "@M", "@M", "@M", "@G", "@g", "@w")


def _party_member(g: GameWorld, member: char_data) -> tuple[int, int, int, int]:
    """A party member's health for report_party_health(): (PL percent, its colour, charge percent, stamina's place)."""
    plperc = cdiv(getCurPL(g, member) * 100, getEffMaxPL(g, member))
    kiperc = cdiv(char_get_charge(member) * 100, getMaxKI(g, member))
    plc = 3 if plperc >= 80 else 2 if plperc >= 50 else 1 if plperc >= 30 else 0
    st = getCurST(g, member)
    most = getMaxST(g, member)
    stf = float(st)  # as the C++ compares an int64_t with a double
    if st >= most:
        stam = 7
    elif stf >= most * 0.9:
        stam = 6
    elif stf >= most * 0.8:
        stam = 5
    elif stf >= most * 0.7:
        stam = 4
    elif stf >= most * 0.5:
        stam = 3
    elif stf >= most * 0.4:
        stam = 2
    elif stf >= most * 0.2:
        stam = 1
    else:
        stam = 0
    return plperc, plc, kiperc, stam


def report_party_health(g: GameWorld, ch: char_data) -> str:
    """The group's health, four members across, for the prompt."""
    if not char_aff_flagged(ch, aff_flag.group):
        return ""
    if not ch.followers and char_get_master(g, ch) is None:
        return ""

    party: list[char_data] = []
    health: list[tuple[int, int, int, int]] = []

    def add(member: char_data) -> None:
        party.append(member)
        health.append(_party_member(g, member))

    if ch.followers:
        heading = str_format("@D[@BG@D]-------@mF@D------- -------@mF@D------- -------@mF@D------- -------@mF@D-------[@BG@D] <@RV@Y{}@R>@n\n",
                             add_commas(char_get_combatexpertise(ch)))  # fmt: skip
        count = 0
        for fol in char_followers(g, ch):
            if not char_aff_flagged(fol, aff_flag.group):
                continue
            if fol is not ch:
                count += 1
                if count <= 4:
                    add(fol)
    else:
        master = char_get_master(g, ch)
        if master is None or not char_aff_flagged(master, aff_flag.group):
            return ""
        heading = "@D[@BG@D]-------@YL@D------- -------@mF@D------- -------@mF@D------- -------@mF@D-------[@BG@D]@n\n"
        add(master)
        count = 1
        for foll in char_followers(g, master):
            if not char_aff_flagged(foll, aff_flag.group):
                continue
            if foll is not ch:
                count += 1
                if count <= 4:
                    add(foll)

    names = [get_i_name(ch, party[i]) if i < len(party) else "Empty" for i in range(4)]
    stats = [health[i] if i < len(health) else (0, 4, 0, 8) for i in range(4)]
    result2 = str_format("@D[@BR@D]@C{:<15} {:<15} {:<15} {:<15}@D[@BR@D]@n\n", *names)
    result3 = str_format("@D[@BO@D]@RPL@D:{}{:>11d}@w{} @RPL@D:{}{:>11d}@w{} @RPL@D:{}{:>11d}@w{} @RPL@D:{}{:>11d}@w{}@D[@BO@D]@n\n",
                         *[x for p, c, _, _ in stats for x in (_PARTY_PLCOL[c], p, "%")])  # fmt: skip
    result4 = str_format("@D[@BU@D]@cCharge@D:@B{:>7d}@w{} @cCharge@D:@B{:>7d}@w{} @cCharge@D:@B{:>7d}@w{} @cCharge@D:@B{:>7d}@w{}@D[@BU@D]@n\n",
                         *[x for _, _, k, _ in stats for x in (k, "%")])  # fmt: skip
    result5 = str_format("@D[@BP@D]@gSt@D:{}{:>12} @gSt@D:{}{:>12} @gSt@D:{}{:>12} @gSt@D:{}{:>12}@D[@BP@D]@n",
                         *[x for _, _, _, st in stats for x in (_PARTY_EXCOL[st], _PARTY_EXHAUST[st])])  # fmt: skip
    ch.temp_prompt = str_format("{}{}{}{}{}\n", heading, result2, result3, result4, result5)
    return ch.temp_prompt


def char_is_restricted_race(ch: char_data) -> bool:
    return char_is_majin(ch) or char_is_saiyan(ch) or char_is_bio(ch) or char_is_hoshijin(ch)


def char_is_cheap_race(ch: char_data) -> bool:
    return char_is_truffle(ch) or char_is_mutant(ch) or char_is_konatsu(ch) or char_is_demon(ch) or char_is_kanassan(ch)


def loseBasePLPercent(ch: char_data, amt: float, trans_mult: bool) -> int:
    return loseBasePL(ch, int(ch.basepl * amt), trans_mult)


def roll_stats(g: GameWorld, ch: char_data, type_: int, bonus: int) -> int:
    """Used to roll starting PL/KI/ST in character creation: type 0 is PL (by strength), 1 ki (by intelligence), 2
    stamina (by constitution); any other type rolls bonus to bonus."""
    base_num = max_num = bonus
    if type_ == 0:
        base_num, max_num = ch.real_abils.str * 3, ch.real_abils.str * 5
    elif type_ == 1:
        base_num, max_num = ch.real_abils.intel * 3, ch.real_abils.intel * 5
    elif type_ == 2:
        base_num, max_num = ch.real_abils.con * 3, ch.real_abils.con * 5
    return rand_number(g, base_num, max_num) + bonus


def _c_ratio(a: int, b: int) -> float:
    """a / b in doubles, as C divides them: by zero, infinity or NaN rather than an error."""
    if b == 0:
        return math.nan if a == 0 else math.copysign(math.inf, a)
    return a / b


def setCurHealthPercent(g: GameWorld, ch: char_data, amt: float) -> int:
    ch.health = clampHealth(amt)
    return getCurHealth(g, ch)


def getCurKIPercent(g: GameWorld, ch: char_data) -> float:
    return _c_ratio(getCurKI(g, ch), getMaxKI(g, ch))


def setCurKIPercent(g: GameWorld, ch: char_data, amt: float) -> int:
    ch.energy = clampHealth(amt)
    return getCurKI(g, ch)


def getCurSTPercent(g: GameWorld, ch: char_data) -> float:
    return _c_ratio(getCurST(g, ch), getMaxST(g, ch))


def setCurSTPercent(g: GameWorld, ch: char_data, amt: float) -> int:
    """the legacy move field this stored into no longer exists (quirk: it sets nothing)"""
    return max(0, int(getMaxST(g, ch) * abs(amt)))


def demon_refill_lf(g: GameWorld, ch: char_data, num: int) -> None:
    """Each demon in ch's room short of life force feeds ch some (quirk: ch is refilled, the demon told it drew)."""
    from dbat.net.messages import act, act_target

    for tch in room_people(g, char_get_in_room(ch)):
        if not char_is_demon(tch):
            continue
        if getCurLF(g, tch) >= getMaxLF(g, tch):
            continue
        incCurLF(g, ch, num, True)
        act(g, "@CYou feel the life energy from @c$N@C's cursed body flow out and you draw it into yourself!@n", True,
            tch, None, ch, act_target(act_to.actor))  # fmt: skip


def getPercentOfMaxHealth(g: GameWorld, ch: char_data, amt: float) -> int:
    return int64(int(getMaxPL(g, ch) * abs(amt)))


def isFullLF(ch: char_data) -> bool:
    return ch.life >= 1.0


def isFullVitals(ch: char_data) -> bool:
    return isFullHealth(ch) and isFullKI(ch) and isFullST(ch)
