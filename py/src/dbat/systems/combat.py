"""The Real Dragonball Battle System's utilities, as libs/dbat/src/systems/combat.cpp: what attacks share (hitting,
defending, damage and its types, hurting and dying, cooldowns, combos), and the area attacks' upkeep (huge_update,
homing_update)."""

# ruff: noqa: E501, SIM102, SIM108 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    BONUS_ACCURATE,
    BONUS_BRAWLER,
    BONUS_EVASIVE,
    BONUS_FIREPROOF,
    BONUS_INTOLERANT,
    BONUS_LEECH,
    BONUS_POORDEPTH,
    BONUS_POWERHIT,
    BONUS_PUNCHINGBAG,
    BONUS_PUSHOVER,
    BONUS_SADISTIC,
    BONUS_SOFT,
    BONUS_THICKSKIN,
    BONUS_THINSKIN,
    BONUS_WALL,
    CLASS_NPC_COMMONER,
    DRUNK,
    DTYPE_HALF,
    DTYPE_HEAD,
    DTYPE_PULP,
    DTYPE_VAPOR,
    ITEM_DRINKCON,
    ITEM_FOUNTAIN,
    MATERIAL_BRASS,
    MATERIAL_BURLAP,
    MATERIAL_COPPER,
    MATERIAL_COTTON,
    MATERIAL_CRYSTAL,
    MATERIAL_DIAMOND,
    MATERIAL_HEMP,
    MATERIAL_IRON,
    MATERIAL_KACHIN,
    MATERIAL_LEATHER,
    MATERIAL_METAL,
    MATERIAL_MITHRIL,
    MATERIAL_PAPER,
    MATERIAL_SATIN,
    MATERIAL_SILK,
    MATERIAL_SILVER,
    MATERIAL_STEEL,
    MATERIAL_STONE,
    MATERIAL_VELVET,
    MATERIAL_WAX,
    NUM_WEARS,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    PREFERENCE_H2H,
    PREFERENCE_KI,
    PREFERENCE_THROWING,
    PREFERENCE_WEAPON,
    PULSE_3SEC,
    PULSE_CD1,
    PULSE_CD2,
    PULSE_CD3,
    PULSE_CD4,
    PULSE_CD5,
    PULSE_CD6,
    PULSE_CD7,
    PULSE_CD8,
    PULSE_CD9,
    PULSE_CD10,
    PULSE_CD11,
    PULSE_CD12,
    SECT_FLYING,
    SECT_INSIDE,
    SECT_UNDERWATER,
    SECT_WATER_NOSWIM,
    SECT_WATER_SWIM,
    SKILL_AQUA_BARRIER,
    SKILL_ARMOR,
    SKILL_BALANCE,
    SKILL_BASH,
    SKILL_BLOCK,
    SKILL_CLUB,
    SKILL_DAGGER,
    SKILL_DODGE,
    SKILL_ELBOW,
    SKILL_FIRESHIELD,
    SKILL_FOCUS,
    SKILL_GENKIDAMA,
    SKILL_GENOCIDE,
    SKILL_GUN,
    SKILL_HANDLING,
    SKILL_HASSHUKEN,
    SKILL_HEADBUTT,
    SKILL_HEELDROP,
    SKILL_INFUSE,
    SKILL_KICK,
    SKILL_KIENZAN,
    SKILL_KNEE,
    SKILL_LISTEN,
    SKILL_MOVE_SILENTLY,
    SKILL_PARRY,
    SKILL_PUNCH,
    SKILL_REGENERATE,
    SKILL_ROLL,
    SKILL_ROUNDHOUSE,
    SKILL_SLAM,
    SKILL_SPIRAL,
    SKILL_SPOT,
    SKILL_STYLE,
    SKILL_SURVIVAL,
    SKILL_SWORD,
    SKILL_TAILWHIP,
    SKILL_TWOHAND,
    SKILL_UPPERCUT,
    SPELL_SLEEP,
    VAL_ALL_HEALTH,
    VAL_ALL_MATERIAL,
    VAL_DRINKCON_HOWFULL,
    WEAR_ABOUT,
    WEAR_ARMS,
    WEAR_BACKPACK,
    WEAR_BODY,
    WEAR_EAR_L,
    WEAR_EAR_R,
    WEAR_EYE,
    WEAR_FEET,
    WEAR_FINGER_L,
    WEAR_FINGER_R,
    WEAR_HANDS,
    WEAR_HEAD,
    WEAR_LEGS,
    WEAR_NECK_1,
    WEAR_NECK_2,
    WEAR_SH,
    WEAR_WAIST,
    WEAR_WIELD1,
    WEAR_WIELD2,
    WEAR_WRIST_L,
    WEAR_WRIST_R,
    act_to,
    aff_flag,
    attack_names_comp,
    attack_skills,
    extra_flag,
    mob_flag,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.entities.accessors import (
    char_get_aff_abils_cha,
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_barrier,
    char_get_bonuses,
    char_get_charge,
    char_get_combhits,
    char_get_combine,
    char_get_combo,
    char_get_conditions,
    char_get_death_type,
    char_get_defender,
    char_get_equipment,
    char_get_exp,
    char_get_fighting,
    char_get_fury,
    char_get_genome,
    char_get_grap,
    char_get_grappled,
    char_get_grappling,
    char_get_idnum,
    char_get_in_room,
    char_get_kaioken,
    char_get_lastattack,
    char_get_lifeperc,
    char_get_limb_condition,
    char_get_master,
    char_get_position,
    char_get_practice_points,
    char_get_preference,
    char_get_suppression,
    char_set_barrier,
    char_set_charge,
    char_set_combhits,
    char_set_combo,
    char_set_death_type,
    char_set_exp,
    char_set_fury,
    char_set_lastattack,
    char_set_lasthit,
    char_set_limb_condition,
    char_set_position,
    char_set_practice_points,
    char_set_suppression,
    char_set_wait,
    obj_get_aucter,
    obj_get_aucTime,
    obj_get_distance,
    obj_get_fellow_wall,
    obj_get_in_room,
    obj_get_kicharge,
    obj_get_kitype,
    obj_get_short_description,
    obj_get_target,
    obj_get_type_flag,
    obj_get_user,
    obj_get_value,
    obj_get_weight,
    obj_set_distance,
    obj_set_kicharge,
    obj_set_target,
    obj_set_user,
    obj_set_value,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    assign_affect,
    can_kill,
    char_aff_flagged,
    char_aff_set,
    char_get_carrying,
    char_get_class,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_skills_base,
    char_get_speedi,
    char_get_suppressed,
    char_has_arms,
    char_in_arena,
    char_is_android,
    char_is_andsix,
    char_is_arlian,
    char_is_bio,
    char_is_dabura,
    char_is_demon,
    char_is_frieza,
    char_is_halfbreed,
    char_is_human,
    char_is_humanoid,
    char_is_icer,
    char_is_jinto,
    char_is_kai,
    char_is_konatsu,
    char_is_krane,
    char_is_majin,
    char_is_mutant,
    char_is_namek,
    char_is_npc,
    char_is_roshi,
    char_is_saiyan,
    char_mob_flagged,
    char_mob_set,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_set_suppressed,
    cureStatusKnockedOut,
    decCurHealth,
    decCurHealthPercent,
    decCurKI,
    decCurKIPercent,
    decCurLF,
    decCurLFPercent,
    decCurST,
    decCurSTPercent,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    gear_exp,
    getCurHealth,
    getCurKI,
    getCurLF,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxHealth,
    getMaxKI,
    getMaxLF,
    getMaxST,
    getPercentOfMaxKI,
    handle_evolution,
    handle_speed,
    improve_skill,
    incCurHealth,
    incCurKI,
    init_skill,
    is_affected,
    is_soft_cap,
    is_sparring,
    isFullHealth,
    pcost,
    reveal_hiding,
    send_to_char,
    send_to_imm,
    sensei_start_room,
    setCurHealth,
)
from dbat.entities.game_world import game_now
from dbat.entities.iterate import char_followers, char_inventory, each_obj, room_contents, room_people
from dbat.entities.object_utils import obj_extra_flagged, obj_extra_set
from dbat.entities.room_utils import (
    room_flagged,
    room_get_dmg,
    room_get_geffect,
    room_get_gravity,
    room_sect,
    room_set_dmg,
    room_set_flag,
    room_set_geffect,
    room_sunken,
)
from dbat.structs import GameWorld, char_data, obj_data, obj_vnum, room_vnum
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, int64, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import axion_dice, large_rand, rand_number
from dbat.util.stringutils import add_commas
lazy from dbat.commands.act_item import perform_remove
lazy from dbat.commands.act_movement import carry_drop
lazy from dbat.commands.command import acmd
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.db.players.pfile import save_char
lazy from dbat.dg.dg_comm import send_to_zone
lazy from dbat.dg.dg_triggers import hitprcnt_mtrigger
lazy from dbat.entities.affect import affect_from_char
lazy from dbat.entities.extract import extract_char, extract_obj
lazy from dbat.entities.objects import obj_get_vnum, read_object
lazy from dbat.entities.relocate import char_from_room, char_to_room, obj_from_char, obj_from_room, obj_to_room
lazy from dbat.net.messages import act, act_target, send_to_all, send_to_room
lazy from dbat.olc.genzon import find_zone_by_thing
lazy from dbat.systems.class_ import level_exp
lazy from dbat.systems.fight import (
    die,
    group_bonus,
    group_gain,
    impact_sound,
    remove_limb,
    set_fighting,
    solo_gain,
    stop_fighting,
)
lazy from dbat.systems.local_limits import gain_exp
lazy from dbat.systems.mobact import remember
lazy from dbat.systems.techniques import (
    tech_handle_burn,
    tech_handle_posmodifier,
    tech_handle_zanzoken,
    tech_impact_scenery,
)

__all__ = [
    "backstab",
    "boom_headshot",
    "calc_critical",
    "check_def",
    "check_ruby",
    "club_stamina",
    "combine_attacks",
    "cut_limb",
    "dam_eq_loc",
    "damage_weapon",
    "damtype",
    "dodge_ki",
    "gun_dam",
    "handle_cooldown",
    "handle_defender",
    "handle_defense",
    "handle_disarm",
    "handle_dodge",
    "handle_knockdown",
    "handle_multihit",
    "handle_parry",
    "handle_spiral",
    "homing_update",
    "huge_update",
    "hurt",
    "parry_ki",
    "roll_accuracy",
    "roll_balance",
    "roll_hitloc",
]


def _do(name: str, g: GameWorld, ch: char_data, argument: str) -> None:
    """A command, as the C++ calls one: do_x(g, ch, argument, 0, 0)."""
    acmd(name)(g, ch, argument, 0, 0)


# The PLs at which a victim's body ranks for breaking weapons, highest first
_PL_RANKS = (
    (2000000000 * 5, 10), (2000000000 * 4, 9), (2000000000 * 2, 8), (2000000000, 7), (500000000, 6), (250000000, 5),
    (100000000, 4), (50000000, 3), (25000000, 2), (1000000, 1),
)  # fmt: skip

# How hard each material is, for breaking weapons (1 for the rest)
_MATERIAL_HARDNESS = {
    MATERIAL_STEEL: 4, MATERIAL_IRON: 2, MATERIAL_COPPER: 2, MATERIAL_BRASS: 2, MATERIAL_METAL: 2, MATERIAL_SILVER: 5,
    MATERIAL_KACHIN: 9, MATERIAL_CRYSTAL: 7, MATERIAL_DIAMOND: 8, MATERIAL_PAPER: 0, MATERIAL_COTTON: 0,
    MATERIAL_SATIN: 0, MATERIAL_SILK: 0, MATERIAL_BURLAP: 0, MATERIAL_VELVET: 0, MATERIAL_HEMP: 0, MATERIAL_WAX: 0,
}  # fmt: skip


def damage_weapon(g: GameWorld, ch: char_data, obj: obj_data, vict: char_data) -> None:
    if obj_extra_flagged(obj, extra_flag.unbreakable):
        return

    pl = getCurPL(g, vict)
    ranking = next((rank for least, rank in _PL_RANKS if pl >= least), 0)
    material = _MATERIAL_HARDNESS.get(obj_get_value(obj, VAL_ALL_MATERIAL), 1)

    result = ranking - material

    if char_aff_flagged(ch, aff_flag.curse):
        result += 3
    elif char_aff_flagged(ch, aff_flag.bless) and rand_number(g, 1, 3) == 3:
        if result > 1:
            result = 1
    elif char_aff_flagged(ch, aff_flag.bless):
        result = 0

    if char_get_skill(ch, SKILL_HANDLING) >= axion_dice(g, 10):
        act(
            g,
            "@GYour superior handling prevents @C$p@G from being damaged.@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n's@G superior handling prevents @C$p@G from being damaged.@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        result = 0

    if result > 0:
        obj_set_value(obj, VAL_ALL_HEALTH, obj_get_value(obj, VAL_ALL_HEALTH) - result)
        if obj_get_value(obj, VAL_ALL_HEALTH) <= 0:
            act(g, "@RYour @C$p@R shatters on @r$N's@R body!@n", True, ch, obj, vict, act_target(act_to.actor))
            act(g, "@r$n's@R @C$p@R shatters on YOUR body!@n", True, ch, obj, vict, act_target(act_to.vict))
            act(g, "@r$n's@R @C$p@R shatters on @r$N's@R body!@n", True, ch, obj, vict, act_target(act_to.notvict))
            obj_extra_set(obj, extra_flag.broken, True)
            perform_remove(g, vict, 16)
            perform_remove(g, vict, 17)
        elif result >= 8:
            act(
                g,
                "@RYour @C$p@R cracks loudly from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n's@R @C$p@R cracks loudly from striking YOUR body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@r$n's@R @C$p@R cracks loudly from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
        elif result >= 6:
            act(g, "@RYour @C$p@R chips from striking @r$N's@R body!@n", True, ch, obj, vict, act_target(act_to.actor))
            act(g, "@r$n's@R @C$p@R cracks from striking YOUR body!@n", True, ch, obj, vict, act_target(act_to.vict))
            act(
                g,
                "@r$n's@R @C$p@R cracks from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
        elif result >= 3:
            act(
                g,
                "@RYour @C$p@R loses a piece from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n's@R @C$p@R loses a piece from striking YOUR body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@r$n's@R @C$p@R loses a piece from striking @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
        elif result >= 1:
            act(
                g,
                "@RYour @C$p@R has a nick in it from hitting @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n's@R @C$p@R has a nick in it from hitting YOUR body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@r$n's@R @C$p@R has a nick in it from hitting @r$N's@R body!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )


# The physical attacks a combo or the last attack repeats, by number: (command, whether it counts as a second throw in
# a combo)
_PHYSICAL_ATTACKS = {
    0: ("do_punch", False), 1: ("do_kick", False), 2: ("do_elbow", False), 3: ("do_knee", False),
    4: ("do_roundhouse", False), 5: ("do_uppercut", False), 6: ("do_slam", True), 8: ("do_heeldrop", True),
    51: ("do_bash", True), 52: ("do_head", False), 56: ("do_tailwhip", True),
}  # fmt: skip


def handle_multihit(g: GameWorld, ch: char_data, vict: char_data) -> None:
    perc = char_get_aff_abils_dex(ch)
    prob = char_get_aff_abils_dex(vict)

    # Let's give the victim a bit of automatic favor due to "luck"
    prob += rand_number(g, 1, 15)
    # Some otherwise inclined "luck" for the attacker
    perc += rand_number(g, -5, 5)

    if ch.throws >= 3:
        ch.throws = 0
        return
    if ch.throws == -1:
        ch.throws = 0

    # Racial bonuses
    if char_is_konatsu(ch):
        perc = int(perc * 1.5)
    if char_is_bio(ch) and (char_get_genome(ch, 0) == 8 or char_get_genome(ch, 1) == 8):
        perc = int(perc * 1.4)

    if char_is_npc(ch):
        perc = int(perc - perc * 0.3)

    # Weapons have less chance to multihit
    if ch.lastattack == -1:
        perc = int(perc * 0.75)

    amt = 70

    style = char_get_skill(ch, SKILL_STYLE)
    for least, cut in ((100, 0.1), (80, 0.08), (60, 0.06), (40, 0.04), (20, 0.02)):
        if style >= least:
            amt = int(amt - amt * cut)
            break

    # Critical Failure
    if axion_dice(g, 0) < amt:
        prob += 500

    # Success!
    if perc >= prob:
        act(
            g,
            "@Y...in a lightning flash of speed you attack @y$N@Y again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
        act(
            g,
            "@Y...in a lightning flash of speed @y$n@Y attacks YOU again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.vict),
        )
        act(
            g,
            "@Y...in a lightning flash of speed @y$n@Y attacks @y$N@Y again!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.notvict),
        )
        ch.throws += 1
        char_plr_set(ch, player_flag.multihit, True)
        buf = str_format("{}", char_get_name(vict))
        if ch.combo > -1:
            attack = _PHYSICAL_ATTACKS.get(ch.combo)
            if attack is not None:
                _do(attack[0], g, ch, buf)
                if attack[1]:
                    ch.throws += 1
        elif ch.lastattack == -1:
            _do("do_attack", g, ch, buf)
        else:
            # Repeat the last physical attack command that was issued instead of always falling back to punch/kick.
            # (unknown / weapon attack: fall back to punch)
            _do(_PHYSICAL_ATTACKS.get(ch.lastattack, ("do_punch", False))[0], g, ch, buf)


def combine_attacks(g: GameWorld, ch: char_data, vict: char_data) -> None:
    bonus = 0
    maxki = 0.0
    totalmem = 1
    attspd = 0
    blockable = True
    same = True
    attsk = 0
    attavg = char_get_skill(ch, attack_skills[char_get_combine(ch)])
    burn = False
    shocked = False
    _sw4 = char_get_combine(ch)
    if _sw4 == 0:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You cup your hands at your sides and a ball of @Benergy@W forms there. You chant @B'@CKaaaaameeeehaaaameeee@B'@W and then fire a @RKamehameha@W wave at @r$N@W while screaming @B'@CHAAAAAAAAAAAAAAAAAAAAA!@B'@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W cups $s hands be $s side and chants @B'@CKaaaameeeehaaaameee@B'@W. A ball of energy forms in $s hands and he quickly brings them forward and fires a @RKamehameha @Wat @rYOU@W while screaming @B'@CHAAAAAAAAAAAAAAAAAAAAA!@B'@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W cups $s hands be $s side and chants @B'@CKaaaameeeehaaaameee@B'@W. A ball of energy forms in $s hands and he quickly brings them forward and fires a @RKamehameha @Wat @r$N@W while screaming @B'@CHAAAAAAAAAAAAAAAAAAAAA!@B'@n@n"
        maxki = 0.15
        attspd += 2
        bonus = int(bonus + getMaxST(g, ch) * 0.02)
    elif _sw4 == 1:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You throw your hands forward and launch a purple beam of energy at @r$N@n while shouting @B'@mGalik Gun!@B'@W"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W throws $s arms forward and launches a purple beam at @rYOU@W while shouting @B'@mGalik Gun!@B'@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W throws $s arms forward and launches a purple beam at @r$N@W while shouting @B'@mGalik Gun!@B'@n"
        maxki = 0.15
        attspd += 1
        bonus = int(bonus + getMaxKI(g, ch) * 0.5)
    elif _sw4 == 2:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You raise your hands above your head with one resting atop the other and begin to pour your charged energy to that point. As soon as the energy is ready you shout @B'@RMasenko Ha!@B'@W and bringing your hands down you launch a bright reddish orange beam at @r$N@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W raises $s hands above $s head and energy quicly pools there. Suddenly $e brings $s hands down and shouts @B'@RMasenko Ha!@B'@W as a bright reddish orange beam launches toward @rYOU!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W raises $s hands above $s head and energy quicly pools there. Suddenly $e brings $s hands down and shouts @B'@RMasenko Ha!@B'@W as a bright reddish orange beam launches toward @r$N!@n"
        maxki = 0.15
        attspd += 1
        bonus = int(bonus + getMaxKI(g, ch) * 0.5)
    elif _sw4 == 3:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! With a quick motion you point at @r$N@W and launch a lightning fast @MDeathbeam@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! With a quick motion $e points $s finger at @rYOU@W and launches a lightning fast @MDeathbeam@W!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! With a quick motion $e points $s finger at @r$N@W and launches a lightning fast @MDeathbeam@W!@n"
        maxki = 0.1
        attspd += 4
    elif _sw4 == 4:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! With your energy ready you breath out toward @r$N@W jets of incredibly hot flames in the form of a deadly @rHonoo@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! Sudden jets of flame burst forth from $s mouth at @RYOU@W in the form of a deadly @rHonoo@W!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! Sudden jets of flame burst forth from $s mouth at @R$N@W in the form of a deadly @rHonoo@W!@n"
        maxki = 0.125
        attspd += 2
        burn = True
    elif _sw4 == 5:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! With your energy prepared you poor it into your blade and accelerate your body to incredible speeds toward @r$N! You leave two glowing green marks behind on $S body in a single instant as your @GTwin Slash@W hits!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! Raising $s sword @Y$n@W accelerates toward @rYOU@W with incredible speed! Two glowing green slashes are left on YOUR body from $s successful @GTwin Slash@W!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! Raising $s sword @Y$n@W accelerates toward @r$N@W with incredible speed! Two glowing green slashes are left on @R$N's@W body from the successful @GTwin Slash@W!@n"
        maxki = 0.125
        attspd += 2
        blockable = False
    elif _sw4 == 6:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You stick one of each of your hands in your armpits and detach them. With your hands detached your point the exposed arm cannons at @r$N@W and launch a massive @RHell Flash@W at $M!"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W sticks one of each of $s hands in $s armpits and detaches them there. With the hands detached $e aims $s exposed arm cannons at @RYOU@W and launches a massive @RHell Flash@W!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W sticks one of each of $s hands in $s armpits and detaches them there. With the hands detached $e aims $s exposed arm cannons at @R$N@W and launches a massive @RHell Flash@W!@n"
        maxki = 0.2
        attspd += 1
    elif _sw4 == 7:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! With your energy ready you look at @R$N@W as the blue light of your @CPsychic Blast@W launches from your head toward $S!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! A blue light, identifying a @CPsychic Blast@W, launches from @Y$n's@W toward @RYOUR HEAD@W!"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! A blue light, identifying a @CPsychic Blast@W, launches from @Y$n's@W toward @R$N's@W head!"
        maxki = 0.125
        attspd += 1
        shocked = True
    elif _sw4 == 8:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! Pooling your energy you form a large ball of red energy above an upraised palm. Slamming your other hand into it you launch it toward @r$N@W while shouting @B'@RCrusher Ball@B'@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W raises a palm above his head and red energy begins to pool there. As the energy completes the formation of a ball @Y$n@W slams $s other hand into it and launches it at @rYOU@W while shouting @B'@RCrusher Ball@B'@W!"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W raises a palm above his head and red energy begins to pool there. As the energy completes the formation of a ball @Y$n@W slams $s other hand into it and launches it at @r$N@W while shouting @B'@RCrusher Ball@B'@W!"
        maxki = 0.2
    elif _sw4 == 9:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! Using your energy to form a ball of water between your hands you then raise the ball above your head. Several spiked of ice form from the ball of water and you hurl them at @r$N@W!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! Forming a ball of water between $s palms with $s energy @Y$n@W then raises the ball of water above $s head. Suddenly several spikes of ice form from the water and $e launches them at @rYOU@W!"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! Forming a ball of water between $s palms with $s energy @Y$n@W then raises the ball of water above $s head. Suddenly several spikes of ice form from the water and $e launches them at @r$N@W!"
        maxki = 0.14
    elif _sw4 == 10:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You form a triangle with your hands and aim the center of the triangle at @r$N@W. With the sudden shout @B'@YTribeam@B'@W you release your prepared energy at $M in the form of a beam!"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W forms a triangle with $s hands and aims the center at @rYOU@W! With the sudden shout @B'@YTribeam@B'@W a large beam of energy flashes toward @rYOU!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W forms a triangle with $s hands and aims the center at @r$N@W! With the sudden shout @B'@YTribeam@B'@W a large beam of energy flashes toward @r$N!@n"
        maxki = 0.2
        attspd += 2
        bonus = int(bonus + getEffMaxPL(g, ch) * 0.5)
    elif _sw4 == 11:
        chbuf = "@WPositioning yourself in the center of your group, you call out to your allies to launch a group attack! You raise your right hand above your head as dark red energy begins to pool in your slightly cupped hand, while purple arcs of electricity flow up your left arm. Slamming both hands together, you shout @B'@YStarbreaker@B'@W and release your prepared energy at $M in the form of a ball!@n"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W raises $s right hand, pooling dark red energy in the palm. @Y$n@W slams both their hands together, shouting @B'@YStarbreaker@B'@W, a ball of energy flashes toward @rYOU!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W raises their right hand above their head, pooling dark red energy. @Y$n@W slams both their hands together, shouting @B'@YStarbreaker@B'@W, a ball of energy flashes toward @r$N!@n"
        maxki = 0.2
        bonus = int(bonus + getMaxKI(g, ch) * 0.6)
    elif _sw4 == 12:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You open your mouth and aim at @r$N@W. You grunt as you release your prepared energy at $M in the form of a beam!"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W opens $s mouth and aims at @rYOUW! With the sudden grunt, a large beam flashes towards @rYOU@n!"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W opens $s mouth and aims at @rYOUW! With the sudden grunt, a large beam flashes toward @r$N@n!"
        maxki = 0.125
        attspd += 35
    elif _sw4 == 13:
        chbuf = "@WPositioning yourself in the center of your group you call out to your allies to launch a group attack! You slam your hands together and aim at @r$n@W. With the sudden shout @B'@YRenzoku Energy Dan@B'@W you release your prepared energy in the form of hundreds of ki blasts!"
        victbuf = "@Y$n@W calls out to $s allies to launch a group attack against @rYOU@W! @Y$n@W slams both $s hands together and aims at @rYOUW! With the sudden shout @B'@YRenzoku Energy Dan@B'@W hundreds of ki blasts flash towards @rYOU!@n"
        rmbuf = "@Y$n@W calls out to $s allies to launch a group attack against @r$N@W! @Y$n@W slams $s hands together and aims at @r$N@W! With the sudden shout @B'@YRenzoku Energy Dan@B'@W hundreds of ki blasts flash towards @r$N!@n"
        maxki = 0.125
        attspd += 6
    else:
        send_to_imm(g, str_format("ERROR: Combine attacks failure for: {}", char_get_name(ch)))
        send_to_char(g, ch, "An error has been logged. Be patient while waiting for Iovan's response.\r\n")
        return
    totki = 0
    act(g, chbuf, True, ch, None, vict, act_target(act_to.actor))
    act(g, victbuf, True, ch, None, vict, act_target(act_to.vict))
    act(g, rmbuf, True, ch, None, vict, act_target(act_to.notvict))
    if char_get_charge(ch) >= getMaxKI(g, ch) * maxki:
        totki = int(totki + getMaxKI(g, ch) * maxki)
        char_set_charge(ch, int(char_get_charge(ch) - getMaxKI(g, ch) * maxki))
    else:
        totki += char_get_charge(ch)
        char_set_charge(ch, 0)
    for fol in char_followers(g, ch):
        if not char_aff_flagged(fol, aff_flag.group):
            continue
        if char_get_combine(fol) != char_get_combine(ch):
            same = False
        if char_get_charge(fol) >= getMaxKI(g, fol) * maxki:
            totki = int(totki + getMaxKI(g, fol) * maxki)
            char_set_charge(fol, int(char_get_charge(fol) - getMaxKI(g, fol) * maxki))
        else:
            totki += char_get_charge(fol)
            char_set_charge(fol, 0)
        totalmem += 1
        attavg += char_get_skill(fol, attack_skills[char_get_combine(fol)])
        folbuf = str_format(
            "@Y$n@W times and merges $s @B'@R{}@B'@W into the group attack!@n", attack_names_comp[char_get_combine(fol)]
        )
        folbuf2 = str_format(
            "@WYou time and merge your @B'@R{}@B'@W into the group attack!@n", attack_names_comp[char_get_combine(fol)]
        )
        act(g, folbuf, True, fol, None, None, act_target(act_to.room))
        act(g, folbuf2, True, fol, None, None, act_target(act_to.actor))
    totki += bonus
    if same:
        totki += bonus
    attsk = cdiv(attavg, totalmem)
    if char_get_combine(ch) != 5:
        if attspd + attsk < char_get_skill(vict, SKILL_DODGE) + cdiv(char_get_aff_abils_cha(ch), 10):
            act(
                g,
                "@GYou manage to dodge nimbly through the combined attack of your enemies!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n@G manages to dodge nimbly through the combined attack!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.room),
            )
            return
        if blockable and attspd + attsk < char_get_skill(vict, SKILL_BLOCK) + cdiv(char_get_aff_abils_str(ch), 10):
            act(
                g,
                "@GYou manage to effectivly block the combined attack of your enemies with the help of your great strength!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n@G manages to dodge nimbly through the combined attack!@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.room),
            )
            return
    if burn:
        tech_handle_burn(g, ch, vict, 3)
    if shocked:
        if (
            not char_aff_flagged(vict, aff_flag.shocked)
            and rand_number(g, 1, 4) == 4
            and not char_aff_flagged(vict, aff_flag.sanctuary)
        ):
            act(g, "@MYour mind has been shocked!@n", True, vict, None, None, act_target(act_to.actor))
            act(g, "@M$n@m's mind has been shocked!@n", True, vict, None, None, act_target(act_to.room))
            char_aff_set(vict, aff_flag.shocked, True)
    hurt(g, 0, 0, ch, vict, None, totki, 1)
    if same:
        for foll in char_followers(g, ch):
            send_to_char(g, foll, "@YS@yy@Yn@ye@Yr@yg@Yi@ys@Yt@yi@Yc @yB@Yo@yn@Yu@ys@Y!@n\r\n")
        send_to_char(g, ch, "@YS@yy@Yn@ye@Yr@yg@Yi@ys@Yt@yi@Yc @yB@Yo@yn@Yu@ys@Y!@n\r\n")


def check_ruby(g: GameWorld, ch: char_data) -> bool:
    ruby = None
    for obj in char_inventory(g, ch):
        if ruby is None and obj_get_vnum(g, obj) == obj_vnum(6600) and obj_extra_flagged(obj, extra_flag.hot):
            ruby = obj

    if ruby is not None:
        act(
            g,
            "@RYour $p@R flares up and disappears. Your fire attack has been aided!@n",
            True,
            ch,
            ruby,
            None,
            act_target(act_to.actor),
        )
        act(g, "@R$n's@R $p@R flares up and disappears!@n", True, ch, ruby, None, act_target(act_to.room))
        extract_obj(g, ruby)
        return True
    return False


def _combo_damage(ch: char_data, damage: int, type_: int) -> int:
    bonus = 0

    if type_ == 0:  # Not a finish
        hits = ch.combhits

        if hits >= 30:
            bonus = int(bonus + damage * (hits * 0.15))
            bonus += damage * 12
        elif hits >= 20:
            bonus = int(damage * (hits * 0.1))
            bonus += damage * 10
        elif hits >= 10:
            bonus = int(damage * (hits * 0.1))
            bonus += damage * 5
        elif hits >= 6:
            bonus = int(damage * (hits * 0.1))
            bonus = int(bonus + damage * 1.5)
        elif hits >= 2:
            bonus = int(damage * (hits * 0.05))
            bonus = int(bonus + damage * 0.2)
    elif type_ == 1:
        bonus = damage * 15

    return int64(bonus)


def roll_balance(g: GameWorld, ch: char_data) -> int:
    """For getting into a better combat position"""
    chance = 0

    if char_is_npc(ch):
        level = char_get_level(ch)
        for least, lo, hi in ((100, 80, 100), (80, 75, 90), (70, 70, 80), (60, 65, 75), (50, 50, 60)):
            if level >= least:
                chance = rand_number(g, lo, hi)
                break
    elif char_get_skill(ch, SKILL_BALANCE) > 50:
        chance = char_get_skill(ch, SKILL_BALANCE)

    return chance


def handle_knockdown(g: GameWorld, ch: char_data) -> None:
    chance = 0

    if char_is_npc(ch):
        level = char_get_level(ch)
        for least, lo, hi in ((100, 35, 45), (90, 25, 35), (70, 15, 25), (50, 10, 15), (30, 5, 10)):
            if level >= least:
                chance = rand_number(g, lo, hi)
                break
    else:
        chance = int(char_get_skill(ch, SKILL_BALANCE) * 0.5)

    if chance > axion_dice(g, 0):
        act(
            g,
            "@mYou are @GALMOST@m knocked off your feet, but your great balance helps you keep your footing!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@W$n@m is @GALMOST@m knocked off $s feet, but $s great balance helps $m keep $s footing!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        act(g, "@mYou are knocked off your feet!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@W$n@m is knocked off $s feet!@n", True, ch, None, None, act_target(act_to.room))
        ch.position = POS_SITTING


def boom_headshot(g: GameWorld, ch: char_data) -> bool:
    skill = char_get_skills_base(ch, SKILL_TWOHAND)

    if skill >= 100 and rand_number(g, 1, 5) >= 3:
        return True
    if 75 <= skill < 100 and rand_number(g, 1, 5) == 5:
        return True
    return 50 <= skill < 75 and rand_number(g, 1, 6) == 6


def gun_dam(g: GameWorld, ch: char_data, wlvl: int) -> int:
    dmg = {1: 50, 2: 200, 3: 750, 4: 2000, 5: 7500}.get(wlvl, 100)

    if char_get_skill(ch, SKILL_GUN) >= 100:
        dmg *= 2
    elif char_get_skill(ch, SKILL_GUN) >= 50:
        dmg = int(dmg + dmg * 0.5)

    dmg_prior = int64(dmg * char_get_aff_abils_dex(ch) * (cdiv(char_get_level(ch), 5) + 1))

    if dmg_prior <= getEffMaxPL(g, ch) * 0.4:
        dmg = dmg_prior
    else:
        dmg = int(getEffMaxPL(g, ch) * 0.4)

    return dmg


def club_stamina(g: GameWorld, ch: char_data, vict: char_data, wlvl: int, dmg: int) -> None:
    drain = {1: 0.05, 2: 0.1, 3: 0.15, 4: 0.2, 5: 0.25}.get(wlvl, 0.0)

    if char_get_skill(ch, SKILL_CLUB) >= 100:
        drain += 0.1
    elif char_get_skill(ch, SKILL_CLUB) >= 50:
        drain += 0.05

    drained = int(dmg * drain)
    decCurST(g, vict, drained, 0)

    send_to_char(g, ch, "@D[@YVictim's @GStamina @cLoss@W: @g{}@D]@n\r\n", add_commas(drained))
    send_to_char(g, vict, "@D[@rYour @GStamina @cLoss@W: @g{}@D]@n\r\n", add_commas(drained))


def backstab(g: GameWorld, ch: char_data, vict: char_data, wlvl: int, dmg: int) -> bool:
    roll_to_beat = rand_number(g, 1, 100)

    if ch.backstabcool > 0:
        return False

    chance, bonus = {1: (10, 0.5), 2: (15, 2.0), 3: (20, 3.0), 4: (25, 4.0), 5: (30, 4.0)}.get(wlvl, (0, 0.0))

    if char_get_bonuses(ch, BONUS_POWERHIT):
        bonus += 2

    if char_get_skill(ch, SKILL_DAGGER) >= 100:
        chance += 20
    elif char_get_skill(ch, SKILL_DAGGER) >= 50:
        chance += 10

    ch.backstabcool = 10

    if chance >= roll_to_beat:
        attacker_roll = (
            char_get_skill(ch, SKILL_MOVE_SILENTLY)
            + char_get_skill(ch, SKILL_SPOT)
            + char_get_aff_abils_dex(ch)
            + rand_number(g, -5, 5)
        )
        defender_roll = (
            char_get_skill(vict, SKILL_SPOT)
            + char_get_skill(vict, SKILL_LISTEN)
            + char_get_aff_abils_dex(ch)
            + rand_number(g, -5, 5)
        )

        if attacker_roll > defender_roll:
            act(
                g,
                "@RYou manage to sneak behind @r$N@R and stab $M in the back!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@RYou feel @r$n's@R dagger thrust into your back unexpectantly!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@r$n@R sneaks up behind @r$N@R and stabs $M in the back!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            dmg = int(dmg + dmg * bonus)
            hurt(g, 0, 0, ch, vict, None, dmg, 0)
            return True
        return False
    return False


def _loses(g: GameWorld, ch: char_data, vict: char_data, limb: str) -> None:
    act(g, str_format("@R$N@r loses $s {}!@n", limb), True, ch, None, vict, act_target(act_to.actor))
    act(g, str_format("@RYOU lose your {}!@n", limb), True, ch, None, vict, act_target(act_to.vict))
    act(g, str_format("@R$N@r loses $s {}!@n", limb), True, ch, None, vict, act_target(act_to.notvict))


def _auto_loot(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """A player's autogold and autoloot, after a kill."""
    if not char_is_npc(ch) and ch is not vict and char_prf_flagged(g, ch, pref_flag.autogold):
        _do("do_get", g, ch, "all.zenni corpse")
    if not char_is_npc(ch) and ch is not vict and char_prf_flagged(g, ch, pref_flag.autoloot):
        _do("do_get", g, ch, "all corpse")


def cut_limb(g: GameWorld, ch: char_data, vict: char_data, wlvl: int, hitspot: int) -> None:
    decapitate = False
    roll_to_beat = rand_number(g, 1, 10000)

    chance, decap = {1: (25, 0), 2: (50, 0), 3: (100, 5), 4: (200, 10), 5: (200, 50)}.get(wlvl, (0, 0))

    if char_get_skill(ch, SKILL_SWORD) >= 100:
        chance += 100
    elif char_get_skill(ch, SKILL_SWORD) >= 50:
        chance += 50

    if decap >= roll_to_beat and hitspot == 4:
        decapitate = True
    elif chance < roll_to_beat:
        return

    if getCurPL(g, vict) <= 1:
        return

    if decapitate:
        act(g, "@R$N's@r head is cut off in the attack!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@RYOUR head is cut off in the attack!@n", True, ch, None, vict, act_target(act_to.vict))
        act(g, "@R$N's@rhead is cut off in the attack!@n", True, ch, None, vict, act_target(act_to.notvict))

        remove_limb(g, vict, 0)
        die(g, vict, ch)
        if char_aff_flagged(ch, aff_flag.group):
            group_gain(g, ch, vict)
        else:
            solo_gain(g, ch, vict)
        _auto_loot(g, ch, vict)
        return
    # We've only succeeded in removing a limb.
    if not char_is_npc(vict):
        # (losing a right arm or a leg sets its condition to 100, quirk: only the left arm's goes to 0)
        if char_has_arms(g, vict) and rand_number(g, 1, 2) == 2:
            if char_get_limb_condition(vict, 1) > 0:
                char_set_limb_condition(vict, 1, 0)
                if char_plr_flagged(vict, player_flag.clarm):
                    char_plr_set(vict, player_flag.clarm, False)
                _loses(g, ch, vict, "left arm")
                remove_limb(g, vict, 2)
            elif char_get_limb_condition(vict, 0) > 0:
                char_set_limb_condition(vict, 0, 100)
                if char_plr_flagged(vict, player_flag.crarm):
                    char_plr_set(vict, player_flag.crarm, False)
                _loses(g, ch, vict, "right arm")
                remove_limb(g, vict, 1)
        else:  # It's a leg
            if char_get_limb_condition(vict, 3) > 0:
                char_set_limb_condition(vict, 3, 100)
                if char_plr_flagged(vict, player_flag.clleg):
                    char_plr_set(vict, player_flag.clleg, False)
                _loses(g, ch, vict, "left leg")
                remove_limb(g, vict, 4)
            elif char_get_limb_condition(vict, 2) > 0:
                char_set_limb_condition(vict, 2, 100)
                if char_plr_flagged(vict, player_flag.crleg):
                    char_plr_set(vict, player_flag.crleg, False)
                _loses(g, ch, vict, "right leg")
                remove_limb(g, vict, 3)
    else:  # It's a npc
        if char_has_arms(g, vict) and rand_number(g, 1, 2) == 2:
            if char_mob_flagged(vict, mob_flag.larm):
                char_mob_set(vict, mob_flag.larm, False)
                remove_limb(g, vict, 2)
                _loses(g, ch, vict, "left arm")
            elif char_mob_flagged(vict, mob_flag.rarm):
                char_mob_set(vict, mob_flag.rarm, False)
                remove_limb(g, vict, 1)
                _loses(g, ch, vict, "right arm")
        else:
            if char_mob_flagged(vict, mob_flag.lleg):
                char_mob_set(vict, mob_flag.lleg, False)
                remove_limb(g, vict, 4)
                _loses(g, ch, vict, "left leg")
            elif char_mob_flagged(vict, mob_flag.rleg):
                char_mob_set(vict, mob_flag.rleg, False)
                remove_limb(g, vict, 3)
                _loses(g, ch, vict, "right leg")


_PHYSICAL_SKILLS = (
    SKILL_PUNCH, SKILL_KICK, SKILL_KNEE, SKILL_ELBOW, SKILL_ROUNDHOUSE, SKILL_SLAM, SKILL_UPPERCUT, SKILL_TAILWHIP,
    SKILL_BASH, SKILL_HEADBUTT, SKILL_HEELDROP,
)  # fmt: skip


def _count_physical(ch: char_data) -> int:
    return sum(1 for skill in _PHYSICAL_SKILLS if char_get_skill(ch, skill) >= 1)


def _physical_mastery(ch: char_data) -> int:
    count = 22 + sum(1 for skill in _PHYSICAL_SKILLS if char_get_skill(ch, skill) >= 100)

    if count == 26:
        count += 1
    elif count >= 27:
        count += 2

    return count


def _advanced_energy(g: GameWorld, ch: char_data | None, dmg: int) -> int:
    if ch is None:
        return 0

    rate = 0.0
    count = char_get_level(ch)
    add = 0

    if char_get_bonuses(ch, BONUS_LEECH):
        rate = float(count) * 0.2

        if rate > 0.0:
            add = int(dmg * rate)
            if ch.charge + add > getMaxKI(g, ch):
                if ch.charge < getMaxKI(g, ch):
                    ch.charge = getMaxKI(g, ch)
                    act(g, "@MYou leech some of the energy away!@n", True, ch, None, None, act_target(act_to.actor))
                    act(g, "@m$n@M leeches some of the energy away!@n", True, ch, None, None, act_target(act_to.room))
                else:
                    send_to_char(
                        g, ch, "@MYou can't leech because there is too much charged energy for you to handle!@n\r\n"
                    )
            else:
                ch.charge += add
                act(g, "@MYou leech some of the energy away!@n", True, ch, None, None, act_target(act_to.actor))
                act(g, "@m$n@M leeches some of the energy away!@n", True, ch, None, None, act_target(act_to.room))

    if char_get_bonuses(ch, BONUS_INTOLERANT):
        rate = float(count) * 0.2

        if rate > 0.0:
            if ch.charge > 0 and rand_number(g, 1, 100) <= 10:
                act(
                    g,
                    "@MThe attack causes your weak control to slip and you are shocked by your own charged energy!@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@m$n@M suffers shock from their own charged energy!@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
                decCurHealth(g, ch, cdiv(ch.charge, 4), 1)
            add = int(dmg * rate)

    return add


def roll_accuracy(g: GameWorld, ch: char_data, skill: int, kiatt: bool) -> int:
    if not char_is_npc(ch):
        if char_get_bonuses(ch, BONUS_ACCURATE):
            skill = int(skill + skill * (0.10 if kiatt else 0.20))
        elif char_get_bonuses(ch, BONUS_POORDEPTH):
            skill = int(skill - skill * (0.10 if kiatt else 0.20))

    if skill < 40:
        skill += rand_number(g, 3, 10)

    return skill


def calc_critical(g: GameWorld, ch: char_data, loc: int) -> float:
    """The damage multiplier for a hit on loc (0 the head, 1 a limb, else the body). A long double in the C++: apply it
    with long_double_times() (its values are exact either way)."""
    roll = rand_number(g, 1, 100)
    multi = 1.0

    if loc == 0:  # Head
        if char_get_bonuses(ch, BONUS_POWERHIT):
            if roll <= 15:
                multi = 4.0
            elif char_get_bonuses(ch, BONUS_SOFT):
                multi = 1.0
            else:
                multi = 2.0
        elif char_get_bonuses(ch, BONUS_SOFT):
            multi = 1.0
        else:
            multi = 2.0
    elif loc == 1:  # Limb
        multi = 0.25 if char_get_bonuses(ch, BONUS_SOFT) else 0.5
    elif char_get_bonuses(ch, BONUS_SOFT):  # Body
        multi = 0.5

    return multi


def roll_hitloc(g: GameWorld, ch: char_data, vict: char_data, skill: int) -> int:
    critmax = 1000

    if char_is_npc(ch):
        if char_get_level(ch) > 100:
            skill = rand_number(g, char_get_level(ch), char_get_level(ch) + 10)
        else:
            skill = rand_number(g, char_get_level(ch), 100)

    if char_is_dabura(ch) and not char_is_npc(ch):
        if char_get_skills_base(ch, SKILL_STYLE) >= 75:
            critmax -= 200

    critical = rand_number(g, 80, critmax)

    if skill >= critical or skill >= rand_number(g, 50, 750):
        location = 2
    elif skill >= rand_number(g, 50, 350):
        location = 1
    elif skill >= rand_number(g, 30, 200):
        location = 3
    else:
        location = rand_number(g, 4, 5)

    if not char_is_npc(vict):
        if location == 4 and char_get_limb_condition(vict, 0) <= 0 and char_get_limb_condition(vict, 1) <= 0:  # No arms
            location = 5

        if location == 5 and char_get_limb_condition(vict, 2) <= 0 and char_get_limb_condition(vict, 3) <= 0:  # No legs
            location = 4

        if (
            location == 4 and char_get_limb_condition(vict, 0) <= 0 and char_get_limb_condition(vict, 1) <= 0
        ):  # Both failed, make body
            location = 1

    if char_is_npc(vict):
        if location == 4 and not char_mob_flagged(vict, mob_flag.rarm) and not char_mob_flagged(vict, mob_flag.larm):
            location = 5

        if location == 5 and not char_mob_flagged(vict, mob_flag.rleg) and not char_mob_flagged(vict, mob_flag.lleg):
            location = 4

        if location == 5 and not char_mob_flagged(vict, mob_flag.rarm) and not char_mob_flagged(vict, mob_flag.larm):
            location = 1

    return location


# How much armor reduces by, by the armor below which it applies: (under, multiplier)
_ARMOR_SCALE = (
    (1000, 0.5), (2000, 0.75), (5000, 1), (10000, 2), (20000, 4), (30000, 8), (40000, 12), (60000, 25), (100000, 50),
    (150000, 75), (200000, 150),
)  # fmt: skip

# What each material adds to armor: (0 physical, 1 ki, 2 both; the bonus)
_MATERIAL_ARMOR = {
    MATERIAL_STEEL: (0, 0.05), MATERIAL_IRON: (0, 0.025), MATERIAL_COPPER: (0, 0.01), MATERIAL_BRASS: (0, 0.01),
    MATERIAL_METAL: (0, 0.01), MATERIAL_SILVER: (1, 0.1), MATERIAL_KACHIN: (2, 0.2), MATERIAL_CRYSTAL: (1, 0.05),
    MATERIAL_DIAMOND: (2, 0.05), MATERIAL_PAPER: (2, -0.05), MATERIAL_COTTON: (2, -0.05), MATERIAL_SATIN: (2, -0.05),
    MATERIAL_SILK: (2, -0.05), MATERIAL_BURLAP: (2, -0.05), MATERIAL_VELVET: (2, -0.05), MATERIAL_HEMP: (2, -0.05),
    MATERIAL_WAX: (2, -0.05),
}  # fmt: skip


def _armor_calc(ch: char_data, dmg: int, type_: int) -> int:
    if char_is_npc(ch):
        return 0

    armor = ch.armor
    mult = next((m for under, m in _ARMOR_SCALE if armor < under), 250)
    reduce = int(armor * mult) if isinstance(mult, float) else armor * mult

    # loc: 0 = Physical Bonus, 1 = Ki Bonus, 2 = Bonus To Both (the last piece worn that has a material counts)
    loc = -1
    bonus = 0.0

    for i in range(NUM_WEARS):
        obj = char_get_equipment(ch, i)
        if obj is not None:
            found = _MATERIAL_ARMOR.get(obj_get_value(obj, VAL_ALL_MATERIAL))
            if found is not None:
                loc, bonus = found

    if bonus > 0.95:
        bonus = 0.95

    if loc != -1:
        if type_ == 0:
            if loc in (0, 2):
                reduce = int(reduce + reduce * bonus)
        elif type_ == 1:
            if loc in (1, 2):
                reduce = int(reduce + reduce * bonus)
                reduce = cdiv(reduce, 2)

    return reduce


# The limbs an attack can hurt, by area (0 arms, 1 legs), left first: (limb, the flag checked, the flag cleared, name).
# (quirk: the right arm checks clarm but clears crarm, and both legs check and clear clleg)
_HURT_LIMBS = (
    ((1, player_flag.clarm, player_flag.clarm, "left arm"), (0, player_flag.clarm, player_flag.crarm, "right arm")),
    ((3, player_flag.clleg, player_flag.clleg, "left leg"), (2, player_flag.clleg, player_flag.clleg, "right leg")),
)


def _hurt_limb(g: GameWorld, ch: char_data, vict: char_data | None, chance: int, area: int, power: int) -> None:
    """For Destroying or Breaking Limbs"""
    if vict is None or char_is_npc(vict):
        return

    if chance > axion_dice(g, 100):
        return

    pl = getEffMaxPL(g, vict)
    if power > pl * 0.5:
        dmg = rand_number(g, 25, 40)
    elif power > pl * 0.25:
        dmg = rand_number(g, 15, 24)
    elif power > pl * 0.10:
        dmg = rand_number(g, 8, 14)
    elif power > pl * 0.05:
        dmg = rand_number(g, 4, 7)
    else:
        dmg = rand_number(g, 1, 3)

    if vict.armor > 50000:
        dmg -= 5
    elif vict.armor > 40000:
        dmg -= 4
    elif vict.armor > 30000:
        dmg -= 3
    elif vict.armor > 20000:
        dmg -= 2
    elif vict.armor > 10000:
        dmg -= 1
    elif vict.armor > 5000:
        dmg -= rand_number(g, 0, 1)

    if dmg <= 0:
        return

    if not is_sparring(ch) and area in (0, 1):
        for limb, check, clear, name in _HURT_LIMBS[area]:
            if char_get_limb_condition(vict, limb) - dmg <= 0:
                act(
                    g,
                    str_format("@RYour attack @YDESTROYS @r$N's@R {}!@n", name),
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    str_format("@r$n's@R attack @YDESTROYS@R YOUR {}!@n", name),
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    str_format("@r$n's@R attack @YDESTROYS @r$N's@R {}!@n", name),
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_limb_condition(vict, limb, 0)
                if char_plr_flagged(vict, player_flag.thandw):
                    char_plr_set(vict, player_flag.thandw, False)
                if char_plr_flagged(vict, check):
                    char_plr_set(vict, clear, False)
                remove_limb(g, vict, 2)  # quirk: the left arm, whichever limb it was
                return
            if char_get_limb_condition(vict, limb) > 0:
                char_set_limb_condition(vict, limb, char_get_limb_condition(vict, limb) - dmg)
                act(
                    g,
                    str_format("@RYour attack hurts @r$N's@R {}!@n", name),
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    str_format("@r$n's@R attack hurts YOUR {}!@n", name),
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    str_format("@r$n's@R attack hurts @r$N's@R {}!@n", name),
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                return


# The worn places a hit on each area can damage, by roll from 1 (1 arms, 2 legs, 3 head, 4 body)
_EQ_AREAS = {
    1: (WEAR_FINGER_R, WEAR_FINGER_L, WEAR_ARMS, WEAR_WRIST_R, WEAR_WRIST_L, WEAR_HANDS, WEAR_HANDS, WEAR_HANDS),
    2: (WEAR_LEGS, WEAR_FEET, WEAR_WAIST),
    3: (WEAR_HEAD, WEAR_NECK_1, WEAR_NECK_2, WEAR_EAR_R, WEAR_EAR_L, WEAR_EYE),
    4: (WEAR_BODY, WEAR_ABOUT, WEAR_BACKPACK, WEAR_SH),
}


def dam_eq_loc(g: GameWorld, vict: char_data | None, area: int) -> None:
    """For damaging equipment when hit. Area is 4 possible hit locations in an attack: 1 Arms, 2 legs, 3 head, and 4
    body."""
    if vict is None or getCurPL(g, vict) <= 0:
        return

    places = _EQ_AREAS.get(area)
    location = places[rand_number(g, 1, len(places)) - 1] if places is not None else WEAR_BODY
    _damage_eq(g, vict, location)


def _eq_damage_aftermath(g: GameWorld, vict: char_data) -> None:
    if char_aff_flagged(vict, aff_flag.bless):
        send_to_char(g, vict, "@c...But your blessing seems to have partly mended this damage.@n\r\n")
        act(
            g,
            "@c...but @C$N's@c body glows blue for a moment and the damage mends a little.@n",
            True,
            None,
            None,
            vict,
            act_target(act_to.notvict),
        )
    elif char_aff_flagged(vict, aff_flag.curse):
        send_to_char(g, vict, "@r...and your curse seems to have made the damage three times worse!@n\r\n")
        act(
            g,
            "@c...but @C$N's@c body glows red for a moment and the damage grow three times worse!@n",
            True,
            None,
            None,
            vict,
            act_target(act_to.notvict),
        )


def _damage_eq(g: GameWorld, vict: char_data, location: int) -> None:
    eq = char_get_equipment(vict, location)
    if eq is not None and rand_number(g, 1, 20) >= 19 and not char_aff_flagged(vict, aff_flag.sanctuary):
        if obj_extra_flagged(eq, extra_flag.unbreakable):
            return

        loss = rand_number(g, 2, 5)

        if obj_get_vnum(g, eq) in (obj_vnum(20099), obj_vnum(20098)):
            loss = 1

        if char_aff_flagged(vict, aff_flag.curse):
            loss *= 3
        elif char_aff_flagged(vict, aff_flag.bless) and rand_number(g, 1, 3) == 3:
            loss = 1
        elif char_aff_flagged(vict, aff_flag.bless):
            return

        obj_set_value(eq, VAL_ALL_HEALTH, obj_get_value(eq, VAL_ALL_HEALTH) - loss)
        if obj_get_value(eq, VAL_ALL_HEALTH) <= 0:
            obj_set_value(eq, VAL_ALL_HEALTH, 0)
            obj_extra_set(eq, extra_flag.broken, True)
            act(g, "@WYour $p@W completely breaks!@n", False, None, eq, vict, act_target(act_to.vict))
            act(g, "@C$N's@W $p@W completely breaks!@n", False, None, eq, vict, act_target(act_to.notvict))
            perform_remove(g, vict, location)
            if not char_is_npc(vict):
                save_char(g, vict)
        elif obj_get_value(eq, VAL_ALL_MATERIAL) in (MATERIAL_LEATHER, MATERIAL_COTTON, MATERIAL_SILK):
            act(g, "@WYour $p@W rips a little!@n", False, None, eq, vict, act_target(act_to.vict))
            act(g, "@C$N's@W $p@W rips a little!@n", False, None, eq, vict, act_target(act_to.notvict))
            _eq_damage_aftermath(g, vict)
        else:
            act(g, "@WYour $p@W cracks a little!@n", False, None, eq, vict, act_target(act_to.vict))
            act(g, "@C$N's@W $p@W cracks a little!@n", False, None, eq, vict, act_target(act_to.notvict))
            _eq_damage_aftermath(g, vict)


def huge_update(g: GameWorld) -> None:
    dge = 0
    skill = 0
    bonus = 1
    count = 0
    dmg = 0
    ch = None
    for k in each_obj(g):
        if obj_get_aucter(k) > 0 and obj_get_aucTime(k) + 604800 <= game_now(g):
            if obj_get_in_room(k) != room_vnum(0) and obj_get_in_room(k) == room_vnum(80):
                inroom = obj_get_in_room(k)
                room_set_flag(g, inroom, room_flag.house_crash, False)
                extract_obj(g, k)
                continue
        if obj_get_kicharge(k) <= 0:
            continue
        if obj_get_vnum(g, k) != obj_vnum(82) and obj_get_vnum(g, k) != obj_vnum(83):
            continue
        if obj_get_distance(k) <= 0:
            if obj_get_kitype(k) == 497:
                if char_get_in_room(nn(obj_get_target(g, k))) == obj_get_in_room(k):
                    ch = nn(obj_get_user(g, k))
                    if char_get_in_room(ch) == obj_get_in_room(k):
                        bonus = 2
                    act(
                        g,
                        "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on YOU! It eclipses everything above you as it crushes down into you! You struggle against it with all your might!@n",
                        True,
                        nn(obj_get_target(g, k)),
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on @C$n@W! It completely obscures $m from view as it crushes into $s body! It appears to be facing some resistance from $m!@n",
                        True,
                        nn(obj_get_target(g, k)),
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    send_to_room(g, obj_get_in_room(k), "\r\n")
                    if getCurPL(g, nn(obj_get_target(g, k))) * bonus < obj_get_kicharge(k) * 5:
                        act(
                            g,
                            "@WYour strength is no match for the power of the attack! It slowly grinds into you before exploding into a massive blast!@n",
                            True,
                            nn(obj_get_target(g, k)),
                            None,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@C$n@W's strength is no match for the power of the attack! It slowly grinds into $m before exploding into a massive blast!@n",
                            True,
                            nn(obj_get_target(g, k)),
                            None,
                            None,
                            act_target(act_to.room),
                        )
                        skill = init_skill(g, ch, SKILL_GENKIDAMA)
                        dmg = int(obj_get_kicharge(k) * 1.25)
                        hurt(g, 0, 0, ch, nn(obj_get_target(g, k)), None, dmg, 1)
                        dmg = cdiv(dmg, 2)
                        for vict in room_people(g, obj_get_in_room(k)):
                            if vict == ch:
                                continue
                            if char_aff_flagged(vict, aff_flag.spirit) and not char_is_npc(vict):
                                continue
                            if vict == nn(obj_get_target(g, k)):
                                continue
                            if char_aff_flagged(vict, aff_flag.group):
                                if char_get_master(g, vict) == ch:
                                    continue
                                if char_get_master(g, ch) == vict:
                                    continue
                                if char_get_master(g, vict) == char_get_master(g, ch):
                                    continue
                            if char_get_level(vict) <= 8 and not char_is_npc(vict):
                                continue
                            if char_mob_flagged(vict, mob_flag.nokill):
                                continue
                            dge = handle_dodge(g, vict)
                            if (
                                (
                                    (not char_is_npc(vict) and char_is_icer(vict) and rand_number(g, 1, 30) >= 28)
                                    or char_aff_flagged(vict, aff_flag.zanzoken)
                                )
                                and (getCurST(g, vict)) >= 1
                                and char_get_position(vict) != POS_SLEEPING
                            ):
                                act(
                                    g,
                                    "@C$N@c disappears, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@cYou disappear, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@C$N@c disappears, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                char_aff_set(vict, aff_flag.zanzoken, False)
                                pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
                                hurt(g, 0, 0, ch, vict, None, 0, 1)
                                continue
                            if dge + rand_number(g, -10, 5) > skill:
                                act(
                                    g,
                                    "@c$N@W manages to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@WYou manage to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@c$N@W manages to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                hurt(g, 0, 0, ch, vict, None, 0, 1)
                                improve_skill(g, vict, SKILL_DODGE, 0)
                                continue
                            count += 1
                            if char_is_npc(vict) and count > 10:
                                if getCurPL(g, vict) < dmg:
                                    loss = 0.0
                                    if count >= 30:
                                        loss = 0.80
                                    elif count >= 20:
                                        loss = 0.6
                                    elif count >= 15:
                                        loss = 0.4
                                    elif count >= 10:
                                        loss = 0.25
                                    char_set_exp(vict, int(char_get_exp(vict) - char_get_exp(vict) * loss))
                            act(
                                g,
                                "@R$N@r is caught by the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g, "@RYou are caught by the explosion!@n", True, ch, None, vict, act_target(act_to.vict)
                            )
                            act(
                                g,
                                "@R$N@r is caught by the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            hurt(g, 0, 0, ch, vict, None, dmg, 1)
                            continue
                        room_set_dmg(g, obj_get_in_room(k), 100)
                        if (zone := find_zone_by_thing(g, char_get_in_room(ch))) is not None:
                            send_to_zone(g, "A MASSIVE explosion shakes the entire area!\r\n", zone)
                        extract_obj(g, k)
                        continue
                    else:
                        act(
                            g,
                            "@WYou manage to overpower the attack! You lift up into the sky slowly with it and toss it up and away out of sight!@n",
                            True,
                            nn(obj_get_target(g, k)),
                            None,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@C$n@W manages to unbelievably overpower the attack! It is lifted up into the sky and tossed away dramaticly!@n",
                            True,
                            nn(obj_get_target(g, k)),
                            None,
                            None,
                            act_target(act_to.room),
                        )
                        hurt(g, 0, 0, ch, nn(obj_get_target(g, k)), None, 0, 1)
                        decCurST(g, nn(obj_get_target(g, k)), cdiv(obj_get_kicharge(k), 4), 0)
                        extract_obj(g, k)
                        continue
                elif char_get_in_room(nn(obj_get_target(g, k))) != obj_get_in_room(k):
                    ch = nn(obj_get_user(g, k))
                    send_to_room(
                        g,
                        obj_get_in_room(k),
                        "@WThe large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W descends on the area! It slowly burns into the ground before exploding magnificently!@n\r\n",
                    )
                    skill = init_skill(g, ch, SKILL_GENKIDAMA)
                    dmg = obj_get_kicharge(k)
                    dmg = cdiv(dmg, 2)
                    for vict in room_people(g, obj_get_in_room(k)):
                        if vict == ch:
                            continue
                        if char_aff_flagged(vict, aff_flag.spirit) and not char_is_npc(vict):
                            continue
                        if char_aff_flagged(vict, aff_flag.group) and (
                            char_get_master(g, vict) == ch or char_get_master(g, ch) == vict
                        ):
                            continue
                        if char_get_level(vict) <= 8 and not char_is_npc(vict):
                            continue
                        if char_mob_flagged(vict, mob_flag.nokill):
                            continue
                        dge = handle_dodge(g, vict)
                        if (
                            (
                                (not char_is_npc(vict) and char_is_icer(vict) and rand_number(g, 1, 30) >= 28)
                                or char_aff_flagged(vict, aff_flag.zanzoken)
                            )
                            and (getCurST(g, vict)) >= 1
                            and char_get_position(vict) != POS_SLEEPING
                        ):
                            act(
                                g,
                                "@C$N@c disappears, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@cYou disappear, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@C$N@c disappears, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            char_aff_set(vict, aff_flag.zanzoken, False)
                            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
                            hurt(g, 0, 0, ch, vict, None, 0, 1)
                            continue
                        if dge + rand_number(g, -10, 5) > skill:
                            act(
                                g,
                                "@c$N@W manages to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@WYou manage to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@c$N@W manages to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            hurt(g, 0, 0, ch, vict, None, 0, 1)
                            improve_skill(g, vict, SKILL_DODGE, 0)
                            continue
                        act(g, "@R$N@r is caught by the explosion!@n", True, ch, None, vict, act_target(act_to.actor))
                        act(g, "@RYou are caught by the explosion!@n", True, ch, None, vict, act_target(act_to.vict))
                        act(g, "@R$N@r is caught by the explosion!@n", True, ch, None, vict, act_target(act_to.notvict))
                        hurt(g, 0, 0, ch, vict, None, dmg, 1)
                        continue
                    room_set_dmg(g, obj_get_in_room(k), 100)
                    if (zone := find_zone_by_thing(g, char_get_in_room(ch))) is not None:
                        send_to_zone(g, "A MASSIVE explosion shakes the entire area!\r\n", zone)
                    extract_obj(g, k)
                    continue
                continue
            if obj_get_kitype(k) == 498:
                if char_get_in_room(nn(obj_get_target(g, k))) == obj_get_in_room(k):
                    ch = nn(obj_get_user(g, k))
                    if char_get_in_room(ch) == obj_get_in_room(k):
                        bonus = 2
                    act(
                        g,
                        "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on YOU! It eclipses everything above you as it crushes down into you! You struggle against it with all your might!@n",
                        True,
                        nn(obj_get_target(g, k)),
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on @C$n@W! It completely obscures $m from view as it crushes into $s body! It appears to be facing some resistance from $m!@n",
                        True,
                        nn(obj_get_target(g, k)),
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    send_to_room(g, obj_get_in_room(k), "\r\n")
                    if getCurPL(g, nn(obj_get_target(g, k))) * bonus < obj_get_kicharge(k) * 10:
                        act(
                            g,
                            "@WYour strength is no match for the power of the attack! It slowly grinds into you before exploding into a massive blast!@n",
                            True,
                            nn(obj_get_target(g, k)),
                            None,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@C$n@W's strength is no match for the power of the attack! It slowly grinds into $m before exploding into a massive blast!@n",
                            True,
                            nn(obj_get_target(g, k)),
                            None,
                            None,
                            act_target(act_to.room),
                        )
                        skill = init_skill(g, ch, SKILL_GENOCIDE)
                        dmg = obj_get_kicharge(k)
                        hurt(g, 0, 0, ch, nn(obj_get_target(g, k)), None, dmg, 1)
                        dmg = cdiv(dmg, 2)
                        for vict in room_people(g, obj_get_in_room(k)):
                            if vict == ch:
                                continue
                            if char_aff_flagged(vict, aff_flag.spirit) and not char_is_npc(vict):
                                continue
                            if vict == nn(obj_get_target(g, k)):
                                continue
                            if char_aff_flagged(vict, aff_flag.group):
                                if char_get_master(g, vict) == ch:
                                    continue
                                if char_get_master(g, ch) == vict:
                                    continue
                                if char_get_master(g, vict) == char_get_master(g, ch):
                                    continue
                            if char_get_level(vict) <= 8 and not char_is_npc(vict):
                                continue
                            if char_mob_flagged(vict, mob_flag.nokill):
                                continue
                            dge = handle_dodge(g, vict)
                            if (
                                (
                                    (not char_is_npc(vict) and char_is_icer(vict) and rand_number(g, 1, 30) >= 28)
                                    or char_aff_flagged(vict, aff_flag.zanzoken)
                                )
                                and (getCurST(g, vict)) >= 1
                                and char_get_position(vict) != POS_SLEEPING
                            ):
                                act(
                                    g,
                                    "@C$N@c disappears, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@cYou disappear, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@C$N@c disappears, avoiding the explosion!@n",
                                    False,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                char_aff_set(vict, aff_flag.zanzoken, False)
                                pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
                                continue
                            if dge + rand_number(g, -10, 5) > skill:
                                act(
                                    g,
                                    "@c$N@W manages to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@WYou manage to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@c$N@W manages to escape the explosion!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                hurt(g, 0, 0, ch, vict, None, 0, 1)
                                improve_skill(g, vict, SKILL_DODGE, 0)
                                continue
                            count += 1
                            if char_is_npc(vict) and count > 10:
                                if getCurPL(g, vict) < dmg:
                                    loss = 0.0
                                    if count >= 30:
                                        loss = 0.80
                                    elif count >= 20:
                                        loss = 0.6
                                    elif count >= 15:
                                        loss = 0.4
                                    elif count >= 10:
                                        loss = 0.25
                                    char_set_exp(vict, int(char_get_exp(vict) - char_get_exp(vict) * loss))
                            act(
                                g,
                                "@R$N@r is caught by the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g, "@RYou are caught by the explosion!@n", True, ch, None, vict, act_target(act_to.vict)
                            )
                            act(
                                g,
                                "@R$N@r is caught by the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            hurt(g, 0, 0, ch, vict, None, dmg, 1)
                            continue
                        room_set_dmg(g, obj_get_in_room(k), 100)
                        if (zone := find_zone_by_thing(g, char_get_in_room(ch))) is not None:
                            send_to_zone(g, "A MASSIVE explosion shakes the entire area!\r\n", zone)
                        extract_obj(g, k)
                        continue
                    else:
                        act(
                            g,
                            "@WYou manage to overpower the attack! You lift up into the sky slowly with it and toss it up and away out of sight!@n",
                            True,
                            nn(obj_get_target(g, k)),
                            None,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@C$n@W manages to unbelievably overpower the attack! It is lifted up into the sky and tossed away dramaticly!@n",
                            True,
                            nn(obj_get_target(g, k)),
                            None,
                            None,
                            act_target(act_to.room),
                        )
                        hurt(g, 0, 0, ch, nn(obj_get_target(g, k)), None, 0, 1)
                        decCurST(g, nn(obj_get_target(g, k)), cdiv(obj_get_kicharge(k), 4), 0)
                        extract_obj(g, k)
                        continue
                elif char_get_in_room(nn(obj_get_target(g, k))) != obj_get_in_room(k):
                    ch = nn(obj_get_user(g, k))
                    send_to_room(
                        g,
                        obj_get_in_room(k),
                        "@WThe large @mG@Me@wn@mo@Mc@wi@md@Me@W descends on the area! It slowly burns into the ground before exploding magnificantly!@n\r\n",
                    )
                    skill = init_skill(g, ch, SKILL_GENOCIDE)
                    dmg = obj_get_kicharge(k)
                    dmg = cdiv(dmg, 2)
                    for vict in room_people(g, obj_get_in_room(k)):
                        if vict == ch:
                            continue
                        if char_aff_flagged(vict, aff_flag.spirit) and not char_is_npc(vict):
                            continue
                        if char_aff_flagged(vict, aff_flag.group) and (
                            char_get_master(g, vict) == ch or char_get_master(g, ch) == vict
                        ):
                            continue
                        if char_get_level(vict) <= 8 and not char_is_npc(vict):
                            continue
                        if char_mob_flagged(vict, mob_flag.nokill):
                            continue
                        dge = handle_dodge(g, vict)
                        if (
                            (
                                (not char_is_npc(vict) and char_is_icer(vict) and rand_number(g, 1, 30) >= 28)
                                or char_aff_flagged(vict, aff_flag.zanzoken)
                            )
                            and (getCurST(g, vict)) >= 1
                            and char_get_position(vict) != POS_SLEEPING
                        ):
                            act(
                                g,
                                "@C$N@c disappears, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@cYou disappear, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@C$N@c disappears, avoiding the explosion!@n",
                                False,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            char_aff_set(vict, aff_flag.zanzoken, False)
                            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
                            continue
                        if dge + rand_number(g, -10, 5) > skill:
                            act(
                                g,
                                "@c$N@W manages to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@WYou manage to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@c$N@W manages to escape the explosion!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            hurt(g, 0, 0, ch, vict, None, 0, 1)
                            improve_skill(g, vict, SKILL_DODGE, 0)
                            continue
                        act(g, "@R$N@r is caught by the explosion!@n", True, ch, None, vict, act_target(act_to.actor))
                        act(g, "@RYou are caught by the explosion!@n", True, ch, None, vict, act_target(act_to.vict))
                        act(g, "@R$N@r is caught by the explosion!@n", True, ch, None, vict, act_target(act_to.notvict))
                        hurt(g, 0, 0, ch, vict, None, dmg, 1)
                        continue
                    room_set_dmg(g, obj_get_in_room(k), 100)
                    if (zone := find_zone_by_thing(g, char_get_in_room(ch))) is not None:
                        send_to_zone(g, "A MASSIVE explosion shakes the entire area!\r\n", zone)
                    extract_obj(g, k)
                    continue
                continue
            extract_obj(g, k)
            continue
        act(g, "$p@W descends slowly towards the ground!@n", True, None, k, None, act_target(act_to.room))
        obj_set_distance(k, obj_get_distance(k) - 1)


def homing_update(g: GameWorld) -> None:
    for k in each_obj(g):
        if obj_get_kicharge(k) <= 0:
            continue
        if (
            obj_get_vnum(g, k) != obj_vnum(80)
            and obj_get_vnum(g, k) != obj_vnum(81)
            and obj_get_vnum(g, k) != obj_vnum(84)
        ):
            continue
        if obj_get_target(g, k) is not None and obj_get_user(g, k) is not None:
            ch = nn(obj_get_user(g, k))
            vict = nn(obj_get_target(g, k))
            if obj_get_vnum(g, k) == obj_vnum(80):
                if not obj_get_in_room(k):
                    continue
                if obj_get_in_room(k) != char_get_in_room(vict):
                    act(g, "@wThe $p@w pursues after you!@n", True, vict, k, None, act_target(act_to.actor))
                    act(g, "@wThe $p@W pursues after @C$n@w!@n", True, vict, k, None, act_target(act_to.room))
                    obj_from_room(g, k)
                    obj_to_room(g, k, char_get_in_room(vict))
                    continue
                act(
                    g,
                    "@RThe $p@R makes a tight turn and rockets straight for you!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@RThe $p@R makes a tight turn and rockets straight for @r$n@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.room),
                )
                if handle_parry(g, vict) < rand_number(g, 1, 140):
                    act(
                        g,
                        "@rThe $p@r slams into your body, exploding in a flash of bright light!@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@rThe $p@r slams into @R$n's@r body, exploding in a flash of bright light!@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = obj_get_kicharge(k)
                    extract_obj(g, k)
                    hurt(g, 0, 0, ch, vict, None, dmg, 1)
                    continue
                if rand_number(g, 1, 3) > 1:
                    act(
                        g,
                        "@wYou manage to deflect the $p@W sending it flying away and depleting some of its energy.@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@C$n @wmanages to deflect the $p@w sending it flying away and depleting some of its energy.@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.room),
                    )
                    obj_set_kicharge(k, obj_get_kicharge(k) - (cdiv(obj_get_kicharge(k), 10)))
                    if obj_get_kicharge(k) <= 0:
                        send_to_room(
                            g,
                            obj_get_in_room(k),
                            str_format("{} has lost all its energy and disappears.\r\n", obj_get_short_description(k)),
                        )
                        extract_obj(g, k)
                    continue
                act(
                    g,
                    "@wYou manage to deflect the $p@w sending it flying away into the nearby surroundings!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@C$n @wmanages to deflect the $p@w sending it flying away into the nearby surroundings!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.room),
                )
                if room_get_dmg(g, char_get_in_room(vict)) <= 95:
                    room_set_dmg(g, char_get_in_room(vict), room_get_dmg(g, char_get_in_room(vict)) + (5))
                extract_obj(g, k)
                continue
                continue
            elif obj_get_vnum(g, k) == obj_vnum(81) or obj_get_vnum(g, k) == obj_vnum(84):
                if obj_get_in_room(k) != char_get_in_room(vict):
                    act(
                        g,
                        "@wYou lose sight of @C$N@W and let $p@W fly away!@n",
                        True,
                        ch,
                        k,
                        vict,
                        act_target(act_to.actor),
                    )
                    act(g, "@wYou manage to escape @C$n's@W $p@W!@n", True, ch, k, vict, act_target(act_to.vict))
                    act(
                        g,
                        "@C$n@W loses sight of @c$N@W and lets $s $p@W fly away!@n",
                        True,
                        ch,
                        k,
                        vict,
                        act_target(act_to.notvict),
                    )
                    extract_obj(g, k)
                    continue
                act(
                    g,
                    "@RYou move your hand and direct $p@R after @r$N@R!@n",
                    True,
                    ch,
                    k,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@r$n@R moves $s hand and directs $p@R after YOU!@n", True, ch, k, vict, act_target(act_to.vict))
                act(
                    g,
                    "@r$n@R moves $s hand and directs $p@R after @r$N@R!@n",
                    True,
                    ch,
                    k,
                    vict,
                    act_target(act_to.notvict),
                )
                if handle_parry(g, vict) < rand_number(g, 1, 140):
                    if obj_get_vnum(g, k) != obj_vnum(84):
                        act(
                            g,
                            "@rThe $p@r slams into your body, exploding in a flash of bright light!@n",
                            True,
                            vict,
                            k,
                            None,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@rThe $p@r slams into @R$n's@r body, exploding in a flash of bright light!@n",
                            True,
                            vict,
                            k,
                            None,
                            act_target(act_to.room),
                        )
                        dmg = obj_get_kicharge(k)
                        extract_obj(g, k)
                        hurt(g, 0, 0, ch, vict, None, dmg, 1)
                    elif obj_get_vnum(g, k) == obj_vnum(84):
                        dmg = obj_get_kicharge(k)
                        if dmg > cdiv(getEffMaxPL(g, vict), 5) and (not char_is_majin(vict) and not char_is_bio(vict)):
                            act(
                                g,
                                "@R$N@r is cut in half by the attack!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@rYou are cut in half by the attack!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.vict),
                            )
                            act(
                                g,
                                "@R$N@r is cut in half by the attack!@n",
                                True,
                                ch,
                                None,
                                vict,
                                act_target(act_to.notvict),
                            )
                            die(g, vict, ch)
                            if char_aff_flagged(ch, aff_flag.group):
                                group_gain(g, ch, vict)
                            else:
                                solo_gain(g, ch, vict)
                            if not char_is_npc(ch) and (ch != vict) and char_prf_flagged(g, ch, pref_flag.autogold):
                                _do("do_get", g, ch, "all.zenni corpse")
                            if not char_is_npc(ch) and (ch != vict) and char_prf_flagged(g, ch, pref_flag.autoloot):
                                _do("do_get", g, ch, "all corpse")
                        elif dmg > cdiv(getEffMaxPL(g, vict), 5) and (char_is_majin(vict) or char_is_bio(vict)):
                            if char_get_skill(vict, SKILL_REGENERATE) > rand_number(g, 1, 101) and (
                                getCurKI(g, vict)
                            ) >= cdiv(getMaxKI(g, vict), 40):
                                act(
                                    g,
                                    "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.actor),
                                )
                                act(
                                    g,
                                    "@rYou are cut in half by the attack but regenerate a moment later!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.vict),
                                )
                                act(
                                    g,
                                    "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
                                    True,
                                    ch,
                                    None,
                                    vict,
                                    act_target(act_to.notvict),
                                )
                                decCurKI(g, vict, cdiv(getMaxKI(g, vict), 40), 0)
                                hurt(g, 0, 0, ch, vict, None, dmg, 1)
                            elif dmg > cdiv(getEffMaxPL(g, vict), 5) and (char_is_majin(vict) or char_is_bio(vict)):
                                if char_get_skill(vict, SKILL_REGENERATE) > rand_number(g, 1, 101) and (
                                    getCurKI(g, vict)
                                ) >= cdiv(getMaxKI(g, vict), 40):
                                    act(
                                        g,
                                        "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.actor),
                                    )
                                    act(
                                        g,
                                        "@rYou are cut in half by the attack but regenerate a moment later!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.vict),
                                    )
                                    act(
                                        g,
                                        "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.notvict),
                                    )
                                    decCurKI(g, vict, cdiv(getMaxKI(g, vict), 40), 0)
                                    hurt(g, 0, 0, ch, vict, None, dmg, 1)
                                else:
                                    act(
                                        g,
                                        "@R$N@r is cut in half by the attack!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.actor),
                                    )
                                    act(
                                        g,
                                        "@rYou are cut in half by the attack!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.vict),
                                    )
                                    act(
                                        g,
                                        "@R$N@r is cut in half by the attack!@n",
                                        True,
                                        ch,
                                        None,
                                        vict,
                                        act_target(act_to.notvict),
                                    )
                                    die(g, vict, ch)
                                    if char_aff_flagged(ch, aff_flag.group):
                                        group_gain(g, ch, vict)
                                    else:
                                        solo_gain(g, ch, vict)
                                    if (
                                        not char_is_npc(ch)
                                        and (ch != vict)
                                        and char_prf_flagged(g, ch, pref_flag.autogold)
                                    ):
                                        _do("do_get", g, ch, "all.zenni corpse")
                                    if (
                                        not char_is_npc(ch)
                                        and (ch != vict)
                                        and char_prf_flagged(g, ch, pref_flag.autoloot)
                                    ):
                                        _do("do_get", g, ch, "all corpse")
                        else:
                            act(
                                g,
                                "@rThe $p@r slams into your body, exploding in a flash of bright light!@n",
                                True,
                                vict,
                                k,
                                None,
                                act_target(act_to.actor),
                            )
                            act(
                                g,
                                "@rThe $p@r slams into @R$n's@r body, exploding in a flash of bright light!@n",
                                True,
                                vict,
                                k,
                                None,
                                act_target(act_to.room),
                            )
                            hurt(g, 0, 0, ch, vict, None, dmg, 1)
                        extract_obj(g, k)
                    continue
                if rand_number(g, 1, 3) > 1:
                    act(
                        g,
                        "@wYou manage to deflect the $p@W sending it flying away and depleting some of its energy.@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@C$n @wmanages to deflect the $p@w sending it flying away and depleting some of its energy.@n",
                        True,
                        vict,
                        k,
                        None,
                        act_target(act_to.room),
                    )
                    obj_set_kicharge(k, obj_get_kicharge(k) - (cdiv(obj_get_kicharge(k), 10)))
                    if obj_get_kicharge(k) <= 0:
                        send_to_room(
                            g,
                            obj_get_in_room(k),
                            str_format("{} has lost all its energy and disappears.\r\n", obj_get_short_description(k)),
                        )
                        extract_obj(g, k)
                    continue
                act(
                    g,
                    "@wYou manage to deflect the $p@w sending it flying away into the nearby surroundings!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@C$n @wmanages to deflect the $p@w sending it flying away into the nearby surroundings!@n",
                    True,
                    vict,
                    k,
                    None,
                    act_target(act_to.room),
                )
                if room_get_dmg(g, char_get_in_room(vict)) <= 95:
                    room_set_dmg(g, char_get_in_room(vict), room_get_dmg(g, char_get_in_room(vict)) + (5))
                extract_obj(g, k)
                continue


def _style_bonus(ch: char_data) -> int:
    """A player's defense bonus from their fighting style."""
    style = char_get_skills_base(ch, SKILL_STYLE)
    return next((b for least, b in ((100, 5), (80, 4), (60, 3), (40, 2), (20, 1)) if style >= least), 0)


def _smart_mob_roll(g: GameWorld, ch: char_data, tiers: tuple[tuple[int, int, int], ...]) -> int:
    """A humanoid mob's defense roll, by its level: (at least, low, high), else 15 up to its level."""
    level = char_get_level(ch)
    for least, lo, hi in tiers:
        if level >= least:
            return rand_number(g, lo, hi)
    top = level
    if top < 15:
        top = 16
    return rand_number(g, 15, top)


def _handle_block(g: GameWorld, ch: char_data) -> int:
    if axion_dice(g, 0) <= 4:  # Critical failure
        return 1

    if not char_is_npc(ch):  # Players
        if not char_get_skill(ch, SKILL_BLOCK):
            return 0
        num = char_get_skill(ch, SKILL_BLOCK)
        if char_is_mutant(ch) and (char_get_genome(ch, 0) == 3 or char_get_genome(ch, 1) == 3):
            num += 10
        return num + _style_bonus(ch)
    if not char_is_humanoid(ch):  # Animal/monster types
        top = cdiv(char_get_level(ch), 4)
        if top < 5:
            top = 6
        return rand_number(g, 5, top)
    # Intelligent Skills Mobs
    return _smart_mob_roll(g, ch, ((110, 95, 105), (100, 85, 95), (90, 70, 85), (75, 50, 70), (40, 40, 50)))


def handle_dodge(g: GameWorld, ch: char_data) -> int:
    if axion_dice(g, 0) <= 4:  # Critical failure
        return 1

    if not char_is_npc(ch):  # Players
        if not char_get_skill(ch, SKILL_DODGE):
            return 0
        num = char_get_skill(ch, SKILL_DODGE)
        if char_is_mutant(ch) and (char_get_genome(ch, 0) == 3 or char_get_genome(ch, 1) == 3):
            num += 10
        num += _style_bonus(ch)
        survival = char_get_skills_base(ch, SKILL_SURVIVAL)
        if survival >= 100:
            num += 3
        elif survival >= 75:
            num += 2
        elif survival >= 50:
            num += 1
        # (quirk: only the top tier reads roll, the rest read survival)
        if char_get_skills_base(ch, SKILL_ROLL) >= 100:
            num += 5
        elif survival >= 80:
            num += 4
        elif survival >= 60:
            num += 3
        elif survival >= 40:
            num += 2
        elif survival >= 20:
            num += 1
        if group_bonus(g, ch, 2) == 8:
            num = int(num + num * 0.05)
        return num
    if not char_is_humanoid(ch):  # Animal/monster types
        top = cdiv(char_get_level(ch) + 1, 8)
        if top < 5:
            top = 6
        return rand_number(g, 5, top)
    # Intelligent Skills Mobs
    return _smart_mob_roll(g, ch, ((110, 95, 105), (100, 75, 95), (90, 50, 85), (75, 30, 70), (40, 20, 50)))


def check_def(g: GameWorld, vict: char_data) -> int:
    pry = handle_parry(g, vict)
    dge = handle_dodge(g, vict)
    blk = _handle_block(g, vict)

    index = pry + dge + blk

    if index > 0:
        index = cdiv(index, 3)

    if char_aff_flagged(vict, aff_flag.knocked):
        index = 0
    return index


def handle_defense(g: GameWorld, vict: char_data) -> tuple[int, int, int]:
    """vict's parry, block and dodge (the C++ fills three ints)."""
    pry = handle_parry(g, vict)
    blk = _handle_block(g, vict)
    dge = handle_dodge(g, vict)

    if not char_is_npc(vict):
        if char_get_bonuses(vict, BONUS_WALL):
            blk = int(blk + char_get_skill(vict, SKILL_BLOCK) * 0.20)

        if char_get_bonuses(vict, BONUS_PUSHOVER):
            blk = int(blk - char_get_skill(vict, SKILL_BLOCK) * 0.20)

        if char_get_equipment(vict, WEAR_WIELD1) is None and char_get_equipment(vict, WEAR_WIELD2) is None:
            blk += 4

        if blk > 110:
            blk = 110

        if char_get_bonuses(vict, BONUS_EVASIVE):
            dge = int(dge + char_get_skill(vict, SKILL_DODGE) * 0.15)

        if char_get_bonuses(vict, BONUS_PUNCHINGBAG):
            dge = int(dge - char_get_skill(vict, SKILL_DODGE) * 0.15)

        if dge > 110:
            dge = 110

        if pry > 110:
            pry = 110
        if char_plr_flagged(vict, player_flag.goop) and rand_number(g, 1, 100) >= 15:
            dge += 100
            blk += 100
            pry += 100

    return pry, blk, dge


def parry_ki(
    g: GameWorld,
    attperc: float,
    ch: char_data,
    vict: char_data,
    sname: str,
    prob: int,
    perc: int,
    skill: int,
    type_: int,
) -> None:
    foundv = False
    foundo = False

    for tch in room_people(g, ch.in_room):
        if tch is ch or tch is vict:
            continue
        if not can_kill(g, ch, tch, None, 1):
            continue

        if rand_number(g, 1, 101) >= 90 and not foundv:
            if handle_parry(g, tch) > rand_number(g, 1, 140):
                act(
                    g,
                    str_format("@C$N@W deflects your {}, sending it flying away!@n", sname),
                    True,
                    ch,
                    None,
                    tch,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    str_format("@WYou deflect @C$n's@W {} sending it flying away!@n", sname),
                    True,
                    ch,
                    None,
                    tch,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    str_format("@C$N@W deflects @c$n's@W {} sending it flying away!@n", sname),
                    True,
                    ch,
                    None,
                    tch,
                    act_target(act_to.notvict),
                )
                foundv = False
            else:
                foundv = True
                act(
                    g,
                    str_format(
                        "@WYou watch as the deflected {} slams into @C$N@W, exploding with a roar of blinding light!@n",
                        sname,
                    ),
                    True,
                    vict,
                    None,
                    tch,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    str_format(
                        "@c$n@W watches as the deflected {} slams into you! The {} explodes with a roar of blinding light!@n",
                        sname,
                        sname,
                    ),
                    True,
                    vict,
                    None,
                    tch,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    str_format(
                        "@c$n@W watches as the deflected {} slams into @C$N@W! The {} explodes with a roar of blinding light!@n",
                        sname,
                        sname,
                    ),
                    True,
                    vict,
                    None,
                    tch,
                    act_target(act_to.notvict),
                )
                dmg = damtype(g, ch, type_, skill, attperc)
                hurt(g, 0, 0, ch, tch, None, dmg, 1)
                return

    for tob in room_contents(g, ch.in_room):
        if obj_extra_flagged(tob, extra_flag.unbreakable):
            continue
        if foundo:
            continue
        if rand_number(g, 1, 101) >= 80:
            foundo = True
            act(
                g,
                str_format(
                    "@WYou watch as the deflected {} slams into @g$p@W, exploding with a roar of blinding light!@n",
                    sname,
                ),
                True,
                vict,
                tob,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                str_format(
                    "@c$n@W watches as the deflected {} slams into @g$p@W, exploding with a roar of blinding light!@n",
                    sname,
                ),
                True,
                vict,
                tob,
                None,
                act_target(act_to.room),
            )
            hurt(g, 0, 0, ch, None, tob, 25, 1)
            return

    if (not foundo or not foundv) and not room_flagged(g, vict.in_room, room_flag.space):
        act(
            g,
            str_format(
                "@WYou watch as the deflected {} slams into the ground, exploding with a roar of blinding light!@n",
                sname,
            ),
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            str_format("@WThe deflected {} slams into the ground, exploding with a roar of blinding light!@n", sname),
            True,
            vict,
            None,
            None,
            act_target(act_to.room),
        )
        tech_impact_scenery(g, ch, vict, vict.in_room, 1)
        if room_get_dmg(g, ch.in_room) <= 95:
            room_set_dmg(g, ch.in_room, room_get_dmg(g, ch.in_room) + 5)
        if (zone := find_zone_by_thing(g, ch.in_room)) is not None:
            send_to_zone(g, "An explosion shakes the entire area!\r\n", zone)


def _both(g: GameWorld, ch: char_data, vict: char_data, text: str, room_text: str | None = None) -> None:
    """The same message to ch and the room."""
    act(g, text, True, ch, None, vict, act_target(act_to.actor))
    act(g, text if room_text is None else room_text, True, ch, None, vict, act_target(act_to.room))


# What a dodged ki attack does to the scenery, by roll from 1 (none past the list): outside, and inside
_SCENERY_OUTSIDE = (
    "Debris is thrown into the air and showers down thunderously!", None, "A cloud of dust envelopes the entire area!",
    "The surrounding area roars and shudders from the impact!", "The ground shatters apart from the stress of the impact!",
    "The explosion continues to burn spreading out and devouring some more of the ground before dying out.",
)  # fmt: skip
_SCENERY_INSIDE = (
    "Debris is thrown into the air and showers down thunderously!",
    "The structure of the surrounding room cracks and quakes from the blast!",
    "Parts of the ceiling collapse, crushing into the floor!", "The surrounding area roars and shudders from the impact!",
    "The ground shatters apart from the stress of the impact!", "The walls of the surrounding room crack in the same instant!",
)  # fmt: skip
_WATER_SURFACE = (
    "A huge column of water erupts from the impact!", "The impact briefly causes a swirling vortex of water!",
    "A huge depression forms in the water and erupts into a wave from the impact!",
)  # fmt: skip


def dodge_ki(g: GameWorld, ch: char_data, vict: char_data, type_: int, type2: int, skill: int, skill2: int) -> None:
    if type_ == 0 and not room_flagged(g, vict.in_room, room_flag.space):
        if room_sect(g, ch.in_room) != SECT_INSIDE:
            impact_sound(g, ch, "@wA loud roar is heard nearby!@n\r\n")
            r = rand_number(g, 1, 8)
            if r == 2:
                if rand_number(g, 1, 4) == 4 and room_get_geffect(g, vict.in_room) == 0:
                    room_set_geffect(g, vict.in_room, 1)
                    _both(
                        g,
                        ch,
                        vict,
                        "Lava spews up through cracks in the ground, roaring into the sky as a large column of molten rock!",
                    )
            elif r <= 6:
                _both(g, ch, vict, nn(_SCENERY_OUTSIDE[r - 1]))
        if room_sect(g, vict.in_room) == SECT_UNDERWATER:
            r = rand_number(g, 1, 3)
            if r == 1:
                _both(g, ch, vict, "The water churns violently!")
            elif r == 2:
                _both(g, ch, vict, "Large bubbles rise from the movement!")
            else:
                _both(
                    g,
                    ch,
                    vict,
                    "The water collapses in on the hole created!",
                    "The water collapses in on the hole create!",
                )
        if room_sect(g, vict.in_room) in (SECT_WATER_SWIM, SECT_WATER_NOSWIM):
            _both(g, ch, vict, _WATER_SURFACE[rand_number(g, 1, 3) - 1])
        if room_sect(g, ch.in_room) == SECT_INSIDE:
            impact_sound(g, ch, "@wA loud roar is heard nearby!@n\r\n")
            r = rand_number(g, 1, 8)
            if r <= 6:
                _both(g, ch, vict, _SCENERY_INSIDE[r - 1])
        if room_get_dmg(g, ch.in_room) <= 95:
            room_set_dmg(g, ch.in_room, room_get_dmg(g, ch.in_room) + 5)
        if (zone := find_zone_by_thing(g, ch.in_room)) is not None:
            send_to_zone(g, "An explosion shakes the entire area!\r\n", zone)
    if type_ == 1:
        if rand_number(g, 1, 3) != 2:
            act(
                g,
                "@RIt turns around at the last second and begins to pursue @r$N@R!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@RIt turns around at the last second and begins to pursue YOU!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@RIt turns around at the last second and begins to pursue @r$N@R!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )

            obj = read_object(g, obj_vnum(80))  # (every skill's is 80)
            if obj is None:  # a builder deleted it
                return
            obj_to_room(g, obj, ch.in_room)

            obj_set_target(obj, vict)
            obj.kicharge = damtype(g, ch, type2, skill, 0.2)
            obj.kitype = skill2
            obj_set_user(obj, ch)
        else:
            act(g, "@RIt fails to follow after @r$N@R!@n", True, ch, None, vict, act_target(act_to.actor))
            act(g, "@RIt fails to follow after YOU!@n", True, ch, None, vict, act_target(act_to.vict))
            act(g, "@RIt fails to follow after @r$N@R!@n", True, ch, None, vict, act_target(act_to.notvict))
    if type_ == 2 and (skill2 != 481 or char_is_frieza(ch)):
        if skill2 == 481:
            chance = rand_number(g, 25, 50)
            prob = axion_dice(g, 0)
            if char_get_skill(ch, SKILL_KIENZAN) >= 100:
                chance = int(chance + chance * 0.8)
            elif char_get_skill(ch, SKILL_KIENZAN) >= 60:
                chance = int(chance + chance * 0.5)
            elif char_get_skill(ch, SKILL_KIENZAN) >= 40:
                chance = int(chance + chance * 0.25)
            if chance < prob:
                return
        act(g, "@RYou turn it around and send it back after @r$N@R!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@W$n @Rturns it around and sends it back after YOU!@n", True, ch, None, vict, act_target(act_to.vict))
        act(
            g,
            "@W$n @Rturns it around and sends it back after @r$N@R!@n",
            True,
            ch,
            None,
            vict,
            act_target(act_to.notvict),
        )

        obj = read_object(g, obj_vnum(84) if skill2 == 481 else obj_vnum(81))
        if obj is None:  # a builder deleted it
            return
        obj_to_room(g, obj, ch.in_room)

        obj_set_target(obj, vict)
        obj.kicharge = damtype(g, ch, type2, skill, 0.3)
        obj.kitype = skill2
        obj_set_user(obj, ch)


# The damtype helpers take the damage and give it back changed (the C++ changes it through a pointer)


def _damtype_unarmed_infuse(ch: char_data, dam: int) -> int:
    if char_aff_flagged(ch, aff_flag.infuse):
        half = cdiv(char_get_skill(ch, SKILL_INFUSE), 2)
        dam += cdiv(dam, 100) * half
        if char_is_jinto(ch):
            style = char_get_skills_base(ch, SKILL_STYLE)
            if style >= 100:
                dam = int(dam + ((dam * 0.01) * half) * 0.5)
            elif style >= 60:
                dam = int(dam + ((dam * 0.01) * half) * 0.25)
            elif style >= 40:
                dam = int(dam + ((dam * 0.01) * half) * 0.05)
    return dam


def _damtype_unarmed_hasshuken(ch: char_data, dam: int) -> int:
    if char_aff_flagged(ch, aff_flag.hass):
        dam *= 2
        if char_is_krane(ch):
            skill = char_get_skill(ch, SKILL_HASSHUKEN)
            if skill >= 100:
                dam = int(dam + dam * 0.3)
            elif skill >= 60:
                dam = int(dam + dam * 0.2)
            elif skill >= 40:
                dam = int(dam + dam * 0.1)
    return dam


def _damtype_unarmed_hasshuken_or_infuse(ch: char_data, dam: int) -> int:
    if char_aff_flagged(ch, aff_flag.hass):
        return _damtype_unarmed_hasshuken(ch, dam)
    return _damtype_unarmed_infuse(ch, dam)


def _damtype_unarmed_preference(ch: char_data, dam: int) -> int:
    if char_get_preference(ch) == PREFERENCE_THROWING:
        dam = int(dam - dam * 0.15)
    elif char_get_preference(ch) == PREFERENCE_H2H:
        dam = int(dam + dam * 0.20)
    return dam


def _damtype_focus(ch: char_data, dam: int, focus: int, divby: int) -> int:
    if focus > 0:
        dam += focus * cdiv(dam, divby)
    return dam


def _damtype_unarmed(ch: char_data, skill: int, dam: int) -> int:
    # General Arlian bonus.
    if char_is_arlian(ch):
        dam = int(dam + dam * 0.2)

    # Sixteen's Iron Hand Bonus.
    if char_is_andsix(ch) and char_get_skills_base(ch, SKILL_STYLE) >= 75:
        dam = int(dam + dam * 0.1)

    # Brawler bonus
    if char_get_bonuses(ch, BONUS_BRAWLER) > 0:
        dam = int(dam + dam * 0.2)

    if skill == 0:  # Punch.
        dam = _damtype_unarmed_hasshuken_or_infuse(ch, dam)
        # Kame Arts bonus.
        if char_is_roshi(ch) and char_get_skills_base(ch, SKILL_STYLE) >= 75:
            dam = int(dam + dam * 0.2)
    elif skill == 1:  # Kick
        dam = _damtype_unarmed_infuse(ch, dam)
        # Crane Arts
        if char_is_krane(ch) and char_get_skills_base(ch, SKILL_STYLE) >= 75:
            dam = int(dam + dam * 0.2)
    elif skill in (2, 5):  # Elbow, Uppercut
        dam = _damtype_unarmed_hasshuken_or_infuse(ch, dam)
    elif skill in (3, 4, 6, 8, 51, 52):
        dam = _damtype_unarmed_infuse(ch, dam)

    return _damtype_unarmed_preference(ch, dam)


def _damtype_human_grandmaster(ch: char_data, skill: int, dam: int) -> int:
    if char_is_human(ch):
        mult = {101: 1.1, 102: 1.2, 103: 1.3}.get(skill)
        if mult is not None:
            dam = int(dam * mult)
    return dam


def _damtype_race_ki(is_race: bool, dam: int, bon: int) -> int:
    """damtype_human_ki(), _saiyan_ki(), _kai_ki() and _icer_ki(): bon percent more for the race."""
    return dam + cdiv(dam, 100) * bon if is_race else dam


def _damtype_human_ki(ch: char_data, dam: int, bon: int) -> int:
    return _damtype_race_ki(char_is_human(ch), dam, bon)


def _damtype_saiyan_ki(ch: char_data, dam: int, bon: int) -> int:
    return _damtype_race_ki(char_is_saiyan(ch), dam, bon)


def _damtype_kai_ki(ch: char_data, dam: int, bon: int) -> int:
    return _damtype_race_ki(char_is_kai(ch), dam, bon)


def _damtype_icer_ki(ch: char_data, dam: int, bon: int) -> int:
    return _damtype_race_ki(
        char_is_icer(ch) or (char_is_bio(ch) and (char_get_genome(ch, 0) == 4 or char_get_genome(ch, 1) == 4)), dam, bon
    )


# The hand-to-hand attacks' damage ranges, by type: (base, the PL divisor for the low end, for the high end)
_H2H_RANGES = {
    -1: (1, 1200, 1000), 0: (15, 1600, 1300), 1: (40, 1200, 1000), 2: (100, 1300, 1050), 3: (150, 1100, 1000),
    4: (500, 1000, 800), 5: (350, 1100, 900), 6: (8000, 800, 500), 8: (12500, 700, 400), 51: (1000, 700, 550),
    52: (800, 900, 650), 56: (400, 1100, 1000),
}  # fmt: skip

# What each ki attack adds per level of the attacker, by type
_KI_PER_LEVEL = {
    11: 500, 12: 500, 23: 500, 25: 500, 13: 800, 16: 800, 26: 800, 50: 800, 14: 1000, 30: 1000, 44: 1000, 45: 1000,
    43: 1000, 15: 650, 17: 650, 19: 650, 18: 700, 33: 700, 54: 700, 55: 700, 20: 1200, 27: 1200, 29: 1200, 37: 1200,
    21: 900, 39: 900, 47: 900, 48: 900, 49: 900, 22: 600, 24: 600, 28: 1500, 31: 1100, 36: 1100, 32: 1400, 46: 1400,
    34: 1050, 35: 1600, 53: 1600, 38: 1700, 40: 2000, 41: 2000, 42: 550, 57: 1700,
}  # fmt: skip

_PHYSICAL_TYPES = (0, 1, 2, 3, 4, 5, 6, 8, 51, 52, 56)
_FURY_TYPES = (0, 1, 2, 3, 4, 5, 6, 8, 51, 52)
_PUNCHES = (-1, 0, 1, 2, 3, 4, 5, 6, 8)

# The Hell Spiral's bonus, percent, by the highest form the attacker is in
_HELL_SPIRAL_BONUS = (
    (player_flag.trans5, 75), (player_flag.trans4, 50), (player_flag.trans3, 25), (player_flag.trans2, 15), (player_flag.trans1, 5),
)  # fmt: skip


def _damtype_player_ki(
    g: GameWorld, ch: char_data, type_: int, skill: int, percent: float, dam: int, focus: int
) -> int:
    """The second pass of a player's damage, by attack type."""
    if type_ == -1:
        if not char_plr_flagged(ch, player_flag.thandw):
            dam = _damtype_unarmed_hasshuken_or_infuse(ch, dam)

        if char_get_bonuses(ch, BONUS_BRAWLER) > 0:
            dam = int(dam + dam * 0.2)
        if char_get_preference(ch) == PREFERENCE_KI:
            dam = int(dam - dam * 0.20)
        if char_get_preference(ch) == PREFERENCE_WEAPON and ch.charge >= getMaxKI(g, ch) * 0.05:
            dam = int(dam + getMaxKI(g, ch) * 0.05)
            ch.charge = int(ch.charge - getMaxKI(g, ch) * 0.05)
        elif char_get_preference(ch) == PREFERENCE_WEAPON and ch.charge > 0:
            dam += ch.charge
            ch.charge = 0
        if group_bonus(g, ch, 2) == 8:
            dam = int(dam + dam * 0.02)
    elif type_ in (0, 1, 2, 3, 4, 5, 6, 8, 51, 52):
        dam = _damtype_unarmed(ch, type_, dam)
    elif type_ == 56:  # TAILWHIP
        dam = _damtype_unarmed_infuse(ch, dam)
        dam = _damtype_unarmed_preference(ch, dam)
    elif type_ == 7:  # Kiball
        dam = _damtype_focus(ch, dam, focus, 1000)
        dam = _damtype_human_ki(ch, dam, 25)
    elif type_ == 9:  # Kiblast
        dam = _damtype_focus(ch, dam, focus, 500)
        dam = _damtype_human_ki(ch, dam, 25)
    elif type_ in (10, 11, 12):  # Beam/Shog, Tsuihidan, Renzo
        dam = _damtype_focus(ch, dam, focus, 200)
        dam = _damtype_human_ki(ch, dam, 25)
    elif type_ == 13:  # Kamehameha
        if focus > 0:
            dam = int(dam + (dam * 0.005) * focus)
        dam = _damtype_human_grandmaster(ch, skill, dam)
        dam = _damtype_human_ki(ch, dam, 15)
    elif type_ in (14, 15, 16, 17, 18, 19, 20, 21, 24):
        dam = _damtype_focus(ch, dam, focus, 200)
        dam = _damtype_human_ki(ch, dam, 15)
        dam = _damtype_human_grandmaster(ch, skill, dam)
    elif type_ == 23:  # Rogafufuken
        dam += cdiv(dam, 100) * char_get_aff_abils_str(ch)
        dam = _damtype_focus(ch, dam, focus, 200)
        if char_get_bonuses(ch, BONUS_BRAWLER) > 0:
            dam = int(dam + dam * 0.2)
        dam = _damtype_human_grandmaster(ch, skill, dam)
    elif type_ in (25, 26, 27, 28, 30, 31, 54):
        if type_ == 26 and not char_is_npc(ch) and percent > 0.15:  # Tribeam
            hitperc = (percent - 0.15) * 5
            amount = int(getEffMaxPL(g, ch) * hitperc)
            decCurHealth(g, ch, amount, 1)
        if type_ == 27:  # Special Beam Cannon
            dam += cdiv(dam, 100) * char_get_aff_abils_intel(ch)
        dam = _damtype_focus(ch, dam, focus, 200)
        dam = _damtype_saiyan_ki(ch, dam, 20)
        dam = _damtype_human_grandmaster(ch, skill, dam)
    elif type_ in (29, 32, 42, 43, 44, 45, 55):
        dam = _damtype_focus(ch, dam, focus, 200)
        dam = _damtype_human_grandmaster(ch, skill, dam)
    elif type_ == 33:  # Hell Spear Blast
        dam = _damtype_focus(ch, dam, focus, 200)
        dam = _damtype_saiyan_ki(ch, dam, 20)
    elif type_ in (34, 35, 36, 37, 38, 39):
        dam = _damtype_focus(ch, dam, focus, 200)
        dam = _damtype_icer_ki(ch, dam, 20)
        dam = _damtype_human_grandmaster(ch, skill, dam)
    elif type_ in (40, 41):  # Genki Dama, Genocide
        dam = _damtype_focus(ch, dam, focus, 200)
        dam = _damtype_kai_ki(ch, dam, 20)
        dam = _damtype_human_grandmaster(ch, skill, dam)
    elif type_ in (22, 46, 47, 48, 50, 57):
        dam = _damtype_focus(ch, dam, focus, 200)
    elif type_ == 49:  # Hell Spiral
        dam = _damtype_focus(ch, dam, focus, 200)
        if not char_is_npc(ch):
            if char_plr_flagged(ch, player_flag.trans6):
                dam += dam
            else:
                for flag, bonus in _HELL_SPIRAL_BONUS:
                    if char_plr_flagged(ch, flag):
                        dam = int(dam + (dam * 0.01) * bonus)
                        break
    elif type_ == 53:  # Star Nova
        dam = _damtype_focus(ch, dam, focus, 200)
        dam = _damtype_human_ki(ch, dam, 15)
    return dam


def damtype(g: GameWorld, ch: char_data, type_: int, skill: int, percent: float) -> int:
    """Damage for player and NPC attacks"""
    dam = 0
    focus = 0

    # Player damages based on attack
    if not char_is_npc(ch):
        if char_get_skill(ch, SKILL_FOCUS):
            focus = char_get_skill(ch, SKILL_FOCUS)
        if type_ != -2:
            ch.lastattack = type_
        else:
            type_ = 0

        cou1 = cou2 = 0
        h2h = _H2H_RANGES.get(type_)
        if h2h is not None:
            base, low_div, high_div = h2h
            cou1 = base + cdiv(skill, 4) * (cdiv(getCurPL(g, ch), low_div) + char_get_aff_abils_str(ch))
            cou2 = base + cdiv(skill, 4) * (cdiv(getCurPL(g, ch), high_div) + char_get_aff_abils_str(ch))

        ki = False
        # Set initial damage value.
        if type_ in (-1, 0, 1, 2, 3, 4, 5, 6, 8):
            dam = large_rand(g, cou1, cou2)
            dam = int(dam + char_get_aff_abils_str(ch) * (dam * 0.005))
        elif type_ in (51, 52, 56):
            dam = large_rand(g, cou1, cou2)
            dam += char_get_level(ch) * 100
            dam = int(dam + char_get_aff_abils_str(ch) * (dam * 0.005))
        else:  # all ki abilities.
            dam = int(getMaxKI(g, ch) * percent)
            ki = True

        # ki type move pre-processing
        per_level = _KI_PER_LEVEL.get(type_)
        if per_level is not None:
            dam += char_get_level(ch) * per_level

        if ki:
            dam = int(dam * 1.25)

        dam = _damtype_player_ki(g, ch, type_, skill, percent, dam, focus)
    else:
        dam = int((getCurPL(g, ch) * 0.05) + (getEffMaxPL(g, ch) * 0.025))
        dam = int(dam + (dam * 0.005) * char_get_aff_abils_str(ch))
        if char_get_level(ch) >= 120:
            dam = int(dam * 0.25)
        elif char_get_level(ch) >= 110:
            dam = int(dam * 0.45)
        elif char_get_level(ch) >= 100:
            dam = int(dam * 0.75)

    if char_is_npc(ch):
        if type_ in _PHYSICAL_TYPES:
            dam = int(dam + char_get_aff_abils_str(ch) * (dam * 0.005))
        else:
            dam = int(dam + char_get_aff_abils_intel(ch) * (dam * 0.005))

        mob_hit = getCurPL(g, ch)
        max_hit = getEffMaxPL(g, ch)
        mobperc = cdiv(int64(mob_hit * 100), max_hit)
        if 90 <= mobperc < 98:
            dam = int(dam * 0.95)
        elif 80 <= mobperc < 90:
            dam = int(dam * 0.90)
        elif 70 <= mobperc < 80:
            dam = int(dam * 0.85)
        elif 50 <= mobperc < 70:
            dam = int(dam * 0.80)
        elif 30 <= mobperc < 50:
            dam = int(dam * 0.70)
        elif mobperc <= 29:
            dam = int(dam * 0.60)

        if ch.chclass != CLASS_NPC_COMMONER:
            dam = int(dam + dam * 0.3)

    if ch.kaioken > 0:
        dam += cdiv(dam, 200) * ch.kaioken

    # Start of Fury Mode for halfbreeds
    if char_plr_flagged(ch, player_flag.fury) and type_ in _FURY_TYPES:
        dam = int(dam * 1.5)
        act(g, "Your rage magnifies your attack power!", True, ch, None, None, act_target(act_to.actor))
        act(
            g,
            "Swirling energy flows around $n as $e releases $s rage in the attack!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        if rand_number(g, 1, 10) >= 7:
            send_to_char(g, ch, "You feel less angry.\r\n")
            char_plr_set(ch, player_flag.fury, False)
    elif char_plr_flagged(ch, player_flag.fury):
        dam *= 2
        act(g, "Your rage magnifies your attack power!", True, ch, None, None, act_target(act_to.actor))
        act(
            g,
            "Swirling energy flows around $n as $e releases $s rage in the attack!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_plr_set(ch, player_flag.fury, False)
    # End of Fury Mode for halfbreeds

    if type_ in _PUNCHES:
        if not char_is_npc(ch):
            dam = int(dam - dam * 0.08)
        if not char_is_npc(ch) and dam > getEffMaxPL(g, ch) * 0.1:
            dam = int(dam * 0.6)
    else:
        dam = int(dam + (dam * 0.005) * char_get_aff_abils_intel(ch))
        if char_get_preference(ch) == PREFERENCE_WEAPON:
            dam = int(dam - dam * 0.25)
        elif char_get_preference(ch) == PREFERENCE_THROWING:
            dam = int(dam - dam * 0.15)

    return int64(dam)


def hurt(
    g: GameWorld,
    limb: int,
    chance: int,
    ch: char_data,
    vict: char_data | None,
    obj: obj_data | None,
    dmg: int,
    type_: int,
) -> None:
    index = 0
    maindmg = dmg
    beforered = dmg
    dead = False
    if type_ <= 0:
        if char_is_saiyan(ch) and char_plr_flagged(ch, player_flag.stail):
            dmg = int(dmg + dmg * 0.15)
        if char_is_namek(ch) and not char_get_equipment(ch, WEAR_HEAD):
            dmg = int(dmg + dmg * 0.25)
        if group_bonus(g, ch, 2) == 4:
            dmg = int(dmg + dmg * 0.1)
        elif group_bonus(g, ch, 2) == 12:
            dmg = int(dmg - dmg * 0.1)
    else:
        dmg = int(dmg * 0.6)
        if group_bonus(g, ch, 2) == 9:
            dmg = int(dmg - dmg * 0.1)
        if char_aff_flagged(ch, aff_flag.potent):
            dmg = int(dmg + dmg * 0.3)
            send_to_room(
                g,
                char_get_in_room(ch),
                "@wThere is a bright flash of @Yyellow@w light in the wake of the attack!@n\r\n",
            )
    if char_aff_flagged(ch, aff_flag.infuse) and not char_aff_flagged(ch, aff_flag.hass) and type_ <= 0:
        infuse_cost = getPercentOfMaxKI(g, ch, 0.005)
        if dmg > 0:
            if getCurKI(g, ch) - infuse_cost:
                decCurKI(g, ch, infuse_cost, 0)
                send_to_room(g, char_get_in_room(ch), "@CA swirl of ki explodes from the attack!@n\r\n")
            else:
                act(
                    g,
                    "@wYou can no longer infuse ki into your attacks!@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@c$n@w can no longer infuse ki into $s attacks!@n",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
                char_aff_set(ch, aff_flag.infuse, False)
    if vict:
        if char_get_in_room(vict) == room_vnum(17875):
            return
        reveal_hiding(g, vict, 0)
        if char_aff_flagged(vict, aff_flag.paralyze):
            send_to_char(g, ch, "They are a statue and can't be harmed\r\n")
            return
        if char_get_kaioken(ch) > 0:
            dmg += cdiv(dmg, 100) * (char_get_kaioken(ch) * 2)
        if char_is_mutant(vict) and (char_get_genome(vict, 0) == 8 or char_get_genome(vict, 1) == 8) and type_ == 0:
            drain = int(dmg * 0.1)
            dmg -= drain
            decCurST(g, ch, drain, 1)
            act(g, "@Y$N's rubbery body makes hitting it tiring!@n", True, ch, None, vict, act_target(act_to.actor))
            act(
                g,
                "@Y$n's stamina is sapped a bit by hitting your rubbery body!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
        if not char_is_npc(ch):
            if char_plr_flagged(ch, player_flag.oozaru):
                dmg = int(dmg + dmg * 0.30)
        if not char_is_npc(vict):
            if char_plr_flagged(vict, player_flag.oozaru):
                dmg = int(dmg - dmg * 0.30)
        if type_ > -1:
            if (
                char_get_lastattack(ch) != 11
                and char_get_lastattack(ch) != 39
                and char_get_lastattack(ch) != 500
                and char_get_lastattack(ch) < 1000
            ):
                if _handle_combo(g, ch, vict) > 0:
                    if beforered <= 1:
                        char_set_combo(ch, -1)
                        char_set_combhits(ch, 0)
                        send_to_char(g, ch, "@RYou have cut your combo short because you missed your last hit!@n\r\n")
                    elif char_get_combhits(ch) < _physical_mastery(ch):
                        dmg += _combo_damage(ch, dmg, 0)
                        if (
                            char_get_combhits(ch) == 10 or char_get_combhits(ch) == 20 or char_get_combhits(ch) == 30
                        ) and (
                            level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) > 0 or char_get_level(ch) == 100
                        ):
                            gain = char_get_level(ch) * 1000
                            if char_get_skill(ch, SKILL_STYLE) >= 100:
                                gain += gain * 2
                            elif char_get_skill(ch, SKILL_STYLE) >= 80:
                                gain = int(gain + gain * 0.4)
                            elif char_get_skill(ch, SKILL_STYLE) >= 60:
                                gain = int(gain + gain * 0.3)
                            elif char_get_skill(ch, SKILL_STYLE) >= 40:
                                gain = int(gain + gain * 0.2)
                            elif char_get_skill(ch, SKILL_STYLE) >= 20:
                                gain = int(gain + gain * 0.1)
                            gain_exp(g, ch, gain)
                            send_to_char(g, ch, "@D[@mExp@W: @G{}@D]@n\r\n", add_commas(gain))
                    else:
                        dmg += _combo_damage(ch, dmg, 1)
                        if (
                            char_get_combhits(ch) == 10 or char_get_combhits(ch) == 20 or char_get_combhits(ch) == 30
                        ) and (
                            level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) > 0 or char_get_level(ch) == 100
                        ):
                            gain = char_get_level(ch) * 1000
                            if char_get_skill(ch, SKILL_STYLE) >= 100:
                                gain += gain * 2
                            elif char_get_skill(ch, SKILL_STYLE) >= 80:
                                gain = int(gain + gain * 0.4)
                            elif char_get_skill(ch, SKILL_STYLE) >= 60:
                                gain = int(gain + gain * 0.3)
                            elif char_get_skill(ch, SKILL_STYLE) >= 40:
                                gain = int(gain + gain * 0.2)
                            elif char_get_skill(ch, SKILL_STYLE) >= 20:
                                gain = int(gain + gain * 0.1)
                            gain_exp(g, ch, gain)
                            send_to_char(g, ch, "@D[@mExp@W: @G{}@D]@n\r\n", add_commas(gain))
                        char_set_combo(ch, -1)
                        char_set_combhits(ch, 0)
            elif char_get_combhits(ch) > 0 and char_get_lastattack(ch) < 1000:
                send_to_char(g, ch, "@RYou have cut your combo short because you used the wrong attack!@n\r\n")
                char_set_combo(ch, -1)
                char_set_combhits(ch, 0)
        if char_get_lastattack(ch) >= 1000:
            char_set_lastattack(ch, char_get_lastattack(ch) - (1000))
        if char_get_preference(vict) == PREFERENCE_KI and char_get_charge(vict) > 0:
            dmg = int(dmg - dmg * 0.08)
        if char_aff_flagged(vict, aff_flag.sanctuary):
            if char_get_skill(vict, SKILL_AQUA_BARRIER):
                if not room_sunken(g, char_get_in_room(ch)):
                    dmg = int(dmg * 0.85)
                else:
                    dmg = int(dmg * 0.75)
            if char_get_barrier(vict) - dmg > 0:
                act(g, "@c$N's@C barrier absorbs the damage!@n", True, ch, None, vict, act_target(act_to.actor))
                barr = str_format("@CYour barrier absorbs the damage! @D[@B{}@D]@n", add_commas(dmg))
                act(g, barr, True, ch, None, vict, act_target(act_to.vict))
                act(g, "@c$N's@C barrier absorbs the damage!@n", True, ch, None, vict, act_target(act_to.notvict))
                char_set_barrier(vict, char_get_barrier(vict) - (dmg))
                dmg = 0
            elif char_get_barrier(vict) - dmg <= 0:
                dmg -= char_get_barrier(vict)
                char_set_barrier(vict, 0)
                act(g, "@c$N's@C barrier bursts!@n", True, ch, None, vict, act_target(act_to.actor))
                act(g, "@CYour barrier bursts!@n", True, ch, None, vict, act_target(act_to.vict))
                act(g, "@c$N's@C barrier bursts!@n", True, ch, None, vict, act_target(act_to.notvict))
                char_aff_set(vict, aff_flag.sanctuary, False)
        if char_aff_flagged(vict, aff_flag.fireshield) and rand_number(g, 1, 200) < char_get_skill(
            vict, SKILL_FIRESHIELD
        ):
            act(g, "@c$N's@C fireshield repels the damage!@n", True, ch, None, vict, act_target(act_to.actor))
            act(g, "@CYour fireshield repels the damage!@n", True, ch, None, vict, act_target(act_to.vict))
            act(g, "@c$N's@C fireshield repels the damage!@n", True, ch, None, vict, act_target(act_to.notvict))
            if rand_number(g, 1, 3) == 3:
                act(g, "@c$N's@C fireshield disappears...@n", True, ch, None, vict, act_target(act_to.actor))
                act(g, "@CYour fireshield disappears...@n", True, ch, None, vict, act_target(act_to.vict))
                act(g, "@c$N's@C fireshield disappears...@n", True, ch, None, vict, act_target(act_to.notvict))
                char_aff_set(vict, aff_flag.fireshield, False)
            dmg = 0
        conlimit = 2000000000
        if type_ == 0:
            vpl = getEffMaxPL(g, vict)
            vcon = char_get_aff_abils_con(vict)
            if vpl < conlimit:
                index += cdiv(vpl, 1500) * cdiv(vcon, 2)
            elif vpl < conlimit * 2:
                index += cdiv(vpl, 2500) * cdiv(vcon, 2)
            elif vpl < conlimit * 3:
                index += cdiv(vpl, 3500) * cdiv(vcon, 2)
            elif vpl < conlimit * 5:
                index += cdiv(vpl, 6000) * cdiv(vcon, 2)
            elif vpl < conlimit * 10:
                index += cdiv(vpl, 8500) * cdiv(vcon, 2)
            elif vpl < conlimit * 15:
                index += cdiv(vpl, 10000) * cdiv(vcon, 2)
            elif vpl < conlimit * 20:
                index += cdiv(vpl, 12500) * cdiv(vcon, 2)
            elif vpl < conlimit * 25:
                index += cdiv(vpl, 16000) * cdiv(vcon, 2)
            elif vpl < conlimit * 30:
                index += cdiv(vpl, 22000) * cdiv(vcon, 2)
            elif vpl > conlimit * 30:
                index += cdiv(vpl, 25000) * cdiv(vcon, 2)
        if (char_is_npc(vict) and char_get_level(vict) > 0) or (char_is_npc(vict) and char_get_level(vict) < 40):
            index = cdiv(index, 3)
        index += _armor_calc(vict, dmg, type_)
        if char_aff_flagged(vict, aff_flag.stoneskin):
            if char_get_level(vict) < 20:
                index += char_get_level(vict) * 250
            elif char_get_level(vict) < 30:
                index += char_get_level(vict) * 500
            elif char_get_level(vict) < 50:
                index += char_get_level(vict) * 1000
            elif char_get_level(vict) < 60:
                index += char_get_level(vict) * 2000
            elif char_get_level(vict) < 70:
                index += char_get_level(vict) * 5000
            elif char_get_level(vict) < 90:
                index += char_get_level(vict) * 10000
            elif char_get_level(vict) <= 100:
                index += char_get_level(vict) * 25000
        if char_aff_flagged(vict, aff_flag.shell):
            dmg = int(dmg * 0.75)
        if is_affected(vict, aff_flag.wither):
            dmg = int(dmg + (dmg * 0.01) * 20)
        if not char_is_npc(vict) and char_get_conditions(g, vict, DRUNK) > 4:
            dmg = int(dmg - (dmg * 0.001) * char_get_conditions(g, vict, DRUNK))
        if char_aff_flagged(vict, aff_flag.earmor):
            dmg = int(dmg - dmg * 0.1)
        if type_ > 0:
            _advanced_energy(g, vict, dmg)
            dmg = int(dmg - (dmg * 0.0005) * char_get_aff_abils_wis(vict))
        if char_get_bonuses(vict, BONUS_LEECH):
            if type_ > 0:
                dmg = int(dmg - dmg * (cdiv(char_get_level(vict), 5) * 0.02))
        if char_get_bonuses(vict, BONUS_FIREPROOF):
            if type_ > 0:
                dmg = int(dmg - dmg * 0.1)
        if char_get_bonuses(vict, BONUS_THICKSKIN):
            if type_ <= 0:
                dmg = int(dmg - dmg * 0.20)
            else:
                dmg = int(dmg - dmg * 0.10)
        elif char_get_bonuses(vict, BONUS_THINSKIN):
            if type_ <= 0:
                dmg = int(dmg + dmg * 0.20)
            else:
                dmg = int(dmg + dmg * 0.10)
        if char_plr_flagged(vict, player_flag.fury):
            dmg = int(dmg - dmg * 0.1)
        if char_is_mutant(vict):
            if type_ <= 0:
                dmg = int(dmg - dmg * 0.3)
            else:
                dmg = int(dmg - dmg * 0.25)
        if char_is_majin(vict):
            if type_ <= 0:
                dmg = int(dmg - dmg * 0.5)
        if char_is_kai(vict):
            dmg = int(dmg + dmg * 0.15)
        if char_get_grappling(g, ch) == vict and char_get_grap(ch) == 3:
            dmg += cdiv(dmg, 100) * 20
        if not char_is_npc(vict) and char_get_skill(vict, SKILL_ARMOR):
            nanite = char_get_skill(vict, SKILL_ARMOR)
            perc = rand_number(g, 1, 220)
            if char_plr_flagged(vict, player_flag.sensem):
                perc = rand_number(g, 1, 176)
            if nanite >= perc:
                if char_plr_flagged(vict, player_flag.trans6):
                    act(
                        g,
                        "@WYour @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block MOST of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@W$n's @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block MOST of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = int(dmg - (dmg * 0.01) * 50)
                elif char_plr_flagged(vict, player_flag.trans5):
                    act(
                        g,
                        "@WYour @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block some of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@W$n's @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block some of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = int(dmg - (dmg * 0.01) * 40)
                elif char_plr_flagged(vict, player_flag.trans4):
                    act(
                        g,
                        "@WYour @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block a lot of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@W$n's @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block a lot of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = int(dmg - (dmg * 0.01) * 30)
                elif char_plr_flagged(vict, player_flag.trans3):
                    act(
                        g,
                        "@WYour @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block a good deal of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@W$n's @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block a good deal of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = int(dmg - (dmg * 0.01) * 25)
                elif char_plr_flagged(vict, player_flag.trans2):
                    act(
                        g,
                        "@WYour @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block some of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@W$n's @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block some of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = int(dmg - (dmg * 0.01) * 20)
                elif char_plr_flagged(vict, player_flag.trans1):
                    act(
                        g,
                        "@WYour @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block a bit of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@W$n's @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block a bit of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = int(dmg - (dmg * 0.01) * 10)
                else:
                    act(
                        g,
                        "@WYour @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block a tiny bit of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@W$n's @gn@Ga@Wn@wite @Da@Wr@wm@Do@wr@W reacts in time to block a tiny bit of the damage!@n",
                        True,
                        vict,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    dmg = int(dmg - (dmg * 0.01) * 5)
        if (
            not char_aff_flagged(vict, aff_flag.knocked)
            and (char_get_position(vict) == POS_SITTING or char_get_position(vict) == POS_RESTING)
            and char_get_skill(vict, SKILL_ROLL) > axion_dice(g, 0)
        ):
            rollcost = cdiv(getMaxHealth(g, vict), 300) * cdiv(char_get_aff_abils_str(ch), 2)
            if (getCurST(g, vict)) >= rollcost:
                act(
                    g,
                    "@GYou roll to your feet in an agile fashion!@n",
                    True,
                    vict,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(g, "@G$n rolls to $s feet in an agile fashion!@n", True, vict, None, None, act_target(act_to.room))
                _do("do_stand", g, vict, "")
                decCurST(g, vict, rollcost, 0)
        if char_is_npc(vict):
            hitprcnt_mtrigger(g, vict)
        if (
            char_is_humanoid(vict)
            and not char_is_npc(ch)
            and char_is_npc(vict)
            and (not is_sparring(ch) or not is_sparring(vict))
        ):
            remember(g, vict, ch)
        if char_is_npc(vict) and getCurPL(g, vict) > cdiv(getEffMaxPL(g, vict), 4):
            char_set_lasthit(vict, char_get_idnum(ch))
        if char_aff_flagged(vict, aff_flag.sleep) and rand_number(g, 1, 2) == 2:
            affect_from_char(g, vict, SPELL_SLEEP)
            act(g, "@c$N@W seems to be more aware now.@n", True, ch, None, vict, act_target(act_to.actor))
            act(g, "@WYou are no longer so sleepy.@n", True, ch, None, vict, act_target(act_to.vict))
            act(g, "@c$N@W seems to be more aware now.@n", True, ch, None, vict, act_target(act_to.notvict))
        if char_aff_flagged(vict, aff_flag.knocked) and rand_number(g, 1, 12) >= 11:
            cureStatusKnockedOut(g, vict, True)
            if char_is_npc(vict) and rand_number(g, 1, 20) >= 12:
                act(g, "@W$n@W stands up.@n", False, vict, None, None, act_target(act_to.room))
                char_set_position(vict, POS_STANDING)
        if char_is_npc(ch):
            if char_get_level(ch) > 10:
                if dmg - index > 0:
                    dmg -= index
                elif dmg - index <= 0 and dmg >= 1:
                    dmg = 1
            elif char_get_level(ch) <= 10:
                dmg = int(dmg * 0.8)
        if not char_is_npc(ch):
            if dmg >= 1:
                if (dmg + (dmg * 0.5)) - index <= 0:
                    dmg = 1
                elif (dmg + (dmg * 0.4)) - index <= 0:
                    dmg = int(dmg * 0.04)
                elif (dmg + (dmg * 0.3)) - index <= 0:
                    dmg = int(dmg * 0.08)
                elif (dmg + (dmg * 0.2)) - index <= 0:
                    dmg = int(dmg * 0.12)
                elif (dmg + (dmg * 0.1)) - index <= 0:
                    dmg = int(dmg * 0.16)
                elif dmg - index <= 0:
                    dmg = int(dmg * 0.2)
                elif dmg - index > dmg * 0.25:
                    dmg -= index
                else:
                    dmg = int(dmg * 0.25)
        if dmg < 1:
            dmg = 0
        if dmg >= 50 and chance > 0:
            _hurt_limb(g, ch, vict, chance, limb, dmg)
        if (char_is_npc(vict) and dmg > getMaxHealth(g, vict) * 0.7 and char_get_bonuses(ch, BONUS_SADISTIC) > 0) or (
            char_is_npc(vict)
            and dmg > getCurHealth(g, vict)
            and isFullHealth(vict)
            and char_get_bonuses(ch, BONUS_SADISTIC) > 0
        ):
            char_set_exp(vict, cdiv(char_get_exp(vict), 2))
        if char_get_carrying(g, vict) and dmg > ((getEffMaxPL(g, vict)) * 0.01) and rand_number(g, 1, 10) >= 8:
            carry_drop(g, vict, 2)
        if (
            char_get_position(vict) == POS_SITTING
            and char_is_npc(vict)
            and getCurHealth(g, vict) >= (getEffMaxPL(g, vict)) * 0.98
        ):
            _do("do_stand", g, vict, "")
        suppresso = False
        if is_sparring(ch) and is_sparring(vict) and (char_get_suppressed(vict) + getCurHealth(g, vict)) - dmg <= 0:
            if not char_is_npc(vict):
                act(
                    g,
                    "@c$N@w falls down unconscious, and you stop sparring with $M.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@C$n@w stops sparring with you as you fall unconscious.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@c$N@w falls down unconscious, and @C$n@w stops sparring with $M.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                setCurHealth(vict, 1)
                if char_get_suppressed(vict) > 0:
                    char_set_suppressed(vict, 0)
                    char_set_suppression(vict, 0)
                if char_get_fighting(g, vict):
                    stop_fighting(g, vict)
                if char_get_fighting(g, ch):
                    stop_fighting(g, ch)
                char_set_position(vict, POS_SLEEPING)
                if not char_is_npc(ch):
                    char_aff_set(vict, aff_flag.knocked, True)
            else:
                act(
                    g,
                    "@c$N@w admits defeat to you, stops sparring, and stumbles away.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@c$N@w admits defeat to $n, stops sparring, and stumbles away.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                solo_gain(g, ch, vict)
                founded = False
                for rew in char_inventory(g, vict):
                    if rew:
                        obj_from_char(g, rew)
                        obj_to_room(g, rew, char_get_in_room(vict))
                        founded = True
                if founded:
                    act(
                        g,
                        "@c$N@w leaves a reward behind out of respect.@n",
                        True,
                        ch,
                        None,
                        vict,
                        act_target(act_to.actor),
                    )
                setCurHealth(vict, 0)
                extract_char(g, vict)
                return
        elif is_sparring(ch) and (char_get_suppressed(vict) + getCurPL(g, vict)) - dmg <= 0:
            act(
                g,
                "@c$N@w falls down unconscious, and you spare $S life.@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(g, "@C$n@w spares your life as you fall unconscious.@n", True, ch, None, vict, act_target(act_to.vict))
            act(
                g,
                "@c$N@w falls down unconscious, and @C$n@w spares $S life.@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            setCurHealth(vict, 1)
            if char_get_fighting(g, vict):
                stop_fighting(g, vict)
            if char_get_fighting(g, ch):
                stop_fighting(g, ch)
            char_set_position(vict, POS_SLEEPING)
            if not char_is_npc(ch):
                char_aff_set(vict, aff_flag.knocked, True)
        elif is_sparring(ch) and not is_sparring(vict) and char_is_npc(ch):
            act(g, "@w$n@w stops sparring!@n", True, ch, None, vict, act_target(act_to.room))
            char_mob_set(ch, mob_flag.spar, False)
        elif not is_sparring(ch) and is_sparring(vict) and char_is_npc(vict):
            act(g, "@w$n@w stops sparring!@n", True, ch, None, vict, act_target(act_to.room))
            char_mob_set(vict, mob_flag.spar, False)
        if char_get_suppressed(vict) > 0 and char_get_suppression(vict) > 0:
            if char_get_suppressed(vict) > dmg:
                char_set_suppressed(vict, char_get_suppressed(vict) - (dmg))
                suppresso = True
            elif char_get_suppressed(vict) <= dmg:
                send_to_char(g, vict, "@GYou no longer have any reserve powerlevel suppressed.@n\r\n")
                dmg -= char_get_suppressed(vict)
                char_set_suppressed(vict, 0)
                char_set_suppression(vict, 0)
        if char_plr_flagged(vict, player_flag.immortal) and not is_sparring(ch) and getCurHealth(g, vict) - dmg <= 0:
            if char_in_arena(g, vict):
                send_to_all(
                    g,
                    str_format(
                        "@R{}@r manages to defeat @R{}@r in the Arena!@n\r\n", char_get_name(ch), char_get_name(vict)
                    ),
                )
                char_from_room(g, ch)
                char_to_room(g, ch, room_vnum(17875))
                look_at_room(g, char_get_in_room(ch), ch, 0)
                char_from_room(g, vict)
                char_to_room(g, vict, room_vnum(17875))
                setCurHealth(vict, 1)
                look_at_room(g, char_get_in_room(vict), vict, 0)
                if char_get_fighting(g, vict):
                    stop_fighting(g, vict)
                if char_get_fighting(g, ch):
                    stop_fighting(g, ch)
                return
            act(
                g,
                "@c$N@w disappears right before dying. $N appears to be immortal.@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@CYou disappear right before death, having been saved by your immortality.@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@c$N@w disappears right before dying. $N appears to be immortal.@n.",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            decCurHealthPercent(g, vict, 1, 1)
            decCurSTPercent(g, vict, 1, 1)
            decCurKIPercent(g, vict, 1, 1)
            if char_get_fighting(g, vict):
                stop_fighting(g, vict)
            if char_get_fighting(g, ch):
                stop_fighting(g, ch)
            char_set_position(vict, POS_SITTING)
            char_from_room(g, vict)
            char_to_room(g, vict, sensei_start_room(char_get_class(vict)))
            return
        if char_get_grappling(g, vict) and char_get_grappling(g, vict) != ch and type_ == 1:
            act(
                g,
                "@YThe attack hurts YOU as well because you are grappling with $M!@n",
                True,
                vict,
                None,
                char_get_grappling(g, vict),
                act_target(act_to.vict),
            )
            act(
                g,
                "@YThe attack hurts @y$N@Y as well because $n is grappling with $m!@n",
                True,
                vict,
                None,
                char_get_grappling(g, vict),
                act_target(act_to.notvict),
            )
            maindmg = cdiv(maindmg, 2)
            hurt(g, 0, 0, ch, char_get_grappling(g, vict), None, maindmg, 3)
        if char_get_grappled(g, vict) and char_get_grappled(g, vict) != ch and type_ == 1:
            act(
                g,
                "@YThe attack hurts YOU as well because you are being grappled by $M!@n",
                True,
                vict,
                None,
                char_get_grappled(g, vict),
                act_target(act_to.vict),
            )
            act(
                g,
                "@YThe attack hurts @y$N@Y as well because $n is being grappled by $m!@n",
                True,
                vict,
                None,
                char_get_grappled(g, vict),
                act_target(act_to.notvict),
            )
            maindmg = cdiv(maindmg, 2)
            hurt(g, 0, 0, ch, char_get_grappled(g, vict), None, maindmg, 3)
        if not is_sparring(ch) and not char_plr_flagged(vict, player_flag.immortal) and getCurPL(g, vict) - dmg <= 0:
            if getCurPL(g, vict) - dmg <= 0 and not suppresso:
                decCurHealthPercent(g, vict, 1, 0)
                if (
                    not char_is_npc(vict)
                    and char_get_lifeperc(vict) > 0
                    and (getCurLF(g, vict)) - (dmg - getCurPL(g, vict)) >= 0
                ):
                    act(g, "@c$N@w barely clings to life!@n", True, ch, None, vict, act_target(act_to.actor))
                    act(g, "@CYou barely cling to life!@n", True, ch, None, vict, act_target(act_to.vict))
                    act(g, "@c$N@w barely clings to life!@n.", True, ch, None, vict, act_target(act_to.notvict))
                    lifeloss = dmg - getCurPL(g, vict)
                    decCurLF(g, vict, lifeloss, 0)
                    send_to_char(g, vict, "@D[@CLifeforce@D: @R-{}@D]\n", add_commas(lifeloss))
                    if (getCurLF(g, vict)) >= (getMaxLF(g, vict)) * 0.05:
                        send_to_char(g, vict, "@YYou recover a bit thanks to your strong life force.@n\r\n")
                        incCurHealth(g, vict, int(getMaxLF(g, vict) * 0.05), True)
                        decCurLFPercent(g, vict, 0.05, 0)
                    else:
                        incCurHealth(g, vict, char_get_level(vict) * 100, True)
                    return
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, 0)
                if type_ <= 0 and (not char_is_npc(vict) or not char_mob_flagged(vict, mob_flag.dummy)):
                    _handle_death_msg(g, ch, vict, 0)
                elif type_ > 0 and (not char_is_npc(vict) or not char_mob_flagged(vict, mob_flag.dummy)):
                    _handle_death_msg(g, ch, vict, 1)
                else:
                    act(
                        g,
                        "@R$N@w self destructs with a mild explosion!@n",
                        True,
                        ch,
                        None,
                        vict,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@R$N@w self destructs with a mild explosion!@n",
                        True,
                        ch,
                        None,
                        vict,
                        act_target(act_to.room),
                    )
                if dmg > 1:
                    if type_ <= 0 and getCurPL(g, ch) >= getEffMaxPL(g, ch) * 0.5:
                        raise_ = int((getMaxKI(g, ch) * 0.005) + 1)
                        incCurKI(g, ch, raise_, True)
                    send_to_char(g, ch, "@D[@GDamage@W: @R{}@D]@n\r\n", add_commas(dmg))
                    send_to_char(g, vict, "@D[@rDamage@W: @R{}@D]@n\r\n", add_commas(dmg))
                    healhp = int(long_double_times(getEffMaxPL(g, vict), 0.12))
                    if char_aff_flagged(ch, aff_flag.metamorph) and getCurPL(g, ch) <= getEffMaxPL(g, ch):
                        act(
                            g,
                            "@RYour dark aura saps some of @r$N's@R life energy!@n",
                            True,
                            ch,
                            None,
                            vict,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@r$n@R's dark aura saps some of your life energy!@n",
                            True,
                            ch,
                            None,
                            vict,
                            act_target(act_to.vict),
                        )
                        incCurHealth(g, ch, healhp, True)
                    if char_is_mutant(ch) and (char_get_genome(ch, 0) == 10 or char_get_genome(ch, 1) == 10):
                        incCurKI(g, ch, int(dmg * 0.05), True)
                    if not is_sparring(ch) and char_is_npc(vict):
                        if type_ == 0 and rand_number(g, 1, 100) >= 97:
                            send_to_char(
                                g,
                                ch,
                                "@YY@yo@Yu @yg@Ya@yi@Yn@y s@Yo@ym@Ye @yb@Yo@yn@Yu@ys @Ye@yx@Yp@ye@Yr@yi@Ye@yn@Yc@ye@Y!@n\r\n",
                            )
                            gain = int(char_get_exp(vict) * 0.05)
                            gain += 1
                            gain_exp(g, ch, gain)
                        elif type_ != 0 and rand_number(g, 1, 100) >= 93:
                            gain = int(char_get_exp(vict) * 0.05)
                            gain += 1
                            gain_exp(g, ch, gain)
                    if is_affected(vict, aff_flag.echains) and type_ == 0:
                        act(
                            g,
                            "@CEthereal chains burn into existence! They quickly latch onto @RYOUR@C body and begin temporarily hampering $s actions!@n",
                            True,
                            ch,
                            None,
                            vict,
                            act_target(act_to.actor),
                        )
                        act(
                            g,
                            "@CEthereal chains burn into existence! They quickly latch onto @c$n's@C body and begin temporarily hampering $s actions!@n",
                            True,
                            ch,
                            None,
                            vict,
                            act_target(act_to.room),
                        )
                        if char_is_npc(ch):
                            assign_affect(g, vict, aff_flag.echains, 0, -1, 0, 0, 0, 0, 0, -2)
                        else:
                            char_set_wait(ch, PULSE_3SEC)
                elif dmg <= 1:
                    send_to_char(g, ch, "@D[@GDamage@W: @BPitiful...@D]@n\r\n")
                    send_to_char(g, vict, "@D[@rDamage@W: @BPitiful...@D]@n\r\n")
                decCurHealthPercent(g, vict, 1, 0)
                if char_aff_flagged(ch, aff_flag.group):
                    group_gain(g, ch, vict)
                else:
                    solo_gain(g, ch, vict)
                if char_is_demon(ch) and type_ == 1:
                    char_aff_set(vict, aff_flag.ashed, True)
                die(g, vict, ch)
                dead = True
        elif getCurPL(g, vict) - dmg > 0 or suppresso:
            if not suppresso:
                decCurHealth(g, vict, dmg, 0)
            if char_get_fighting(g, ch) is None:
                set_fighting(g, ch, vict)
            if char_get_fighting(g, vict) is None:
                set_fighting(g, vict, ch)
            if dmg > 1 and not suppresso:
                if type_ == 0 and getCurPL(g, ch) >= getEffMaxPL(g, ch) * 0.5:
                    raise_ = int((getMaxKI(g, ch) * 0.005) + 1)
                    incCurKI(g, ch, raise_, True)
                if char_is_mutant(ch) and (char_get_genome(ch, 0) == 10 or char_get_genome(ch, 1) == 10):
                    incCurKI(g, ch, int(dmg * 0.05), True)
                send_to_char(g, ch, "@D[@GDamage@W: @R{}@D]@n", add_commas(dmg))
                send_to_char(g, vict, "@D[@rDamage@W: @R{}@D]@n\r\n", add_commas(dmg))
                if char_get_equipment(ch, WEAR_EYE) and vict and not char_prf_flagged(g, ch, pref_flag.nodec):
                    if (
                        char_is_android(vict)
                        or (
                            obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.bscouter)
                            and getCurPL(g, vict) >= 150000
                        )
                        or (
                            obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.mscouter)
                            and getCurPL(g, vict) >= 5000000
                        )
                        or (
                            obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.ascouter)
                            and getCurPL(g, vict) >= 15000000
                        )
                    ):
                        send_to_char(g, ch, " @D<@YProcessing@D: @c?????????????@D>@n\r\n")
                    else:
                        send_to_char(g, ch, " @D<@YProcessing@D: @c{}@D>@n\r\n", add_commas(getCurPL(g, vict)))
                else:
                    send_to_char(g, ch, "\r\n")
            elif not char_is_npc(ch):
                if dmg <= 1 and not suppresso and not char_prf_flagged(g, ch, pref_flag.nodec):
                    send_to_char(g, ch, "@D[@GDamage@W: @BPitiful...@D]@n")
                    send_to_char(g, vict, "@D[@rDamage@W: @BPitiful...@D]@n\r\n")
                    if char_get_equipment(ch, WEAR_EYE) and vict and not char_prf_flagged(g, ch, pref_flag.nodec):
                        if (
                            char_is_android(vict)
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.bscouter)
                                and getCurPL(g, vict) >= 150000
                            )
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.mscouter)
                                and getCurPL(g, vict) >= 5000000
                            )
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.ascouter)
                                and getCurPL(g, vict) >= 15000000
                            )
                        ):
                            send_to_char(g, ch, " @D<@YProcessing@D: @c?????????????@D>@n\r\n")
                        else:
                            send_to_char(g, ch, " @D<@YProcessing@D: @c{}@D>@n\r\n", add_commas(getCurPL(g, vict)))
                    else:
                        send_to_char(g, ch, "\r\n")
                elif dmg > 1 and suppresso and not char_prf_flagged(g, ch, pref_flag.nodec):
                    send_to_char(g, ch, "@D[@GDamage@W: @R{}@D]@n", add_commas(dmg))
                    send_to_char(g, vict, "@D[@rDamage@W: @R{} @c-Suppression-@D]@n\r\n", add_commas(dmg))
                    send_to_char(g, vict, "@D[Suppression@W: @G{}@D]@n\r\n", add_commas(char_get_suppressed(vict)))
                    if char_get_equipment(ch, WEAR_EYE) and vict and not char_prf_flagged(g, ch, pref_flag.nodec):
                        if (
                            char_is_android(vict)
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.bscouter)
                                and getCurPL(g, vict) >= 150000
                            )
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.mscouter)
                                and getCurPL(g, vict) >= 5000000
                            )
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.ascouter)
                                and getCurPL(g, vict) >= 15000000
                            )
                        ):
                            send_to_char(g, ch, " @D<@YProcessing@D: @c?????????????@D>@n\r\n")
                        else:
                            send_to_char(g, ch, " @D<@YProcessing@D: @c{}@D>@n\r\n", add_commas(getCurPL(g, vict)))
                    else:
                        send_to_char(g, ch, "\r\n")
                elif dmg <= 1 and suppresso and not char_prf_flagged(g, ch, pref_flag.nodec):
                    send_to_char(g, ch, "@D[@GDamage@W: @BPitiful...@D]@n")
                    send_to_char(g, vict, "@D[@rDamage@W: @BPitiful... @c-Suppression-@D]@n\r\n")
                    send_to_char(g, vict, "@D[Suppression@W: @G{}@D]@n\r\n", add_commas(char_get_suppressed(vict)))
                    if char_get_equipment(ch, WEAR_EYE) and vict:
                        if (
                            (char_is_android(vict) and not char_prf_flagged(g, ch, pref_flag.nodec))
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.bscouter)
                                and getCurPL(g, vict) >= 150000
                            )
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.mscouter)
                                and getCurPL(g, vict) >= 5000000
                            )
                            or (
                                obj_extra_flagged(nn(char_get_equipment(ch, WEAR_EYE)), extra_flag.ascouter)
                                and getCurPL(g, vict) >= 15000000
                            )
                        ):
                            send_to_char(g, ch, " @D<@YProcessing@D: @c?????????????@D>@n\r\n")
                        else:
                            send_to_char(g, ch, " @D<@YProcessing@D: @c{}@D>@n\r\n", add_commas(getCurPL(g, vict)))
                    else:
                        send_to_char(g, ch, "\r\n")
        if char_get_skill(ch, SKILL_FOCUS) and type_ == 1:
            improve_skill(g, ch, SKILL_FOCUS, 1)
        if (
            not is_sparring(ch)
            and char_is_halfbreed(vict)
            and char_get_fury(vict) < 100
            and not char_plr_flagged(vict, player_flag.fury)
        ):
            send_to_char(g, vict, "@RYour fury increases a little bit!@n\r\n")
            char_set_fury(vict, char_get_fury(vict) + (1))
        if is_sparring(ch) and is_sparring(vict) and char_get_lastattack(ch) != -1:
            _spar_gain(g, ch, vict, type_, dmg)
        if (
            (char_is_saiyan(ch) or (char_is_bio(ch) and (char_get_genome(ch, 0) == 2 or char_get_genome(ch, 1) == 2)))
            and not char_is_npc(ch)
            and ((is_sparring(ch) and is_sparring(vict)) or (not is_sparring(ch) and not is_sparring(vict)))
        ):
            if char_get_position(ch) != POS_RESTING and char_get_position(vict) != POS_RESTING and dmg > 1:
                _saiyan_gain(g, ch, vict)
        if char_is_arlian(vict) and not dead and not is_sparring(vict) and not is_sparring(ch):
            handle_evolution(g, vict, dmg)
        if dead:
            corp = ""
            if not char_plr_flagged(ch, player_flag.selfd2):
                if not char_is_npc(ch) and (ch != vict) and char_prf_flagged(g, ch, pref_flag.autogold):
                    corp = "all.zenni corpse"
                    _do("do_get", g, ch, corp)
                if not char_is_npc(ch) and (ch != vict) and char_prf_flagged(g, ch, pref_flag.autoloot):
                    corp = "all corpse"
                    _do("do_get", g, ch, corp)
    elif obj:
        _sw28 = obj_get_value(obj, VAL_ALL_MATERIAL)
        if _sw28 == MATERIAL_STEEL:
            dmg = cdiv(dmg, 4)
        elif _sw28 == MATERIAL_MITHRIL:
            dmg = cdiv(dmg, 6)
        elif _sw28 == MATERIAL_IRON:
            dmg = cdiv(dmg, 3)
        elif _sw28 == MATERIAL_STONE:
            dmg = cdiv(dmg, 2)
        elif _sw28 == MATERIAL_DIAMOND:
            dmg = cdiv(dmg, 10)
        if dmg <= 0:
            dmg = 1
        if obj_extra_flagged(obj, extra_flag.unbreakable):
            act(g, "$p@w seems unaffected.@n", True, ch, obj, None, act_target(act_to.actor))
            act(g, "$p@w seems unaffected.@n", True, ch, obj, None, act_target(act_to.room))
        elif obj_get_vnum(g, obj) == obj_vnum(79):
            if obj_get_weight(obj) - dmg > 0:
                if type_ <= 0:
                    if char_aff_flagged(ch, aff_flag.infuse):
                        dmg *= 10
                    act(g, "$p@w cracks some.@n", True, ch, obj, None, act_target(act_to.actor))
                    act(g, "$p@w cracks some.@n", True, ch, obj, None, act_target(act_to.room))
                    obj_set_weight(obj, obj_get_weight(obj) - (dmg))
                    if obj_get_fellow_wall(g, obj):
                        wall = nn(obj_get_fellow_wall(g, obj))
                        obj_set_weight(wall, obj_get_weight(wall) - (dmg))
                        act(
                            g,
                            "$p@w cracks some. A humanoid shadow can be seen moving on the other side.@n",
                            True,
                            None,
                            obj,
                            None,
                            act_target(act_to.room),
                        )
                else:
                    dmg *= 30
                    act(g, "$p@w melts some.@n", True, ch, obj, None, act_target(act_to.actor))
                    act(g, "$p@w melts some.@n", True, ch, obj, None, act_target(act_to.room))
                    obj_set_weight(obj, obj_get_weight(obj) - (dmg))
                    if obj_get_fellow_wall(g, obj):
                        wall = nn(obj_get_fellow_wall(g, obj))
                        obj_set_weight(wall, obj_get_weight(wall) - (dmg))
                        act(g, "$p@w melts some.@n", True, ch, obj, None, act_target(act_to.room))
            else:
                if type_ <= 0:
                    act(
                        g,
                        "$p@w breaks completely apart and then melts away.@n",
                        True,
                        ch,
                        obj,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "$p@w breaks completely apart and then melts away.@n",
                        True,
                        ch,
                        obj,
                        None,
                        act_target(act_to.room),
                    )
                    extract_obj(g, obj)
                else:
                    act(g, "$p@w is blown away into snow and water!@n", True, ch, obj, None, act_target(act_to.actor))
                    act(g, "$p@w is blown away into snow and water!@n", True, ch, obj, None, act_target(act_to.room))
                    extract_obj(g, obj)
        elif obj_get_value(obj, VAL_ALL_HEALTH) - dmg > 0:
            act(g, "$p@w cracks some.@n", True, ch, obj, None, act_target(act_to.actor))
            act(g, "$p@w cracks some.@n", True, ch, obj, None, act_target(act_to.room))
            obj_set_value(obj, VAL_ALL_HEALTH, obj_get_value(obj, VAL_ALL_HEALTH) - (dmg))
        else:
            if type_ <= 0:
                act(g, "$p@w shatters apart!@n", True, ch, obj, None, act_target(act_to.actor))
                act(g, "$p@w shatters apart!@n", True, ch, obj, None, act_target(act_to.room))
                obj_set_value(obj, VAL_ALL_HEALTH, 0)
                obj_extra_set(obj, extra_flag.broken, True)
                if obj_get_type_flag(obj) == ITEM_DRINKCON and obj_get_type_flag(obj) == ITEM_FOUNTAIN:
                    obj_set_value(obj, VAL_DRINKCON_HOWFULL, 0)
            elif type_ != 0:
                act(g, "$p@w is disintegrated!@n", True, ch, obj, None, act_target(act_to.actor))
                act(g, "$p@w is disintegrated!@n", True, ch, obj, None, act_target(act_to.room))
                extract_obj(g, obj)
    else:
        mud_log("Log: Error with hurt.\n")


# How much a fighter's speed takes off their cooldown, by the speed above which it applies
_SPEED_WAITS = (
    (10000000, 9), (5000000, 8), (2500000, 7), (1000000, 6), (500000, 5), (100000, 4), (50000, 3), (25000, 2), (50, 1),
)  # fmt: skip

_PULSE_CDS = (
    PULSE_CD1, PULSE_CD2, PULSE_CD3, PULSE_CD4, PULSE_CD5, PULSE_CD6, PULSE_CD7, PULSE_CD8, PULSE_CD9, PULSE_CD10,
    PULSE_CD11, PULSE_CD12,
)  # fmt: skip


def _cooldown_step(cooldown: int) -> int:
    """1 to 12, by the cooldown in tens (20 and up; 1 below)."""
    return max(1, min(12, cooldown // 10)) if cooldown >= 20 else 1


def handle_cooldown(g: GameWorld, ch: char_data, cooldown: int) -> None:
    """This handles the length of time between attacks and other actions players AND non-players will have to endure.
    Allowing for a more balanced and interesting attack cooldown system. - Iovan 2/25/2011"""
    # Let's clear any cooldown they may accidently have so it doesn't stack. This is only for NPCs as player cooldown
    # is handled through the stock descriptor_list command interpreter. This also initializes cooldown
    if not char_is_npc(ch):
        if char_plr_flagged(ch, player_flag.multihit):
            char_plr_set(ch, player_flag.multihit, False)
            return

    if char_is_npc(ch):
        ch.cooldown = 0

    reveal_hiding(g, ch, 0)
    base = cooldown

    # Ok calculating speed.
    cspd = int(char_get_speedi(g, ch))

    wait_calc = 10 - next((cut for above, cut in _SPEED_WAITS if cspd > above), 0)

    base *= 10

    if base >= 100:
        base = 30
    elif base >= 70:
        base = 20
    elif base >= 30:
        base = 10

    # Alright now let's determine the cooldown based on the wait and cooldown assigned by the attack which called
    # handle_cooldown.
    cooldown *= wait_calc
    cooldown += base
    if not char_is_npc(ch):
        if cooldown <= 0:  # Can't have this.
            cooldown = 10
        ch.wait = _PULSE_CDS[_cooldown_step(cooldown) - 1]
    else:  # We handle NPCs differently.
        ch.cooldown = _cooldown_step(cooldown)


def handle_parry(g: GameWorld, ch: char_data) -> int:
    """This handles whether parry is turned on"""
    if axion_dice(g, 0) <= 4:  # Critical failure
        return 1

    if char_is_npc(ch):
        # Non-humanoids are only rarely capable of parrying against weak players. Never against strong players.
        # Humanoids get progressively better at parry the higher level they are.
        if not char_is_humanoid(ch):
            return rand_number(g, 0, 5)
        return _smart_mob_roll(g, ch, ((110, 90, 105), (100, 85, 95), (80, 70, 85), (40, 50, 70)))

    if char_prf_flagged(g, ch, pref_flag.noparry):
        return -2
    num = char_get_skill(ch, SKILL_PARRY)
    if char_is_mutant(ch) and (char_get_genome(ch, 0) == 3 or char_get_genome(ch, 1) == 3):
        num += 10
    return num + _style_bonus(ch)


def _handle_combo(g: GameWorld, ch: char_data, vict: char_data) -> int:
    success = False
    passed = False
    if char_is_npc(ch):
        return 0
    _sw29 = char_get_lastattack(ch)
    if _sw29 in (0, 1, 2, 3, 4, 5, 6, 8, 51, 52, 56):
        passed = True
    else:
        if char_get_combo(ch) != -1:
            send_to_char(g, ch, "@RYou have cut your combo short with the wrong attack!@n\r\n")
        char_set_combo(ch, -1)
        char_set_combhits(ch, 0)
        passed = False
    if not passed:
        return 0
    if _count_physical(ch) < 3:
        return 0
    chance = 0
    chspeed = int(char_get_speedi(g, ch))
    victspeed = int(char_get_speedi(g, vict))
    # (a speed of 0 makes the C++'s quotient infinite, and its conversion INT64_MIN on x86)
    speedPercentage = int((float(chspeed) / float(victspeed)) * 100.0) if victspeed != 0 else -(2**63)
    if speedPercentage < 1:
        chance = 1
    elif speedPercentage > 100:
        chance = 100
    else:
        chance = speedPercentage
    chance = 100 - chance
    if chance < 1:
        chance = 1
    chance += 25
    if char_get_lastattack(ch) == 0 or char_get_lastattack(ch) == 1:
        chance -= 10
    if char_get_lastattack(ch) == 2 or char_get_lastattack(ch) == 3:
        chance -= 5
    if char_get_combo(ch) <= -1 and rand_number(g, 1, 100) > chance:
        while not success:
            _sw30 = rand_number(g, 1, 24)
            if _sw30 in (1, 2, 3, 4, 5):
                if char_get_skill(ch, SKILL_PUNCH) > 0:
                    send_to_char(g, ch, "@GYou have a chance for a COMBO! Try a@R punch @Gnext!@n\r\n")
                    char_set_combo(ch, 0)
                    success = True
            elif _sw30 in (6, 7, 8, 9, 10):
                if char_get_skill(ch, SKILL_KICK) > 0:
                    send_to_char(g, ch, "@GYou have a chance for a COMBO! Try a@R kick @Gnext!@n\r\n")
                    char_set_combo(ch, 1)
                    success = True
            elif _sw30 in (11, 12, 13, 14):
                if char_get_skill(ch, SKILL_ELBOW) > 0:
                    send_to_char(g, ch, "@GYou have a chance for a COMBO! Try an@R elbow @Gnext!@n\r\n")
                    char_set_combo(ch, 2)
                    success = True
            elif _sw30 in (15, 16, 17):
                if char_get_skill(ch, SKILL_KNEE) > 0:
                    send_to_char(g, ch, "@GYou have a chance for a COMBO! Try a@R knee @Gnext!@n\r\n")
                    char_set_combo(ch, 3)
                    success = True
            elif _sw30 in (18, 19):
                if char_get_skill(ch, SKILL_ROUNDHOUSE) > 0:
                    send_to_char(g, ch, "@GYou have a chance for a COMBO! Try a@R roundhouse @Gnext!@n\r\n")
                    char_set_combo(ch, 4)
                    success = True
            elif _sw30 in (20, 21):
                if char_get_skill(ch, SKILL_UPPERCUT) > 0:
                    send_to_char(g, ch, "@GYou have a chance for a COMBO! Try an@R uppercut @Gnext!@n\r\n")
                    char_set_combo(ch, 5)
                    success = True
            elif _sw30 == 22:
                if char_get_skill(ch, SKILL_HEELDROP) > 0:
                    send_to_char(g, ch, "@GYou have a chance for a COMBO! Try a@R heeldrop @Gnext!@n\r\n")
                    char_set_combo(ch, 8)
                    success = True
            elif _sw30 == 24:
                if char_get_skill(ch, SKILL_SLAM) > 0:
                    send_to_char(g, ch, "@GYou have a chance for a COMBO! Try a@R slam @Gnext!@n\r\n")
                    char_set_combo(ch, 6)
                    success = True
        return 0
    if char_get_lastattack(ch) == char_get_combo(ch) and char_get_combhits(ch) < _physical_mastery(ch):
        char_set_combhits(ch, char_get_combhits(ch) + (1))
        while not success:
            if char_get_combhits(ch) >= 20:
                _sw31 = rand_number(g, 1, 34)
                if _sw31 in (1, 2, 3, 4, 5, 6, 7, 8):
                    if char_get_skill(ch, SKILL_ELBOW) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 2)
                        success = True
                elif _sw31 in (9, 10, 11, 12, 13, 14, 15, 16):
                    if char_get_skill(ch, SKILL_KNEE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 3)
                        success = True
                elif _sw31 in (17, 18, 19, 20, 21):
                    if char_get_skill(ch, SKILL_UPPERCUT) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 5)
                        success = True
                elif _sw31 in (22, 23, 24, 25, 26):
                    if char_get_skill(ch, SKILL_ROUNDHOUSE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 4)
                        success = True
                elif _sw31 in (27, 28, 29) or _sw31 in (30, 31, 32, 33, 34):
                    if char_get_skill(ch, SKILL_BASH) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g, ch, "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", char_get_combhits(ch)
                        )
                        char_set_combo(ch, 51)
                        success = True
                    elif char_get_skill(ch, SKILL_TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 56)
                        success = True
                    elif char_get_skill(ch, SKILL_HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 52)
                        success = True
                    elif char_get_skill(ch, SKILL_HEELDROP) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 8)
                        success = True
                    elif char_get_skill(ch, SKILL_SLAM) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 6)
                        success = True
            elif char_get_combhits(ch) >= 15:
                _sw32 = rand_number(g, 1, 36)
                if _sw32 in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10):
                    if char_get_skill(ch, SKILL_ELBOW) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 2)
                        success = True
                elif _sw32 in (11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
                    if char_get_skill(ch, SKILL_KNEE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 3)
                        success = True
                elif _sw32 in (21, 22, 23):
                    if char_get_skill(ch, SKILL_PUNCH) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rpunch@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 0)
                        success = True
                elif _sw32 in (25, 26, 27):
                    if char_get_skill(ch, SKILL_KICK) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rkick@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 1)
                        success = True
                elif _sw32 in (29, 30):
                    if char_get_skill(ch, SKILL_UPPERCUT) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 5)
                        success = True
                elif _sw32 in (31, 32, 33, 34):
                    if char_get_skill(ch, SKILL_ROUNDHOUSE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 4)
                        success = True
                elif _sw32 == 35:
                    if char_get_skill(ch, SKILL_BASH) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g, ch, "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", char_get_combhits(ch)
                        )
                        char_set_combo(ch, 51)
                        success = True
                    elif char_get_skill(ch, SKILL_TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 56)
                        success = True
                    elif char_get_skill(ch, SKILL_HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 52)
                        success = True
                    elif char_get_skill(ch, SKILL_SLAM) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 6)
                        success = True
                elif _sw32 == 36:
                    if char_get_skill(ch, SKILL_BASH) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g, ch, "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", char_get_combhits(ch)
                        )
                        char_set_combo(ch, 51)
                        success = True
                    elif char_get_skill(ch, SKILL_TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 56)
                        success = True
                    elif char_get_skill(ch, SKILL_HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 52)
                        success = True
                    elif char_get_skill(ch, SKILL_HEELDROP) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 8)
                        success = True
            elif char_get_combhits(ch) >= 10:
                _sw33 = rand_number(g, 1, 34)
                if _sw33 in (1, 2, 3, 4, 5):
                    if char_get_skill(ch, SKILL_ELBOW) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 2)
                        success = True
                elif _sw33 in (6, 7, 8, 9, 10):
                    if char_get_skill(ch, SKILL_KNEE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 3)
                        success = True
                elif _sw33 in (11, 12, 13, 14, 15, 16, 17, 18):
                    if char_get_skill(ch, SKILL_PUNCH) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rpunch@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 0)
                        success = True
                elif _sw33 in (19, 20, 21, 22, 23, 24, 25, 26):
                    if char_get_skill(ch, SKILL_KICK) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rkick@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 1)
                        success = True
                elif _sw33 in (27, 28, 29):
                    if char_get_skill(ch, SKILL_UPPERCUT) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 5)
                        success = True
                elif _sw33 in (30, 31):
                    if char_get_skill(ch, SKILL_ROUNDHOUSE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 4)
                        success = True
                elif _sw33 in (32, 33):
                    if char_get_skill(ch, SKILL_BASH) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g, ch, "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", char_get_combhits(ch)
                        )
                        char_set_combo(ch, 51)
                        success = True
                    elif char_get_skill(ch, SKILL_TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 56)
                        success = True
                    elif char_get_skill(ch, SKILL_HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 52)
                        success = True
                    elif char_get_skill(ch, SKILL_SLAM) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 6)
                        success = True
                elif _sw33 == 34:
                    if char_get_skill(ch, SKILL_BASH) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g, ch, "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", char_get_combhits(ch)
                        )
                        char_set_combo(ch, 51)
                        success = True
                    elif char_get_skill(ch, SKILL_TAILWHIP) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 56)
                        success = True
                    elif char_get_skill(ch, SKILL_HEADBUTT) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 52)
                        success = True
                    elif char_get_skill(ch, SKILL_HEELDROP) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 8)
                        success = True
            elif char_get_combhits(ch) >= 5:
                _sw34 = rand_number(g, 1, 30)
                if _sw34 in (1, 2, 3, 4):
                    if char_get_skill(ch, SKILL_ELBOW) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 2)
                        success = True
                elif _sw34 in (5, 6, 7, 8):
                    if char_get_skill(ch, SKILL_KNEE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 3)
                        success = True
                elif _sw34 in (9, 10, 11, 12, 13, 14, 15, 16, 17, 18):
                    if char_get_skill(ch, SKILL_PUNCH) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rpunch@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 0)
                        success = True
                elif _sw34 in (19, 20, 21, 22):
                    if char_get_skill(ch, SKILL_TAILWHIP) > 0 and rand_number(g, 1, 3) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 56)
                        success = True
                elif _sw34 == 23:
                    if char_get_skill(ch, SKILL_BASH) > 0 and rand_number(g, 1, 3) == 2:
                        send_to_char(
                            g, ch, "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", char_get_combhits(ch)
                        )
                        char_set_combo(ch, 51)
                        success = True
                elif _sw34 in (24, 25):
                    if char_get_skill(ch, SKILL_HEADBUTT) > 0 and rand_number(g, 1, 3) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 52)
                        success = True
                elif _sw34 == 26:
                    if char_get_skill(ch, SKILL_HEELDROP) > 0 and rand_number(g, 1, 3) == 3:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 8)
                        success = True
                elif _sw34 == 27:
                    if char_get_skill(ch, SKILL_SLAM) > 0 and rand_number(g, 1, 3) == 3:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 6)
                        success = True
                elif _sw34 == 28:
                    if char_get_skill(ch, SKILL_KICK) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rkick@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 1)
                        success = True
                elif _sw34 == 29:
                    if char_get_skill(ch, SKILL_UPPERCUT) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 5)
                        success = True
                elif _sw34 == 30:
                    if char_get_skill(ch, SKILL_ROUNDHOUSE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 4)
                        success = True
            else:
                _sw35 = rand_number(g, 1, 30)
                if _sw35 in (1, 2, 3):
                    if char_get_skill(ch, SKILL_ELBOW) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R elbow@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 2)
                        success = True
                elif _sw35 in (4, 5, 6):
                    if char_get_skill(ch, SKILL_KNEE) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rknee@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 3)
                        success = True
                elif _sw35 in (7, 8, 9, 10):
                    if char_get_skill(ch, SKILL_UPPERCUT) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try an@R uppercut@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 5)
                        success = True
                elif _sw35 in (11, 12, 13, 14):
                    if char_get_skill(ch, SKILL_ROUNDHOUSE) > 0 and rand_number(g, 1, 2) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rroundhouse@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 4)
                        success = True
                elif _sw35 in (15, 16, 17, 18):
                    if char_get_skill(ch, SKILL_PUNCH) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rpunch@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 0)
                        success = True
                elif _sw35 in (19, 20, 21, 22):
                    if char_get_skill(ch, SKILL_BASH) > 0 and rand_number(g, 1, 3) == 2:
                        send_to_char(
                            g, ch, "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try bash@G!@n\r\n", char_get_combhits(ch)
                        )
                        char_set_combo(ch, 51)
                        success = True
                    elif char_get_skill(ch, SKILL_TAILWHIP) > 0 and rand_number(g, 1, 3) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rtailwhip@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 56)
                        success = True
                    elif char_get_skill(ch, SKILL_HEADBUTT) > 0 and rand_number(g, 1, 3) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheadbutt@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 52)
                        success = True
                    elif char_get_skill(ch, SKILL_HEELDROP) > 0 and rand_number(g, 1, 3) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rheeldrop@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 8)
                        success = True
                    elif char_get_skill(ch, SKILL_SLAM) > 0 and rand_number(g, 1, 3) == 2:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rslam@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 6)
                        success = True
                elif _sw35 in (23, 24, 25, 26, 27, 28, 29, 30):
                    if char_get_skill(ch, SKILL_KICK) > 0:
                        send_to_char(
                            g,
                            ch,
                            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Next try a @Rkick@G!@n\r\n",
                            char_get_combhits(ch),
                        )
                        char_set_combo(ch, 1)
                        success = True
        return char_get_combhits(ch)
    if char_get_lastattack(ch) == char_get_combo(ch) and char_get_combhits(ch) >= _physical_mastery(ch):
        char_set_combhits(ch, char_get_combhits(ch) + (1))
        send_to_char(
            g,
            ch,
            "@D(@GC-c-combo Bonus @gx{:d}@G!@D)@C Combo FINISHED for massive damage@G!@n\r\n",
            char_get_combhits(ch),
        )
    elif char_get_combo(ch) != char_get_lastattack(ch) and char_get_combo(ch) > -1:
        send_to_char(g, ch, "@GCombo failed! Try harder next time!@n\r\n")
        char_set_combo(ch, -1)
        char_set_combhits(ch, 0)
        return 0
    else:
        char_set_combo(ch, -1)
        char_set_combhits(ch, 0)
        return 0
    return 0


def handle_spiral(g: GameWorld, ch: char_data, vict: char_data | None, skill: int, first: bool) -> None:
    prob = 0
    perc = 0
    avo = 0
    index = 0
    pry = 2
    dge = 2
    blk = 2
    dmg = 0
    amount = 0.0
    if not first:
        amount = 0.05
    else:
        amount = 0.5
    if vict is None and char_get_fighting(g, ch):
        vict = char_get_fighting(g, ch)
    elif vict is None:
        act(
            g,
            "@WHaving lost your target you slow down until your vortex disappears, and end your attack.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@C$n@W slows down until $s vortex disappears.@n", True, ch, None, None, act_target(act_to.room))
        char_plr_set(ch, player_flag.spiral, False)
        return
    if char_get_charge(ch) <= 0:
        act(
            g,
            "@WHaving no more charged ki you slow down until your vortex disappears, and end your attack.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@C$n@W slows down until $s vortex disappears.@n", True, ch, None, None, act_target(act_to.room))
        char_plr_set(ch, player_flag.spiral, False)
        return
    if vict:
        index = check_def(g, vict)
        prob = skill
        perc = axion_dice(g, 0)
        index -= handle_speed(g, ch, vict)
        avo = cdiv(index, 4)
        pry, blk, dge = handle_defense(g, vict)
        if avo > 0 and avo < 70:
            prob -= avo
        elif avo >= 70:
            prob -= 69
        pry, blk, dge, prob = tech_handle_posmodifier(vict, pry, blk, dge, prob)
        if not tech_handle_zanzoken(g, ch, vict, "Spiral Comet Blast"):
            pcost(g, ch, amount, 0)
            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
            return
        if prob < perc:
            if (getCurST(g, vict)) > 0:
                if blk > rand_number(g, 1, 130):
                    act(
                        g,
                        "@C$N@W moves quickly and blocks your Spiral Comet blast!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@WYou move quickly and block @C$n's@W Spiral Comet blast!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.vict),
                    )
                    act(
                        g,
                        "@C$N@W moves quickly and blocks @c$n's@W Spiral Comet blast!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.notvict),
                    )
                    pcost(g, ch, amount, 0)
                    dmg = damtype(g, ch, 10, skill, 0.05)
                    dmg = cdiv(dmg, 4)
                    hurt(g, 0, 0, ch, vict, None, dmg, 1)
                    return
                if dge > rand_number(g, 1, 130):
                    act(
                        g,
                        "@C$N@W manages to dodge your Spiral Comet blast, letting it slam into the surroundings!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        "@WYou dodge @C$n's@W Spiral Comet blast, letting it slam into the surroundings!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.vict),
                    )
                    act(
                        g,
                        "@C$N@W manages to dodge @c$n's@W Spiral Comet blast, letting it slam into the surroundings!@n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.notvict),
                    )
                    send_to_room(g, char_get_in_room(vict), "@wA bright explosion erupts from the impact!\r\n")
                    dodge_ki(g, ch, vict, 0, 45, skill, SKILL_SPIRAL)
                    if room_get_dmg(g, char_get_in_room(ch)) <= 95:
                        room_set_dmg(g, char_get_in_room(ch), room_get_dmg(g, char_get_in_room(ch)) + (5))
                    pcost(g, ch, amount, 0)
                    hurt(g, 0, 0, ch, vict, None, 0, 1)
                    return
                act(
                    g,
                    "@WYou can't believe it but your Spiral Comet blast misses, flying through the air harmlessly!@n",
                    False,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@C$n@W fires a Spiral Comet blast at you, but misses!@n ",
                    False,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@c$n@W fires a Spiral Comet blast at @C$N@W, but somehow misses!@n ",
                    False,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                pcost(g, ch, amount, 0)
                hurt(g, 0, 0, ch, vict, None, 0, 1)
                return
            act(
                g,
                "@WYou can't believe it but your Spiral Comet blast misses, flying through the air harmlessly!@n",
                False,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W fires a Spiral Comet blast at you, but misses!@n",
                False,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@c$n@W fires a Spiral Comet blast at @C$N@W, but somehow misses!@n",
                False,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            pcost(g, ch, amount, 0)
            hurt(g, 0, 0, ch, vict, None, 0, 1)
            return
        if first:
            dmg = damtype(g, ch, 44, skill, 0.5)
        else:
            dmg = damtype(g, ch, 45, skill, 0.01)
        _sw36 = rand_number(g, 1, 5)
        if _sw36 == 1:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S chest and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR chest and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S chest and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            hurt(g, 0, 0, ch, vict, None, dmg, 1)
            dam_eq_loc(g, vict, 4)
        elif _sw36 == 2:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S head and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR head and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S head and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            dmg *= 2
            hurt(g, 0, 0, ch, vict, None, dmg, 1)
            dam_eq_loc(g, vict, 3)
        elif _sw36 == 3:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S body and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR body and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S body and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            hurt(g, 0, 0, ch, vict, None, dmg, 1)
            dam_eq_loc(g, vict, 4)
        elif _sw36 == 4:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S arm and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR arm and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S arm and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            dmg = cdiv(dmg, 2)
            dam_eq_loc(g, vict, 1)
            hurt(g, 0, 190, ch, vict, None, dmg, 1)
        elif _sw36 == 5:
            act(
                g,
                "@WYou launch a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S leg and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at YOU! It slams into YOUR leg and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@C$n@W launches a bright @mp@Mu@mr@Mp@ml@Me@W ball of energy down at @c$N@W! It slams into $S leg and explodes!@n",
                True,
                ch,
                None,
                vict,
                act_target(act_to.notvict),
            )
            dmg = cdiv(dmg, 2)
            dam_eq_loc(g, vict, 2)
            hurt(g, 1, 190, ch, vict, None, dmg, 1)
        pcost(g, ch, amount, 0)
        return
    return


def _handle_death_msg(g: GameWorld, ch: char_data, vict: char_data, type_: int) -> None:
    if type_ == 0:
        if (
            not room_sunken(g, char_get_in_room(vict))
            and room_sect(g, char_get_in_room(vict)) != SECT_WATER_SWIM
            and room_sect(g, char_get_in_room(vict)) != SECT_WATER_NOSWIM
            and not room_flagged(g, char_get_in_room(vict), room_flag.space)
            and room_sect(g, char_get_in_room(vict)) != SECT_FLYING
        ):
            _sw37 = rand_number(g, 1, 5)
            if _sw37 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood before falling to the ground dead.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou cough up blood before falling to the ground dead.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood before falling down dead.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw37 == 2:
                act(g, "@R$N@r crumples to the ground dead.@n", True, ch, None, vict, act_target(act_to.actor))
                act(g, "@rYou crumple to the ground dead.@n", True, ch, None, vict, act_target(act_to.vict))
                act(g, "@R$N@r crumples to the ground dead.@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw37 == 3:
                act(
                    g, "@R$N@r cries out $S last breath before dying.@n", True, ch, None, vict, act_target(act_to.actor)
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw37 == 4:
                act(
                    g,
                    "@R$N@r writhes on the ground screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe on the ground screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes on the ground screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
            elif _sw37 == 5:
                act(
                    g,
                    "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou hit the ground dead with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
        elif (
            room_sect(g, char_get_in_room(vict)) == SECT_WATER_SWIM
            or room_sect(g, char_get_in_room(vict)) == SECT_WATER_NOSWIM
        ):
            _sw38 = rand_number(g, 1, 5)
            if _sw38 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood and dies before falling down to the water. A large splash accompanies $S body hitting the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou cough up blood and die before falling down to the water. A large splash accompanies your body hitting the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood and dies before falling down to the water. A large splash accompanies $S body hitting the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw38 == 2:
                act(
                    g,
                    "@R$N@r crumples down to the water, with the signs of life leaving $S eyes as $E floats in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou crumple down to the water and die.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r crumples down to the water, with the signs of life leaving $S eyes as $E floats in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw38 == 3:
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying and leaving a floating corpse behind.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying and leaving a floating corpse behind.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw38 == 4:
                act(
                    g,
                    "@R$N@r writhes in the water screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe in the water screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes in the water screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
            elif _sw38 == 5:
                act(
                    g,
                    "@R$N@r hits the water dead with such force that blood mixed with water flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou hit the water dead with such force that blood mixed with water flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r hits the water dead with such force that blood mixed with water flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
        elif room_flagged(g, char_get_in_room(vict), room_flag.space):
            _sw39 = rand_number(g, 1, 5)
            if _sw39 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood and dies. The blood freezes and floats freely through space...@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou cough up blood and die. The blood freezes and floats freely through space...@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood and dies. The blood freezes and floats freely through space...@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw39 == 2:
                act(
                    g,
                    "@R$N@r dies and leaves $S corpse floating freely in space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou die and leave your corpse floating freely in space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r dies and leaves $S corpse floating freely in space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw39 == 3:
                act(
                    g, "@R$N@r cries out $S last breath before dying.@n", True, ch, None, vict, act_target(act_to.actor)
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw39 == 4:
                act(
                    g,
                    "@R$N@r writhes in space trying to scream in pain before $e finally dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe in space trying to scream in pain before you finally die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes in space trying to scream in pain before $e finally dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
            elif _sw39 == 5:
                act(
                    g,
                    "@R$N@r dies suddenly leaving behind a badly damaged corpse floating in space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou die suddenly leaving behind a badly damaged corpse floating in space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r dies suddenly leaving behind a badly damaged corpse floating in space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
        elif room_sect(g, char_get_in_room(vict)) == SECT_FLYING:
            _sw40 = rand_number(g, 1, 5)
            if _sw40 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood before $s corpse starts to fall to the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou coughs up blood before your corpse starts to fall to the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood before $s corpse starts to fall to the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw40 == 2:
                act(
                    g,
                    "@R$N@r dies and $S corpse begins to fall to the ground below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou die and your corpse begins to fall to the ground below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r dies and $S corpse begins to fall to the ground below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw40 == 3:
                act(
                    g, "@R$N@r cries out $S last breath before dying.@n", True, ch, None, vict, act_target(act_to.actor)
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw40 == 4:
                act(
                    g,
                    "@R$N@r writhes in midair screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe in midair screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes in midair screaming in pain before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
            elif _sw40 == 5:
                act(
                    g,
                    "@R$N@r snaps back and dies with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou snap back and die with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r hits the ground dead with such force that blood flies into the air briefly!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
        else:
            _sw41 = rand_number(g, 1, 5)
            if _sw41 == 1:
                act(
                    g,
                    "@R$N@r coughs up blood before $s corpse starts to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou coughs up blood before your corpse starts to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r coughs up blood before $s corpse starts to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw41 == 2:
                act(
                    g,
                    "@R$N@r dies and $S corpse begins to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou die and your corpse begins to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r dies and $S corpse begins to float limply in the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw41 == 3:
                act(
                    g, "@R$N@r cries out $S last breath before dying.@n", True, ch, None, vict, act_target(act_to.actor)
                )
                act(g, "@rYou cry out your last breath before dying.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r cries out $S last breath before dying.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw41 == 4:
                act(
                    g,
                    "@R$N@r writhes and thrases in the water trying to scream before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou writhe and thrash in the water trying to scream before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r writhes and thrashes in the water trying to scream before finally dying!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
            elif _sw41 == 5:
                act(
                    g,
                    "@R$N@r snaps back and dies with such force that blood floods out of $S body into the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYou snap back and die with such force that blood floods out of your body into the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r hits the ground dead with such force that blood floods out of $S body into the water!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                if char_get_death_type(vict) != DTYPE_HEAD:
                    char_set_death_type(vict, DTYPE_PULP)
    else:
        if (
            not room_sunken(g, char_get_in_room(vict))
            and room_sect(g, char_get_in_room(vict)) != SECT_WATER_SWIM
            and room_sect(g, char_get_in_room(vict)) != SECT_WATER_NOSWIM
            and not room_flagged(g, char_get_in_room(vict), room_flag.space)
            and room_sect(g, char_get_in_room(vict)) != SECT_FLYING
        ):
            _sw42 = rand_number(g, 1, 5)
            if _sw42 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower to the ground.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower to the ground.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw42 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_HALF)
            elif _sw42 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw42 == 4:
                act(g, "@R$N@r falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.actor))
                act(
                    g, "@rYour body falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.vict)
                )
                act(g, "@R$N@r falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw42 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of your body slams into the ground as you die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
        elif (
            room_sect(g, char_get_in_room(vict)) == SECT_WATER_SWIM
            or room_sect(g, char_get_in_room(vict)) == SECT_WATER_NOSWIM
        ):
            _sw43 = rand_number(g, 1, 5)
            if _sw43 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower to the ground.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower to the ground.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw43 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_HALF)
            elif _sw43 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw43 == 4:
                act(g, "@R$N@r falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.actor))
                act(
                    g, "@rYour body falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.vict)
                )
                act(g, "@R$N@r falls down as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw43 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of your body slams into the ground as you die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body slams into the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
        elif room_flagged(g, char_get_in_room(vict), room_flag.space):
            _sw44 = rand_number(g, 1, 5)
            if _sw44 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower out into every direction of space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower out into every direction of space.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw44 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_HALF)
            elif _sw44 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw44 == 4:
                act(g, "@R$N@r floats away as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.actor))
                act(
                    g,
                    "@rYour body floats away as a smoldering corpse!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(g, "@R$N@r floats away as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw44 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body floats away through space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of your body floats away through space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body floats away through space!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
        elif room_sect(g, char_get_in_room(vict)) == SECT_FLYING:
            _sw45 = rand_number(g, 1, 5)
            if _sw45 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower towards the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M shower toward the ground far below.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw45 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_HALF)
            elif _sw45 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw45 == 4:
                act(
                    g,
                    "@R$N@r falls down toward the ground as a smoldering corpse!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body falls down toward the ground as a smoldering corpse!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r falls down toward the ground as a smoldering corpse!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
            elif _sw45 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body falls toward the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of yor body falls toward the ground as you die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body falls toward the ground as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
        else:
            _sw46 = rand_number(g, 1, 5)
            if _sw46 == 1:
                act(
                    g,
                    "@R$N@r explodes and chunks of $M float freely through the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(g, "@rYou explode leaving only chunks behind.@n", True, ch, None, vict, act_target(act_to.vict))
                act(
                    g,
                    "@R$N@r explodes and chunks of $M float freely through the water.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw46 == 2:
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rThe bottom half of your body is all that remains as you die.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rThe bottom half of @R$N@r is all that remains as $E dies.@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_HALF)
            elif _sw46 == 3:
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rYour body completely disintegrates in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@R$N@r is completely disintegrated in the attack!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )
                char_set_death_type(vict, DTYPE_VAPOR)
            elif _sw46 == 4:
                act(g, "@R$N@r falls back as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.actor))
                act(
                    g, "@rYour body falls back as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.vict)
                )
                act(g, "@R$N@r falls back as a smoldering corpse!@n", True, ch, None, vict, act_target(act_to.notvict))
            elif _sw46 == 5:
                act(
                    g,
                    "@rWhat's left of @R$N@r's body floats limply as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "@rWhat's left of yor body floats limply as you die!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@rWhat's left of @R$N@r's body floats limply as $E dies!@n",
                    True,
                    ch,
                    None,
                    vict,
                    act_target(act_to.notvict),
                )


# What a saiyan's blood adds, by the level above which it applies: (above, low per level, high per level)
_SAIYAN_BLOOD = ((99, 300, 500), (80, 150, 200), (60, 80, 100), (50, 20, 25), (40, 8, 10), (30, 5, 8))


def _saiyan_gain(g: GameWorld, ch: char_data, vict: char_data | None) -> None:
    level = char_get_level(ch)
    gain = rand_number(g, level * 6, level * 8)
    weak = False

    if vict is None:
        return

    if char_is_npc(ch):
        return

    if getEffMaxPL(g, vict) < cdiv(getEffMaxPL(g, ch), 10):
        weak = True

    for above, lo, hi in _SAIYAN_BLOOD:
        if level > above:
            gain += rand_number(g, level * lo, level * hi)
            break

    if char_is_bio(ch) and (char_get_genome(ch, 0) == 2 or char_get_genome(ch, 1) == 2):
        gain = cdiv(gain, 2)
    if rand_number(g, 1, 22) >= 18 and (level == 100 or level_exp(ch, level + 1) - char_get_exp(ch) > 0):
        if weak:
            send_to_char(g, ch, "@D[@YSaiyan @RBlood@D] @WThey are too weak to inspire your saiyan soul!@n\r\n")
        else:
            available = [stat for stat in (0, 1, 2) if not is_soft_cap(ch, stat, 1.5)]

            if not available:
                send_to_char(g, ch, "@D[@YSaiyan @RBlood@D] @WYou feel you have reached your current limits.@n\r\n")
                return

            choice = available[rand_number(g, 0, len(available) - 1)]

            if choice == 0:
                gainBasePL(ch, gain, False)
                send_to_char(
                    g, ch, "@D[@YSaiyan @RBlood@D] @WYou feel slightly stronger. @D[@G+{}@D]@n\r\n", add_commas(gain)
                )
            elif choice == 1:
                gainBaseKI(ch, gain, False)
                send_to_char(
                    g, ch, "@D[@YSaiyan @RBlood@D] @WYou feel your spirit grow. @D[@G+{}@D]@n\r\n", add_commas(gain)
                )
            else:
                gainBaseST(ch, gain, False)
                send_to_char(
                    g,
                    ch,
                    "@D[@YSaiyan @RBlood@D] @WYou feel slightly more vigorous. @D[@G+{}@D]@n\r\n",
                    add_commas(gain),
                )


# A sparring partner's experience, by level: (at least, per level)
_SPAR_EXP = (
    (70, 10000), (60, 6000), (50, 5000), (45, 2500), (40, 2200), (35, 1500), (30, 1200), (25, 550), (20, 400), (15, 250),
    (10, 100), (5, 50),
)  # fmt: skip


def _spar_num(level: int) -> int:
    num = level * next((per for least, per in _SPAR_EXP if level >= least), 30)
    return min(num, 500000)


def _relaxed(ch: char_data, chance: int) -> int:
    """A chance cut by how long they've relaxed."""
    if ch.relax_count >= 464:
        return 0
    if ch.relax_count >= 232:
        return int(chance - chance * 0.5)
    if ch.relax_count >= 116:
        return int(chance - chance * 0.2)
    return chance


def _in_hbtc(g: GameWorld, room: room_vnum | None) -> bool:
    return room is not None and room_vnum(19100) <= room <= room_vnum(19199)


def _workout(g: GameWorld, room: room_vnum | None) -> bool:
    return room_flagged(g, room, room_flag.workout) or room_flagged(g, room, room_flag.hbtc)


def _level_cut(gain: int, difference: int) -> int:
    for least, keep in ((40, 0.05), (30, 0.10), (20, 0.25), (10, 0.50)):
        if difference >= least:
            return int(gain * keep)
    return gain


def _spar_gain(g: GameWorld, ch: char_data | None, vict: char_data | None, type_: int, dmg: int) -> None:
    chance = 0
    bonus = 1
    pscost = 2
    difference = 0
    pl = ki = st = 0

    if ch is not None and not char_is_npc(ch):
        assert vict is not None
        if dmg > cdiv(getEffMaxPL(g, vict), 10):
            chance = rand_number(g, 20, 100)
        else:
            chance = rand_number(g, 1, 75)

        chance = _relaxed(ch, chance)

        gravity = room_get_gravity(g, ch.in_room)
        gmult = char_get_level(ch) * (cdiv(gravity, 5) + 6)

        sh = char_get_equipment(ch, WEAR_SH)
        if sh is not None and obj_get_vnum(g, sh) == obj_vnum(1127):
            gmult *= 4

        if _workout(g, ch.in_room):
            if _in_hbtc(g, ch.in_room):
                gmult = int(gmult * 1.75)
                pscost += 2
            else:
                gmult = int(gmult * 1.25)
                pscost += 1
            pl = large_rand(g, int(gmult * 0.8), int(gmult * 1.2))
            ki = large_rand(g, int(gmult * 0.8), int(gmult * 1.2))
        else:
            pl = large_rand(g, int(gmult * 0.4), int(gmult * 0.8))
            ki = large_rand(g, int(gmult * 0.4), int(gmult * 0.8))
        if level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) < 0 and char_get_level(ch) < 100:
            pl = 0
        if level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) < 0 and char_get_level(ch) < 100:
            ki = 0

        if chance >= rand_number(g, 60, 75):
            num = _spar_num(char_get_level(ch))
            # (vict is never null here: the C++ has already read its PL)
            if char_is_npc(vict):
                num = int(num * 0.7)
                gaincalc = int(num * 1.5)
                type_ = 3
            else:
                gaincalc = large_rand(g, int(num * 0.7), num)
                if char_get_level(ch) > char_get_level(vict):
                    difference = char_get_level(ch) - char_get_level(vict)
                elif char_get_level(ch) < char_get_level(vict):
                    difference = char_get_level(vict) - char_get_level(ch)
            if difference >= 51:
                send_to_char(g, ch, "The difference in your levels is too great for you to gain anything.\r\n")
                return
            gaincalc = _level_cut(gaincalc, difference)
            if not char_is_npc(vict) and char_prf_flagged(g, vict, pref_flag.instruct):
                if char_get_practice_points(g, vict) > 10:
                    send_to_char(g, vict, "You instruct them in proper fighting techniques and strategies.\r\n")
                    act(
                        g,
                        "You take $N's instruction to heart and gain more experience.\r\n",
                        False,
                        ch,
                        None,
                        vict,
                        act_target(act_to.actor),
                    )
                    char_set_practice_points(g, vict, char_get_practice_points(g, vict) - 10)
                    bonus = 2

            if char_is_saiyan(ch):
                gaincalc = int(gaincalc + gaincalc * 0.50)
            if char_is_halfbreed(ch):
                gaincalc = int(gaincalc + gaincalc * 0.40)
            if char_is_icer(ch) or (char_is_bio(ch) and (char_get_genome(ch, 0) == 4 or char_get_genome(ch, 1) == 4)):
                gaincalc = int(gaincalc - gaincalc * 0.20)
            if _workout(g, ch.in_room):
                gaincalc = int(gaincalc * (1.5 if _in_hbtc(g, ch.in_room) else 1.25))
            gain = gear_exp(g, ch, gaincalc)
            if char_get_practice_points(g, ch) >= pscost:
                char_set_practice_points(g, ch, char_get_practice_points(g, ch) - pscost)
                gain = gain * bonus
                gain_exp(g, ch, gain)
                send_to_char(g, ch, "@D[@Y+ @G{} @mExp@D]@n ", add_commas(gain))
                if type_ == 0 and rand_number(g, 1, 5) >= 4:
                    send_to_char(g, ch, "@D[@Y+ @R{} @rPL@D]@n ", add_commas(pl) if pl > 0 else "SOFT-CAP")
                    gainBasePL(ch, pl, False)
                elif type_ == 1 and rand_number(g, 1, 5) >= 4:
                    send_to_char(g, ch, "@D[@Y+ @C{} @cKi@D]@n ", add_commas(ki) if ki > 0 else "SOFT-CAP")
                    gainBaseKI(ch, ki, False)
                send_to_char(g, ch, "@D[@R- @M{:d} @mPS@D]@n ", pscost)
                send_to_char(g, ch, "\r\n")
            else:
                send_to_char(
                    g,
                    ch,
                    "@RYou need at least {:d} Practice Sessions in order to gain while sparring here.@n\r\n",
                    pscost,
                )

    if vict is not None and ch is not None and not char_is_npc(vict) and not char_is_npc(ch):
        if dmg > cdiv(getEffMaxPL(g, vict), 4):
            chance = rand_number(g, 1, 100)
        else:
            chance = rand_number(g, 1, 70)

        chance = _relaxed(vict, chance)

        gravity = room_get_gravity(g, ch.in_room)
        gmult = char_get_level(vict) * (cdiv(gravity, 5) + 6)
        if room_flagged(g, vict.in_room, room_flag.workout) or room_flagged(g, ch.in_room, room_flag.hbtc):
            gmult = int(gmult * (1.75 if _in_hbtc(g, vict.in_room) else 1.25))
            st = large_rand(g, int(gmult * 0.8), int(gmult * 1.2))
        else:
            st = large_rand(g, int(gmult * 0.4), int(gmult * 0.8))

        if level_exp(vict, char_get_level(vict) + 1) - char_get_exp(vict) < 0 and char_get_level(vict) < 100:
            st = 0

        if chance >= rand_number(g, 60, 75):
            num = _spar_num(char_get_level(vict))
            gain = large_rand(g, int(num * 0.7), num)

            if difference > 50:
                send_to_char(g, ch, "The difference in your levels is too great for you to gain anything.\r\n")
                return
            gain = _level_cut(gain, difference)

            if char_is_saiyan(vict) or char_is_halfbreed(vict):
                gain = int(gain + gain * 0.30)
            if char_is_icer(vict):
                gain = int(gain - gain * 0.10)
            if _workout(g, ch.in_room):
                gain = int(gain * (1.5 if _in_hbtc(g, ch.in_room) else 1.25))
            if char_get_practice_points(g, vict) >= pscost:
                char_set_practice_points(g, vict, char_get_practice_points(g, vict) - pscost)
                send_to_char(g, vict, "@D[@Y+ @G{} @mExp@D]@n ", add_commas(gain))
                gain = gear_exp(g, vict, gain)
                gain_exp(g, vict, gain)
                if rand_number(g, 1, 5) >= 4:
                    send_to_char(g, vict, "@D[@Y+ @G{} @gSt@D]@n ", add_commas(st) if st > 0 else "SOFT-CAP")
                    gainBaseST(vict, st, False)
                send_to_char(g, vict, "@D[@R- @M{:d} @mPS@D]@n ", pscost)
                send_to_char(g, vict, "\r\n")
            else:
                send_to_char(
                    g,
                    vict,
                    "@RYou need at least {:d} Practice Sessions in order to gain while sparring here.@n\r\n",
                    pscost,
                )


def handle_defender(g: GameWorld, vict: char_data, ch: char_data) -> bool:
    """Whether vict's defender steps in to take the attack aimed at them."""
    result = False

    defender = char_get_defender(g, vict)
    if defender is not None:
        defnum = int((char_get_speedi(g, defender) * 0.01) * rand_number(g, -10, 10))
        chnum = int((char_get_speedi(g, ch) * 0.01) * rand_number(g, -5, 10))
        if (
            char_get_speedi(g, defender) + defnum > char_get_speedi(g, ch) + chnum
            and defender.in_room == vict.in_room
            and defender.position > POS_SITTING
        ):
            act(
                g,
                "@YYou move to and manage to intercept the attack aimed at @y$N@Y!@n",
                True,
                defender,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$n@Y moves to and manages to intercept the attack aimed at YOU!@n",
                True,
                defender,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@y$n@Y moves to and manages to intercept the attack aimed at @y$N@Y!@n",
                True,
                defender,
                None,
                vict,
                act_target(act_to.notvict),
            )
            result = True
        elif defender.in_room == vict.in_room and defender.position > POS_SITTING:
            act(
                g,
                "@YYou move to intercept the attack aimed at @y$N@Y, but just not fast enough!@n",
                True,
                defender,
                None,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$n@Y moves to intercept the attack aimed at YOU, but $e wasn't fast enough!@n",
                True,
                defender,
                None,
                vict,
                act_target(act_to.vict),
            )
            act(
                g,
                "@y$n@Y moves to intercept the attack aimed at @y$N@Y, but $e wasn't fast enough!@n",
                True,
                defender,
                None,
                vict,
                act_target(act_to.notvict),
            )

    return result


def handle_disarm(g: GameWorld, ch: char_data, vict: char_data) -> None:
    roll1 = rand_number(g, -10, 10)
    roll2 = rand_number(g, -10, 10)
    handled = False
    roll1 += char_get_aff_abils_str(ch) + char_get_aff_abils_dex(ch)
    roll2 += char_get_aff_abils_str(vict) + char_get_aff_abils_dex(vict)

    if not char_is_npc(ch) and char_plr_flagged(ch, player_flag.thandw):
        roll1 += 5

    if rand_number(g, 1, 100) <= 50 and not char_is_konatsu(ch):
        roll1 = -500
    elif rand_number(g, 1, 100) <= 75:
        roll1 = int(roll1 * 1.5)

    if char_is_konatsu(vict):
        roll1 = int(roll1 * 0.75)

    if char_get_skill(ch, SKILL_HANDLING) >= axion_dice(g, 10):
        handled = True

    if roll1 < roll2:
        wield1 = char_get_equipment(ch, WEAR_WIELD1)
        wield2 = char_get_equipment(ch, WEAR_WIELD2)
        if wield1 is not None and not handled:
            obj = wield1
            act(
                g,
                "@y$N@Y manages to disarm you! The @w$p@Y falls from your grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$N@Y manages to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
            act(
                g,
                "@YYou manage to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            perform_remove(g, ch, 16)
            if obj_get_vnum(g, obj) != obj_vnum(20098):
                obj_from_char(g, obj)
                obj_to_room(g, obj, ch.in_room)
        elif wield1 is not None and handled:
            obj = wield1
            act(
                g,
                "@y$N@Y almosts disarms you, but your handling of @w$p@Y saves it from slipping from your grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$N@Y almost disarms @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
            act(
                g,
                "@YYou almost disarm @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
        elif wield2 is not None and handled:
            obj = wield2
            act(
                g,
                "@y$N@Y almosts disarms you, but your handling of @w$p@Y saves it from slipping from your grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$N@Y almost disarms @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
            act(
                g,
                "@YYou almost disarm @R$n@Y, but $s handling of @w$p@Y saves it from slipping from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
        elif wield2 is not None:
            obj = wield2
            act(
                g,
                "@y$N@Y manages to disarm you! The @w$p@Y falls from your grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.actor),
            )
            act(
                g,
                "@y$N@Y manages to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.notvict),
            )
            act(
                g,
                "@YYou manage to disarm @R$n@Y! The @w$p@Y falls from $s grasp!@n",
                True,
                ch,
                obj,
                vict,
                act_target(act_to.vict),
            )
            perform_remove(g, ch, 17)
            if obj_get_vnum(g, obj) != obj_vnum(20098):
                obj_from_char(g, obj)
                obj_to_room(g, obj, ch.in_room)
