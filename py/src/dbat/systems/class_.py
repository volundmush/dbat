"""Classes and senseis, as libs/dbat/src/systems/class.cpp ("class" is a keyword, hence the "_"): so far the ages
loading a player uses, and which objects a class can wear."""

from __future__ import annotations

from dbat.consts import (
    ADMLVL_IMMORT,
    BONUS_AGILE,
    BONUS_BMEMORY,
    BONUS_BRAWNY,
    BONUS_CLUMSY,
    BONUS_FRAIL,
    BONUS_GMEMORY,
    BONUS_QUICK,
    BONUS_SAGE,
    BONUS_SCHOLARLY,
    BONUS_SLOW,
    BONUS_STURDY,
    BONUS_WIMP,
    CLASS_ANDSIX,
    CLASS_BARDOCK,
    CLASS_DABURA,
    CLASS_FRIEZA,
    CLASS_GINYU,
    CLASS_JINTO,
    CLASS_KABITO,
    CLASS_KRANE,
    CLASS_KURZAK,
    CLASS_NAIL,
    CLASS_NPC_COMMONER,
    CLASS_PICCOLO,
    CLASS_ROSHI,
    CLASS_TAPION,
    CLASS_TSUNA,
    CLASS_UNDEFINED,
    DRUNK,
    HUNGER,
    LVL_EPICSTART,
    NUM_CLASSES,
    RACE_ANDROID,
    RACE_ARLIAN,
    RACE_BIO,
    RACE_DEMON,
    RACE_HALFBREED,
    RACE_HOSHIJIN,
    RACE_HUMAN,
    RACE_ICER,
    RACE_KAI,
    RACE_KANASSAN,
    RACE_MAJIN,
    RACE_MUTANT,
    RACE_SAIYAN,
    RACE_TRUFFLE,
    SKILL_ABSORB,
    SKILL_BLOCK,
    SKILL_BUILD,
    SKILL_CONCENTRATION,
    SKILL_FOCUS,
    SKILL_HEAL,
    SKILL_HIDE,
    SKILL_HONOO,
    SKILL_KICK,
    SKILL_LANG_COMMON,
    SKILL_MOVE_SILENTLY,
    SKILL_POTENTIAL,
    SKILL_PUNCH,
    SKILL_REGENERATE,
    SKILL_SEISHOU,
    SKILL_SENSE,
    SKILL_SLAM,
    SKILL_SPEAR,
    SKILL_SWORD,
    SKILL_TAILWHIP,
    SKILL_TELEPATHY,
    SKILL_THROW,
    THIRST,
    aff_flag,
    class_names,
    extra_flag,
    player_flag,
    pref_flag,
)
from dbat.entities.accessors import (
    char_get_ability_trains,
    char_get_admlevel,
    char_get_bonuses,
    char_get_boosts,
    char_get_class_level,
    char_get_feat_points,
    char_get_practice_points,
    char_get_race_level,
    char_get_skill_slots,
    char_set_ability_trains,
    char_set_absorbs,
    char_set_armor,
    char_set_baseki,
    char_set_basepl,
    char_set_basest,
    char_set_boosts,
    char_set_class_level,
    char_set_conditions,
    char_set_exp,
    char_set_feat_points,
    char_set_gold,
    char_set_ingestLearned,
    char_set_level_adj,
    char_set_lifeperc,
    char_set_limb_condition,
    char_set_practice_points,
    char_set_race_level,
    char_set_skill_slots,
    char_set_transclass,
    getBaseKI,
    getBasePL,
    getBaseST,
)
from dbat.entities.character_utils import (
    char_aff_set,
    char_get_class,
    char_get_class_ranks,
    char_get_level,
    char_get_name,
    char_get_racial_pref,
    char_get_skill,
    char_get_skills_base,
    char_get_user,
    char_has_genome,
    char_is_android,
    char_is_andsix,
    char_is_arlian,
    char_is_bardock,
    char_is_bio,
    char_is_blackguard,
    char_is_dabura,
    char_is_demon,
    char_is_dragon_disciple,
    char_is_duelist,
    char_is_dwarven_defender,
    char_is_eldritch_knight,
    char_is_ginyu,
    char_is_hierophant,
    char_is_horizon_walker,
    char_is_hoshijin,
    char_is_human,
    char_is_icer,
    char_is_jinto,
    char_is_kabito,
    char_is_kai,
    char_is_kanassan,
    char_is_konatsu,
    char_is_krane,
    char_is_kurzak,
    char_is_loremaster,
    char_is_majin,
    char_is_mutant,
    char_is_mystic_theurge,
    char_is_nail,
    char_is_namek,
    char_is_piccolo,
    char_is_roshi,
    char_is_shadowdancer,
    char_is_tapion,
    char_is_thaumaturgist,
    char_is_truffle,
    char_is_tsuna,
    char_plr_flagged,
    char_plr_set,
    char_prf_set,
    char_set_skills_base,
    char_set_speaking,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    restoreVitals,
    send_to_char,
    send_to_imm,
)
from dbat.structs import GameWorld, char_data, obj_data
from dbat.util.cint import cdiv, cmod, int8, int32, int64, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import dice, rand_number
from dbat.util.stringutils import add_commas, str_eq_nocase
from dbat.vnum import obj_vnum

__all__ = [
    "ability_mod_value",
    "advance_level",
    "birth_age",
    "class_desc_str",
    "dex_mod_capped",
    "do_start",
    "highest_skill_value",
    "invalid_class",
    "level_exp",
    "max_age",
    "sensei_exists",
    "sensei_find",
    "sensei_name",
]


def birth_age(g: GameWorld, ch: char_data) -> int:
    return rand_number(g, 16, 18)


def max_age(ch: char_data) -> int:
    return 120


def invalid_class(ch: char_data, obj: obj_data) -> bool:
    """Whether obj is barred to ch's class, by its anti- and only- flags."""
    if obj.extra_flags.test(extra_flag.anti_wizard) and char_is_roshi(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_cleric) and char_is_piccolo(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_fighter) and char_is_nail(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_rogue) and char_is_krane(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_monk) and char_is_bardock(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_monk) and not char_is_bardock(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_wizard) and not char_is_roshi(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_jinto) and not char_is_jinto(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_cleric) and not char_is_piccolo(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_rogue) and not char_is_krane(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_assassin) and not char_is_kurzak(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_fighter) and not char_is_nail(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_paladin) and not char_is_ginyu(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_wizard) and char_is_roshi(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_paladin) and char_is_ginyu(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_barbarian) and char_is_kabito(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_bard) and char_is_andsix(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_bard) and not char_is_andsix(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_ranger) and char_is_dabura(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_druid) and char_is_tapion(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_arcane_archer) and char_is_jinto(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_arcane_trickster) and char_is_tsuna(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_archmage) and char_is_kurzak(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_blackguard) and char_is_blackguard(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_dragon_disciple) and char_is_dragon_disciple(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_duelist) and char_is_duelist(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_dwarven_defender) and char_is_dwarven_defender(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_eldritch_knight) and char_is_eldritch_knight(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_hierophant) and char_is_hierophant(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_horizon_walker) and char_is_horizon_walker(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_loremaster) and char_is_loremaster(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_mystic_theurge) and char_is_mystic_theurge(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_shadowdancer) and char_is_shadowdancer(ch):
        return True
    return obj.extra_flags.test(extra_flag.anti_thaumaturgist) and char_is_thaumaturgist(ch)


def ability_mod_value(abil: int) -> int:
    return int8(cdiv(abil, 2) - 5)


def _choice_skills(g: GameWorld, ch: char_data) -> None:
    """do_start()'s skills from character creation's choices, the race and the sensei."""
    choice = ch.choice
    for which, skill, lo, hi in ((1, SKILL_BLOCK, 30, 40), (2, SKILL_PUNCH, 10, 20), (3, SKILL_KICK, 30, 40),
                                 (4, SKILL_SLAM, 20, 30), (5, SKILL_FOCUS, 20, 30)):  # fmt: skip
        if choice == which:
            char_set_skills_base(ch, skill, rand_number(g, lo, hi))
    if char_is_human(ch):
        char_set_skills_base(ch, SKILL_BUILD, rand_number(g, 5, 15))
    if char_is_truffle(ch):
        char_set_skills_base(ch, SKILL_BUILD, rand_number(g, 15, 25))
    if char_is_konatsu(ch):
        char_set_skills_base(ch, SKILL_SWORD, rand_number(g, 50, 60))
        char_set_skills_base(ch, SKILL_MOVE_SILENTLY, rand_number(g, 10, 30))
        char_set_skills_base(ch, SKILL_HIDE, rand_number(g, 10, 30))
    if char_is_tapion(ch) or char_is_ginyu(ch) or char_is_dabura(ch) or char_is_kurzak(ch):
        punch = rand_number(g, 30, 40)
        if char_is_kurzak(ch) or char_is_tapion(ch):
            punch += rand_number(g, 5, 10)
        char_set_skills_base(ch, SKILL_THROW, punch)
    if char_is_kai(ch) or char_is_kanassan(ch):
        char_set_skills_base(ch, SKILL_FOCUS, rand_number(g, 40, 60))
    if char_is_kanassan(ch):
        char_set_skills_base(ch, SKILL_CONCENTRATION, rand_number(g, 40, 60))
    if char_is_kai(ch):
        char_set_skills_base(ch, SKILL_HEAL, rand_number(g, 30, 50))
    if char_is_demon(ch):
        punch = rand_number(g, 50, 60)
        char_set_skills_base(ch, SKILL_SPEAR, punch)
        char_set_skills_base(ch, SKILL_HONOO, punch)
    punch = rand_number(g, 50, 70)
    char_set_skills_base(ch, SKILL_PUNCH, char_get_skills_base(ch, SKILL_PUNCH) + punch)


def do_start(g: GameWorld, ch: char_data) -> None:
    """A new player's first level: conditions, preferences, skills, starting gold and equipment, and the level."""
    from dbat.db.players.pfile import save_char
    from dbat.entities.objects import read_object
    from dbat.entities.relocate import obj_to_char
    from dbat.net.output import write_to_output
    from dbat.systems.local_limits import set_title

    char_set_class_level(ch, 1)
    char_set_race_level(ch, 0)
    char_set_level_adj(ch, 0)
    char_set_exp(ch, 1)

    if char_is_android(ch):
        for c, v in ((HUNGER, -1), (THIRST, -1), (DRUNK, -1)):
            char_set_conditions(g, ch, c, v)
    elif (char_is_bio(ch) and char_has_genome(ch, 3)) or char_is_namek(ch):
        for c, v in ((HUNGER, -1), (DRUNK, 0), (THIRST, 48)):
            char_set_conditions(g, ch, c, v)
    else:
        for c, v in ((THIRST, 48), (HUNGER, 48), (DRUNK, 0)):
            char_set_conditions(g, ch, c, v)

    for f in (pref_flag.autoexit, pref_flag.hints, pref_flag.nomusic, pref_flag.disphp):
        char_prf_set(g, ch, f, True)
    for limb in range(4):
        char_set_limb_condition(ch, limb, 100)
    char_plr_set(ch, player_flag.head, True)

    char_set_skill_slots(ch, 30)
    slots = {RACE_HUMAN: 1, RACE_SAIYAN: -1, RACE_TRUFFLE: 2, RACE_HALFBREED: 1, RACE_MAJIN: -1, RACE_KAI: 4}
    if ch.race in slots:
        char_set_skill_slots(ch, char_get_skill_slots(ch) + slots[ch.race])
    if char_is_tsuna(ch) or char_is_kabito(ch) or char_is_nail(ch):
        char_set_skill_slots(ch, char_get_skill_slots(ch) + 5)
    if char_get_bonuses(ch, BONUS_GMEMORY):
        char_set_skill_slots(ch, char_get_skill_slots(ch) + 2)
    if char_get_bonuses(ch, BONUS_BMEMORY):
        char_set_skill_slots(ch, char_get_skill_slots(ch) - 5)

    if ch.race == RACE_SAIYAN or (ch.race == RACE_HALFBREED and char_get_racial_pref(ch) != 1):
        char_plr_set(ch, player_flag.stail, True)
    if ch.race in (RACE_ICER, RACE_BIO):
        char_plr_set(ch, player_flag.tail, True)
    if ch.race == RACE_MAJIN:
        char_set_absorbs(ch, 0)
        char_set_ingestLearned(ch, 0)
    if ch.race == RACE_BIO:
        char_set_absorbs(ch, 3)
    for f in (pref_flag.vieworder, pref_flag.dispmove, pref_flag.dispki, pref_flag.dispexp, pref_flag.disptnl):
        char_prf_set(g, ch, f, True)

    if not char_plr_flagged(ch, player_flag.forget):
        _choice_skills(g, ch)  # End CC skills
    else:
        char_plr_set(ch, player_flag.forget, False)

    if char_is_kai(ch) or char_is_kanassan(ch):
        char_set_skills_base(ch, SKILL_TELEPATHY, rand_number(g, 15, 30))
    if char_is_majin(ch) or char_is_namek(ch) or char_is_bio(ch):
        char_set_skills_base(ch, SKILL_REGENERATE, rand_number(g, 10, 16))
    if char_is_android(ch) and char_plr_flagged(ch, player_flag.absorb):
        char_set_skills_base(ch, SKILL_ABSORB, rand_number(g, 25, 35))
    if char_is_bio(ch):
        char_set_skills_base(ch, SKILL_ABSORB, rand_number(g, 15, 25))
        if char_has_genome(ch, 7):  # Kai Genome bioandroids.
            char_set_skills_base(ch, SKILL_TELEPATHY, 30)
            char_set_skills_base(ch, SKILL_FOCUS, 30)
    if char_is_arlian(ch):
        char_set_skills_base(ch, SKILL_SEISHOU, rand_number(g, 30, 50))
    if char_is_icer(ch):
        char_set_skills_base(ch, SKILL_TAILWHIP, rand_number(g, 20, 30))

    if char_get_class(ch) < 0 or char_get_class(ch) > NUM_CLASSES:
        mud_log("Unknown character class {:d} in do_start, resetting.", char_get_class(ch))
    if -51 < ch.alignment < 51:
        set_title(g, ch, "the Warrior")
    if ch.alignment >= 51:
        set_title(g, ch, "the Hero")
    if ch.alignment <= -51:
        set_title(g, ch, "The Villain")
    if ch.gold <= 0:
        char_set_gold(ch, dice(g, 3, 6) * 10)

    if ch.race == RACE_ANDROID:  # (every race speaks the common tongue)
        char_aff_set(ch, aff_flag.infravision, True)
    char_set_skills_base(ch, SKILL_LANG_COMMON, 1)
    char_set_speaking(ch, SKILL_LANG_COMMON)
    char_set_lifeperc(ch, 75)

    # assign starting items etc...
    obj_to_char(g, read_object(g, obj_vnum(17)), ch)
    if char_is_hoshijin(ch):
        obj_to_char(g, read_object(g, obj_vnum(3428)), ch)
    obj_to_char(g, read_object(g, obj_vnum(17998)), ch)

    if char_is_tapion(ch) or char_is_ginyu(ch):
        obj_to_char(g, read_object(g, obj_vnum(19050)), ch)
        if rand_number(g, 1, 2) == 2:
            obj_to_char(g, read_object(g, obj_vnum(19050)), ch)
        if rand_number(g, 1, 2) == 2:
            obj_to_char(g, read_object(g, obj_vnum(19050)), ch)
    elif char_is_dabura(ch):
        obj_to_char(g, read_object(g, obj_vnum(19055)), ch)
        obj_to_char(g, read_object(g, obj_vnum(19055)), ch)

    send_to_imm(g, str_format("New character created, {}, by user, {}.", char_get_name(ch), char_get_user(ch)))
    advance_level(g, ch, char_get_class(ch))

    char_set_basepl(ch, max(getBasePL(ch), 100))
    char_set_baseki(ch, max(getBaseKI(ch), 100))
    char_set_basest(ch, max(getBaseST(ch), 100))

    if char_is_android(ch) and char_plr_flagged(ch, player_flag.sensem):
        char_set_skills_base(ch, SKILL_SENSE, 100)
        gainBasePL(ch, rand_number(g, 400, 500), False)
        gainBaseST(ch, rand_number(g, 400, 500), False)
        gainBaseKI(ch, rand_number(g, 400, 500), False)

    r = ch.real_abils
    for name in ("str", "con", "intel", "cha", "dex", "wis"):
        setattr(r, name, max(8, min(getattr(r, name), 20)))

    char_set_transclass(ch, rand_number(g, 1, 3))

    if g.config_info.operation.siteok_everyone:
        char_plr_set(ch, player_flag.siteok, True)

    if ch.race == RACE_SAIYAN and rand_number(g, 1, 100) >= 95:
        char_plr_set(ch, player_flag.lssj, True)
        assert ch.desc is not None
        write_to_output(g, ch.desc, "@GYou were one of the few born a Legendary Super Saiyan!@n\r\n")
    restoreVitals(ch, True)

    assert ch.player_specials is not None
    ch.player_specials.olc_zone = None
    save_char(g, ch)


# advance_level()'s bands of a gain: (from, below, the share kept, the floor's roll)
_SOFTEN = (
    (300000, 600000, 0.75, (300000, 330000)),
    (600000, 1000000, 0.70, (600000, 650000)),
    (1000000, 2000000, 0.65, (1000000, 1250000)),
    (2000000, None, 0.45, (2000000, 2250000)),
)


def _soften(g: GameWorld, n: int) -> int:
    """advance_level()'s brake on a big gain: a share of it, but no less than its band's floor."""
    for lo, hi, share, floor in _SOFTEN:
        if n >= lo and (hi is None or n < hi):
            n = int64(int(n * share))
            if n < lo:
                n = rand_number(g, *floor)
            break
    return min(n, 15000000) if n >= 15000000 else n


# advance_level()'s bonus at these levels: each of PL, KI and ST gains a roll in this range
_LEVEL_BONUS = {5: (600, 1000), 10: (5000, 8000), 20: (15000, 18000), 30: (20000, 30000), 40: (50000, 60000),
                50: (60000, 70000), 60: (80000, 100000), 70: (100000, 150000), 80: (150000, 200000),
                90: (150000, 200000), 99: (1500000, 2000000), 100: (5000000, 6000000)}  # fmt: skip

# advance_level()'s reductions to the percentages by level: (from level, by)
_LEVEL_PERCENT = ((91, 7.2), (81, 5.8), (71, 5.0), (61, 4.0), (51, 3.0), (41, 1.7), (31, 0.8), (21, 0.35), (11, 0.15))

_DECADES = (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)


def _gain_stat(g: GameWorld, ch: char_data, first: str, first_bonus: int, first_msg: str, second: str,
               second_msg: str, both_msg: str) -> None:  # fmt: skip
    """advance_level()'s stat raise every tenth level for Konatsu, Mutants and Hoshijin: the first stat on a coin
    flip, else the second, as long as they aren't capped."""
    r = ch.real_abils
    stat_fail = 0
    raised = False
    while not raised:
        if getattr(r, first) < 100 and rand_number(g, 1, 2) == 2 and stat_fail != 1:
            if getattr(r, first) < 45 or char_get_bonuses(ch, first_bonus) <= 0:
                setattr(r, first, getattr(r, first) + 1)
                send_to_char(g, ch, first_msg)
                raised = True
            else:
                stat_fail += 1
        elif getattr(r, second) < 100 and not raised and stat_fail < 2:
            if getattr(r, second) < 45 or char_get_bonuses(ch, BONUS_SLOW) > 0:
                setattr(r, second, getattr(r, second) + 1)
                send_to_char(g, ch, second_msg)
                raised = True
            else:
                stat_fail += 2
        elif stat_fail == 3:
            send_to_char(g, ch, both_msg)
            raised = True


def advance_level(g: GameWorld, ch: char_data, whichclass: int) -> None:
    """ch's gains for reaching their level: PL, KI, ST, practice sessions, trains, feat points and the rest."""
    from dbat.db.players.pfile import save_char

    add_hp = add_move = add_mana = 0
    add_prac = 1
    add_gen_feats = 0

    if whichclass < 0 or whichclass >= NUM_CLASSES:
        mud_log("Invalid class {:d} passed to advance_level, resetting.", whichclass)
        whichclass = 0
    if not g.config_info.advance.allow_multiclass and whichclass != char_get_class(ch):
        mud_log("Attempt to gain a second class without multiclass enabled for {}", char_get_name(ch))
        whichclass = char_get_class(ch)
    char_get_class_ranks(ch, whichclass)  # (its switch does nothing)

    if char_get_class_level(ch) == 1 and char_get_race_level(ch) < 2:  # Filled in below
        char_set_race_level(ch, 0)

    level = char_get_level(ch)
    if level >= 1:
        pl_percent = ki_percent = st_percent = 10.0
        prac_reward = float(ch.aff_abils.wis)
        if prac_reward < 10:
            prac_reward = 10.0
        for from_level, by in _LEVEL_PERCENT:
            if level >= from_level:
                pl_percent -= by
                ki_percent -= by
                st_percent -= by
                break
        if ch.race == RACE_HUMAN:
            ki_percent += 3
        elif ch.race in (RACE_SAIYAN, RACE_MAJIN):
            pl_percent += 3
        elif ch.race == RACE_MUTANT:
            st_percent += 3
        elif ch.race == RACE_HALFBREED:
            pl_percent += 1.5
            ki_percent += 1.5
            prac_reward -= prac_reward * 0.4
        elif ch.race == RACE_TRUFFLE:
            prac_reward += prac_reward * 0.5

        if not char_is_human(ch):
            add_hp = int64(int((getBasePL(ch) * 0.01) * pl_percent))
        else:
            add_hp = int64(int(((getBasePL(ch) * 0.01) * pl_percent) * 0.8))
        add_mana = int64(int((getBaseKI(ch) * 0.01) * ki_percent))
        add_move = int64(int((getBaseST(ch) * 0.01) * st_percent))
        add_prac = int32(int(prac_reward + ch.aff_abils.intel))
    add_hp = _soften(g, add_hp)
    add_move = _soften(g, add_move)
    add_mana = _soften(g, add_mana)
    if level in _LEVEL_BONUS:
        lo, hi = _LEVEL_BONUS[level]
        add_hp += rand_number(g, lo, hi)
        add_move += rand_number(g, lo, hi)
        add_mana += rand_number(g, lo, hi)
    if level == 1 or not cmod(level, 3):
        add_gen_feats += 1

    if ch.race == RACE_HUMAN:  # Humans get 4 extra at level 1 and 1 extra per level for adaptability
        add_prac += 2

    ability_mod_value(ch.aff_abils.con)  # (worked out, and not used)
    if level <= 1:
        gainBasePL(ch, rand_number(g, 1, 20), False)
        char_set_basepl(ch, max(getBasePL(ch), 250))
        char_set_baseki(ch, max(getBaseKI(ch), 250))
        char_set_basest(ch, max(getBaseST(ch), 250))
        add_prac = 5
        if char_plr_flagged(ch, player_flag.skillp):
            char_plr_set(ch, player_flag.skillp, False)
            add_prac *= 5
        else:
            add_prac *= 2

    if rand_number(g, 1, 8) == 2:
        char_set_ability_trains(g, ch, char_get_ability_trains(g, ch) + 1)
    if rand_number(g, 1, 4) == 4:
        send_to_char(g, ch, "@D[@mPractice Session Bonus!@D]@n\r\n")
        add_prac += rand_number(g, 4, 12)

    if char_is_demon(ch) or char_is_kanassan(ch):
        for above, times in ((80, 2.0), (60, 1.75), (50, 1.5), (40, 1.25)):
            if level > above:
                add_hp = int64(int(add_hp * times))
                add_mana = int64(int(add_mana * times))
                add_move = int64(int(add_move * times))
                break
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) + add_prac)
    gainBasePL(ch, add_hp, True)
    gainBaseKI(ch, add_mana, True)
    gainBaseST(ch, add_move, True)
    add_hp, add_mana, add_move = int32(add_hp), int32(add_mana), int32(add_move)  # (through an int)
    # epic and class feat points no longer exist; epic characters gained only those
    if char_get_class_level(ch) < LVL_EPICSTART:
        char_set_feat_points(g, ch, char_get_feat_points(g, ch) + add_gen_feats)

    if ch.admlevel >= ADMLVL_IMMORT:
        for i in range(3):
            char_set_conditions(g, ch, i, -1)
        char_prf_set(g, ch, pref_flag.holylight, True)

    buf = str_format(
        "@D[@YGain@D: @RPl@D(@G{}@D) @gSt@D(@G{}@D) @CKi@D(@G{}@D) @bPS@D(@G{}@D)]",
        add_commas(add_hp),
        add_commas(add_move),
        add_commas(add_mana),
        add_commas(add_prac),
    )
    if char_get_bonuses(ch, BONUS_GMEMORY) and level in (20, 40, 60, 80, 100):
        char_set_skill_slots(ch, char_get_skill_slots(ch) + 1)
        send_to_char(g, ch, "@CYou feel like you could remember a new skill!@n\r\n")
    if char_is_namek(ch) and rand_number(g, 1, 100) <= 5:
        char_set_skill_slots(ch, char_get_skill_slots(ch) + 1)
        send_to_char(g, ch, "@CYou feel as though you could learn another skill.@n\r\n")
    if char_is_icer(ch) and rand_number(g, 1, 100) <= 25:
        from dbat.systems.races import bring_to_cap

        bring_to_cap(ch)
        send_to_char(g, ch, "@GYou feel your body obtain its current optimal strength!@n\r\n")

    if level in _DECADES:
        if char_is_konatsu(ch):
            _gain_stat(
                g,
                ch,
                "dex",
                BONUS_CLUMSY,
                "@GYou feel your agility increase!@n\r\n",
                "cha",
                "@GYou feel your speed increase!@n\r\n",
                "@RBoth agility and speed are capped!@n",
            )
        elif char_is_mutant(ch):
            _gain_stat(
                g,
                ch,
                "con",
                BONUS_FRAIL,
                "@GYou feel your constitution increase!@n\r\n",
                "cha",
                "@GYou feel your speed increase!@n\r\n",
                "@RBoth constitution and speed are capped!@n",
            )
        elif char_is_hoshijin(ch):
            _gain_stat(
                g,
                ch,
                "str",
                BONUS_WIMP,
                "@GYou feel your strength increase!@n\r\n",
                "dex",
                "@GYou feel your agility increase!@n\r\n",
                "@RBoth strength and agility are capped!@n",
            )

    buf += ".\r\n"
    send_to_char(g, ch, buf)

    if char_get_skill(ch, SKILL_POTENTIAL) and rand_number(g, 1, 4) == 4:
        send_to_char(g, ch, "You can now perform another Potential Release.\r\n")
        char_set_boosts(ch, char_get_boosts(ch) + 1)
    if char_is_majin(ch) and level in (25, 50, 75, 100):
        send_to_char(g, ch, "You can now perform another Majinization.\r\n")
        char_set_boosts(ch, char_get_boosts(ch) + 1)

    if level in _DECADES:
        r = ch.real_abils
        for bonus, name, msg in ((BONUS_BRAWNY, "str", "@GYour muscles have grown stronger!@n\r\n"),
                                 (BONUS_SCHOLARLY, "intel", "@GYour mind has grown sharper!@n\r\n"),
                                 (BONUS_SAGE, "wis", "@GYour understanding about life has improved!@n\r\n"),
                                 (BONUS_AGILE, "dex", "@GYour body has grown more agile!@n\r\n"),
                                 (BONUS_QUICK, "cha", "@GYou feel like your speed has improved!@n\r\n"),
                                 (BONUS_STURDY, "con", "@GYour body feels tougher now!@n\r\n")):  # fmt: skip
            if char_get_bonuses(ch, bonus) > 0:
                setattr(r, name, getattr(r, name) + 2)
                send_to_char(g, ch, msg)

    if level == 1:
        char_set_armor(ch, 0)
    if level == 2:
        g.ERAPLAYERS += 1
    _snoop_check(ch)
    save_char(g, ch)


def _snoop_check(ch: char_data) -> None:
    """(wizard/world.cpp) A snooper no higher than whom they snoop stops."""
    d = ch.desc
    if d is None:
        return
    if d.snooping is not None and char_get_admlevel(nn(d.snooping.character)) >= char_get_admlevel(ch):
        d.snooping.snoop_by = None
        d.snooping = None
    if d.snoop_by is not None and char_get_admlevel(ch) >= char_get_admlevel(nn(d.snoop_by.character)):
        d.snoop_by.snooping = None
        d.snoop_by = None


# level_exp()'s table: the experience a level needs, from 0 to 100
_LEVEL_EXP = (
    0,
    1,
    999,
    2000,
    4500,
    6000,
    10000,
    15000,
    25000,
    35000,
    50000,
    75000,
    100000,
    125000,
    150000,
    175000,
    225000,
    300000,
    350000,
    400000,
    500000,
    650000,
    800000,
    1000000,
    1250000,
    1500000,
    1750000,
    2000000,
    2250000,
    2500000,
    2750000,
    3000000,
    3250000,
    3500000,
    3750000,
    4000000,
    4250000,
    4500000,
    4750000,
    5000000,
    5500000,
    6000000,
    6500000,
    7000000,
    7500000,
    8000000,
    8500000,
    9000000,
    9500000,
    10000000,
    10500000,
    11000000,
    11500000,
    12000000,
    12500000,
    13000000,
    13500000,
    14000000,
    14500000,
    15000000,
    18000000,
    25000000,
    28000000,
    31000000,
    34000000,
    37000000,
    40000000,
    43000000,
    46000000,
    49000000,
    52000000,
    55000000,
    58000000,
    61000000,
    64000000,
    67000000,
    70000000,
    73000000,
    76000000,
    79000000,
    82000000,
    88000000,
    94000000,
    100000000,
    106000000,
    112000000,
    118000000,
    124000000,
    130000000,
    136000000,
    142000000,
    150000000,
    175000000,
    200000000,
    225000000,
    250000000,
    300000000,
    400000000,
    500000000,
    600000000,
    800000000,
)


def level_exp(ch: char_data, level: int) -> int:
    """The experience ch needs to reach level (1 past the table's end, as the C++ starts its req at 1)."""
    req = _LEVEL_EXP[level] if 0 <= level <= 100 else 1
    if char_is_kai(ch):
        req = int64(int(req + req * 0.15))
    return req


def dex_mod_capped(ch: char_data) -> int:
    """ch's dexterity bonus, held to what their body armour allows."""
    from dbat.consts import ITEM_ARMOR, VAL_ARMOR_MAXDEXMOD, WEAR_BODY

    mod = ability_mod_value(ch.aff_abils.dex)
    armor = ch.equipment[WEAR_BODY]
    if armor is not None and armor.type_flag == ITEM_ARMOR:
        mod = min(mod, armor.value[VAL_ARMOR_MAXDEXMOD])
    return mod


def highest_skill_value(level: int, type_: int) -> int:
    """The most a skill can be practiced to at a level."""
    if level >= 60:
        return 100
    if level >= 20:
        return level + 40
    if level >= 10:
        return level + 30
    if level >= 1:
        return level + 25
    return 0


_SENSEI_NAMES = {CLASS_ROSHI: "Roshi", CLASS_PICCOLO: "Piccolo", CLASS_KRANE: "Krane", CLASS_NAIL: "Nail",
                 CLASS_BARDOCK: "Bardock", CLASS_GINYU: "Ginyu", CLASS_FRIEZA: "Frieza", CLASS_TAPION: "Tapion",
                 CLASS_ANDSIX: "Android 16", CLASS_DABURA: "Dabura", CLASS_KABITO: "Kibito", CLASS_JINTO: "Jinto",
                 CLASS_TSUNA: "Tsuna", CLASS_KURZAK: "Kurzak", CLASS_NPC_COMMONER: "Commoner"}  # fmt: skip


def sensei_exists(s: int) -> bool:
    return s in _SENSEI_NAMES


def sensei_name(s: int) -> str:
    return _SENSEI_NAMES.get(s, "Unknown")


def sensei_find(arg: str) -> int:
    """The class whose sensei is named arg, or CLASS_UNDEFINED."""
    return next(
        (s for s in range(NUM_CLASSES) if sensei_exists(s) and str_eq_nocase(arg, sensei_name(s))), CLASS_UNDEFINED
    )


_SENSEI_ABBRS = {CLASS_ROSHI: "Ro", CLASS_PICCOLO: "Pi", CLASS_KRANE: "Kr", CLASS_NAIL: "Na", CLASS_BARDOCK: "Ba",
                 CLASS_GINYU: "Gi", CLASS_FRIEZA: "Fr", CLASS_TAPION: "Ta", CLASS_ANDSIX: "16", CLASS_DABURA: "Da",
                 CLASS_KABITO: "Ki", CLASS_JINTO: "Ji", CLASS_TSUNA: "Ts", CLASS_KURZAK: "Kurzak",
                 CLASS_NPC_COMMONER: "--"}  # fmt: skip


def _sensei_abbr(s: int) -> str:
    return _SENSEI_ABBRS.get(s, "??")


def class_desc_str(ch: char_data, howlong: int, wantthe: bool) -> str:
    """ch's classes and ranks: howlong 0 just the main class, 1 abbreviated, 2 in full."""
    from dbat.entities.character_utils import char_class_abbr, char_get_class_ranks, char_get_level, char_is_npc

    if char_is_npc(ch):
        return str_format("{}{:d}", char_class_abbr(ch), char_get_level(ch))
    out = "the " if wantthe else ""
    if howlong:
        buf = buf2 = buf3 = ""
        if howlong == 2:
            buf3 = " "
            if ch.level >= LVL_EPICSTART:
                out += "Epic "
        # (the C++ sorts the classes by rank here too, and then doesn't use the order)
        for sen in range(NUM_CLASSES):
            if not sensei_exists(sen):
                continue
            out += str_format(
                "{}{}{}{}{}{:d}",
                buf,
                buf2,
                buf,
                sensei_name(sen) if howlong == 2 else _sensei_abbr(sen),
                buf3,
                char_get_class_ranks(ch, sen),
            )
            buf2 = "/"
            if howlong == 2:
                buf = " "
        return out
    rank = char_get_class_ranks(ch, ch.chclass)
    out += str_format("{}{:d}{}", class_names[ch.chclass], rank, "" if char_get_level(ch) == rank else "+")
    return out


def sensei_is_pc_ok(s: int) -> bool:
    return s != CLASS_NPC_COMMONER and sensei_exists(s)


# The senseis only one race may learn from; every other sensei teaches every race but androids.
_RACE_ONLY = {CLASS_ANDSIX: RACE_ANDROID, CLASS_DABURA: RACE_DEMON, CLASS_TSUNA: RACE_KANASSAN,
              CLASS_KURZAK: RACE_ARLIAN, CLASS_JINTO: RACE_HOSHIJIN}  # fmt: skip


def sensei_available_for_race(s: int, r: int) -> bool:
    only = _RACE_ONLY.get(s)
    return r == only if only is not None else r != RACE_ANDROID
