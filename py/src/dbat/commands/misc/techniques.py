"""Special techniques, as libs/dbat/src/commands/misc/techniques.cpp: spiritcontrol, tailhide, nogrow, multiform
(handle_multi_merge), moondust, shell, liquefy, lifeforce, defend, scry, ashcloud (ash_burn), healglow, metamorph,
shimmer, channel, hydromancy, kanso, hayasa, ensnare, adrenaline, fireshield, warppool, obstruct, dimizu and
beacon.

Starting a fight (set_fighting), hurting someone (hurt) and the gains of a kill raise until fighting is ported
(P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

from dbat.commands.act_movement import do_simple_move, handle_teleport
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import ported
from dbat.commands.misc.crafting import valid_silk
from dbat.commands.misc.songs import grouped_with
from dbat.consts import (
    APPLY_NONE,
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_3SEC,
    SECT_FLYING,
    SECT_SPACE,
    SECT_UNDERWATER,
    SECT_WATER_NOSWIM,
    SECT_WATER_SWIM,
    SEX_FEMALE,
    SKILL_BALANCE,
    SKILL_DIMIZU,
    SKILL_ENSNARE,
    SKILL_FIRESHIELD,
    SKILL_HAYASA,
    SKILL_HEALGLOW,
    SKILL_HYOGA_KABE,
    SKILL_METAMORPH,
    SKILL_MULTIFORM,
    SKILL_PARALYZE,
    SKILL_SOLARF,
    SKILL_SPIRITCONTROL,
    SKILL_STYLE,
    SKILL_WARP,
    SPELL_HAYASA,
    THIRST,
    act_to,
    aff_flag,
    dirs,
    extra_flag,
    find_flag,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_admlevel,
    char_get_aff_abils_con,
    char_get_aff_abils_intel,
    char_get_aff_abils_wis,
    char_get_alias,
    char_get_alignment,
    char_get_aura,
    char_get_class_level,
    char_get_clones,
    char_get_con_cooldown,
    char_get_conditions,
    char_get_ddesc,
    char_get_defender,
    char_get_defending,
    char_get_distfea,
    char_get_drag,
    char_get_exp,
    char_get_eye,
    char_get_fighting,
    char_get_genome,
    char_get_grappled,
    char_get_grappling,
    char_get_hairc,
    char_get_hairl,
    char_get_hairs,
    char_get_height,
    char_get_in_room,
    char_get_lastattack,
    char_get_limb_condition,
    char_get_practice_points,
    char_get_race,
    char_get_real_abils_intel,
    char_get_real_abils_wis,
    char_get_sex,
    char_get_sits,
    char_get_size,
    char_get_skin,
    char_get_tail_growth,
    char_get_transclass,
    char_get_weight,
    char_set_alias,
    char_set_alignment,
    char_set_arenawatch,
    char_set_aura,
    char_set_baseki,
    char_set_basepl,
    char_set_basest,
    char_set_class,
    char_set_class_level,
    char_set_clones,
    char_set_con_cooldown,
    char_set_conditions,
    char_set_ddesc,
    char_set_defender,
    char_set_defending,
    char_set_distfea,
    char_set_drag,
    char_set_dragged,
    char_set_droom,
    char_set_exp,
    char_set_eye,
    char_set_genome,
    char_set_grappled,
    char_set_grappling,
    char_set_hairc,
    char_set_hairl,
    char_set_hairs,
    char_set_height,
    char_set_lastattack,
    char_set_ldesc,
    char_set_lifeperc,
    char_set_limb_condition,
    char_set_original,
    char_set_practice_points,
    char_set_race,
    char_set_real_abils_intel,
    char_set_real_abils_wis,
    char_set_sdesc,
    char_set_sex,
    char_set_size,
    char_set_skin,
    char_set_speedboost,
    char_set_tail_growth,
    char_set_transclass,
    char_set_wait,
    char_set_weight,
    getBaseKI,
    getBasePL,
    getBaseST,
    obj_get_cost,
    obj_get_weight,
    obj_set_cost,
    obj_set_fellow_wall,
    obj_set_timer,
    obj_set_weight,
)
from dbat.entities.affect import affect_join
from dbat.entities.character_utils import (
    add_follower,
    assign_affect,
    can_kill,
    char_aff_flagged,
    char_aff_set,
    char_can_go,
    char_get_class,
    char_get_exit,
    char_get_level,
    char_get_mob_vnum,
    char_get_name,
    char_get_original,
    char_get_skill,
    char_get_skills_base,
    char_get_speedcalc,
    char_get_speedi,
    char_has_arms,
    char_is_android,
    char_is_arlian,
    char_is_bio,
    char_is_demon,
    char_is_halfbreed,
    char_is_icer,
    char_is_kanassan,
    char_is_majin,
    char_is_npc,
    char_is_saiyan,
    char_is_tsuna,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_prf_set,
    decCurKI,
    decCurST,
    decCurSTPercent,
    gainBaseAllPercent,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    getCurCarriedWeight,
    getCurKI,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxCarryWeight,
    getMaxKI,
    getMaxLF,
    getMaxST,
    improve_skill,
    incCurHealth,
    incCurHealthPercent,
    incCurKI,
    init_skill,
    is_affected,
    know_skill,
    mob_proto_of,
    reveal_hiding,
    send_to_char,
    send_to_imm,
)
from dbat.entities.characters import read_mobile
from dbat.entities.extract import extract_char, extract_obj
from dbat.entities.iterate import char_inventory, room_contents, room_people
from dbat.entities.object_utils import obj_extra_flagged, obj_extra_set
from dbat.entities.objects import obj_get_vnum, read_object
from dbat.entities.relocate import char_from_room, char_to_room, obj_to_char, obj_to_room
from dbat.entities.room_utils import (
    room_flagged,
    room_get_dir_option,
    room_get_geffect,
    room_sect,
    room_set_geffect,
    room_sunken,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_room
from dbat.structs import GameWorld, affected_type, char_data, mob_vnum, obj_vnum, room_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.combat import handle_cooldown, hurt
from dbat.systems.fight import die, group_gain, set_fighting, solo_gain
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, parse_int, search_block, str_eq_nocase
from dbat.vnum import opt_ge, opt_le, opt_lt

__all__ = [
    "ash_burn",
    "do_adrenaline",
    "do_ashcloud",
    "do_beacon",
    "do_channel",
    "do_defend",
    "do_dimizu",
    "do_ensnare",
    "do_fireshield",
    "do_hayasa",
    "do_healglow",
    "do_hydromancy",
    "do_kanso",
    "do_lifeforce",
    "do_liquefy",
    "do_metamorph",
    "do_moondust",
    "do_multiform",
    "do_nogrow",
    "do_obstruct",
    "do_scry",
    "do_shell",
    "do_shimmer",
    "do_spiritcontrol",
    "do_tailhide",
    "do_warppool",
    "handle_multi_merge",
]


def _is_clone_of(g: GameWorld, tch: char_data, ch: char_data) -> bool:
    """A multiform of ch's, here with them"""
    return (
        tch is not ch
        and char_is_npc(tch)
        and char_get_mob_vnum(g, tch) == mob_vnum(25)
        and char_get_original(g, tch) is ch
    )


def _generate_multiform(g: GameWorld, ch: char_data) -> None:
    clone_vnum = mob_vnum(25)
    if mob_proto_of(g, clone_vnum) is None:
        send_to_imm(g, "Multiform Clone doesn't exist!")
        return

    clone_name = str_format("{}'s Clone", char_get_alias(ch))
    clone_sdesc = str_format("{}'s @CClone@n", char_get_alias(ch))
    clone_ldesc = str_format("{}'s @CClone@w is standing here.@n\n", char_get_alias(ch))

    clone = nn(read_mobile(g, clone_vnum))
    char_set_alias(clone, clone_name)
    char_set_sdesc(clone, clone_sdesc)
    char_set_ldesc(clone, clone_ldesc)
    if char_get_ddesc(ch):
        char_set_ddesc(clone, char_get_ddesc(ch))
    char_set_race(clone, char_get_race(ch))
    char_set_class(clone, char_get_class(ch))
    char_set_alignment(clone, char_get_alignment(ch))

    # Make the physical appearance match!
    char_set_sex(clone, char_get_sex(ch))
    char_set_hairl(clone, char_get_hairl(ch))
    char_set_hairs(clone, char_get_hairs(ch))
    char_set_hairc(clone, char_get_hairc(ch))
    char_set_skin(clone, char_get_skin(ch))
    char_set_eye(clone, char_get_eye(ch))
    char_set_distfea(clone, char_get_distfea(ch))
    char_set_aura(clone, char_get_aura(ch))

    char_set_weight(clone, char_get_weight(ch))
    char_set_height(clone, char_get_height(ch))
    char_set_size(clone, char_get_size(ch))
    char_set_class_level(clone, char_get_class_level(ch))
    clone.time = dataclasses.replace(ch.time)  # char_copy_time()

    char_set_tail_growth(clone, char_get_tail_growth(ch))
    char_set_transclass(ch, char_get_transclass(ch))  # quirk: sets ch's own, not the clone's

    # Copying these values, but it shouldn't matter because clones no longer work this way.
    char_set_basepl(clone, getBasePL(ch))
    char_set_baseki(clone, getBaseKI(ch))
    char_set_basest(clone, getBaseST(ch))

    # Bioandroid Genome copy...
    char_set_genome(clone, 0, char_get_genome(ch, 0))
    char_set_genome(clone, 1, char_get_genome(ch, 1))

    for limb in range(3):  # quirk: the left leg isn't copied
        clone.limbs[limb] = ch.limbs[limb]
        char_set_limb_condition(clone, limb, char_get_limb_condition(ch, limb))

    char_set_clones(ch, char_get_clones(ch) + 1)
    char_set_original(clone, ch)
    char_to_room(g, clone, char_get_in_room(ch))
    add_follower(g, clone, ch)


def _let_go(g: GameWorld, ch: char_data) -> None:
    """A grappler, a grappled one or someone dragged can't hold on to liquid"""
    grappled = char_get_grappled(g, ch)
    if grappled is not None:
        char_set_grappling(grappled, None)
        char_set_grappled(ch, None)
    grappling = char_get_grappling(g, ch)
    if grappling is not None:
        char_set_grappled(grappling, None)
        char_set_grappling(ch, None)
    drag = char_get_drag(g, ch)
    if drag is not None:
        char_set_dragged(drag, None)
        char_set_drag(ch, None)


def _liquefy_cost(g: GameWorld, ch: char_data) -> float:
    return (getMaxKI(g, ch) * 0.002) + 150


_LIQUEFY_SYNTAX = "Syntax: liquefy hide\nSyntax: liquefy explode (target)\r\n"


def _liquefy_fumble(g: GameWorld, ch: char_data) -> None:
    act(
        g,
        "@MYour body starts to become loose and sag, but you lose focus and it reverts to its original shape!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@m$n@M's body starts to become loose and sag, but $e seems to return normal a moment later.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    decCurKI(g, ch, int(_liquefy_cost(g, ch)), 0)


def _liquefy_explode(g: GameWorld, ch: char_data, target: str) -> None:
    _let_go(g, ch)
    if not target:
        send_to_char(g, ch, _LIQUEFY_SYNTAX)
        return
    if getCurKI(g, ch) < (getMaxKI(g, ch) * 0.10) + 150:
        send_to_char(g, ch, "You do not have enough ki for that action!@n\r\n")
        return
    vict = find_char(g, ch, search_target(target), find_flag.char_room, "That target isn't here.\r\n")
    if reject(vict, g, ch):
        return
    if not can_kill(g, ch, vict, None, 1):
        send_to_char(g, ch, "You can't kill them!\r\n")
        return
    if axion_dice(g, 0) > char_get_level(ch):
        _liquefy_fumble(g, ch)
        char_set_wait(ch, PULSE_3SEC)
        return
    if char_get_speedi(g, ch) < char_get_speedi(g, vict):
        act_triple(
            g,
            act_msgs(
                "@MYour body rapidly turns to liquid and flies for @R$N's@M open mouth! However $E easily dodges and avoids your attempt!@n",
                "@m$n@M's body rapidly turns to liquid and flies for @RYOUR@M open mouth! However you are faster and managed to dodge the attempt.@n",
                "@m$n@M's body rapidly turns into liquid and flies for @R$N's@M open mouth! However $E easily dodges and avoids @m$n's@M attempt!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        decCurKI(g, ch, int(_liquefy_cost(g, ch)), 0)
        if not char_get_fighting(g, ch):
            set_fighting(g, ch, vict)
        if not char_get_fighting(g, vict):
            set_fighting(g, vict, ch)
        char_set_wait(ch, PULSE_3SEC)
        return
    if getCurPL(g, ch) < getCurPL(g, vict) * 2:
        act_triple(
            g,
            act_msgs(
                "@MYour body rapidly turns to liquid and flies for @R$N's@M open mouth! However as you force yourself in through $S mouth $E successfully resists and forces your back out!@n",
                "@m$n@M's body rapidly turns to liquid and flies for @RYOUR@M open mouth! However you think quickly and force $m out before $e has a chance to get fully into your body!@n",
                "@m$n@M's body rapidly turns into liquid and flies for @R$N's@M open mouth! However as $e forces $mself in through @R$N's@M mouth $E manages to resist and force @m$n@M back out!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        decCurKI(g, ch, int(_liquefy_cost(g, ch)), 0)
        dmg = int(getEffMaxPL(g, ch) * 0.08)
        hurt(g, 0, 0, ch, vict, None, dmg, 0)
        char_set_wait(ch, PULSE_3SEC)
        return
    act_triple(
        g,
        act_msgs(
            "@MYour body rapidly turns to liquid and flies for @R$N's@M open mouth! As you fill $S body you expand outward until $s body explodes into a gory mess!@n",
            "@m$n@M's body rapidly turns to liquid and flies for @RYOUR@M open mouth! As $e fills your body it begins to expand until it is unable to take the strain any longer and explodes!@n",
            "@m$n@M's body rapidly turns into liquid and flies for @R$N's@M open mouth! As $e forces $mself in through @R$N's@M mouth $S body begins to expand until it can't take the strain any longer and explodes!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    decCurKI(g, ch, int(_liquefy_cost(g, ch)), 0)
    if char_aff_flagged(ch, aff_flag.group):
        group_gain(g, ch, vict)
    else:
        solo_gain(g, ch, vict)
    die(g, vict, ch)
    char_aff_set(ch, aff_flag.liquefied, True)
    ch.wait = PULSE_3SEC
    handle_cooldown(g, ch, 9)


# How much ki each size of ash cloud takes, and how long it hangs: (intel_mult, ki_share, timer, thickness, aftershock)
_ASH_SIZES = (
    (20, 0.25, 1, 1, ""),
    (10, 0.10, 2, 2, "@WThe ashes ripple with a strong aftershock of power.@n\r\n"),
    (5, 0.05, 4, 3, "@WThe ashes ripple with an intense aftershock of power.@n\r\n"),
)

# Where shimmer goes by name
_SHIMMER_PLACES = (
    ("planet-earth", 300),
    ("planet-namek", 10222),
    ("planet-frigid", 4017),
    ("planet-vegeta", 2200),
    ("planet-konack", 8006),
    ("planet-aether", 12024),
    ("afterlife", 6000),
)


def _shimmer_usage(g: GameWorld, ch: char_data) -> None:
    send_to_char(g, ch, "Who or where do you want to shimmer to? [target | planet-(planet name) | afterlife]\r\n")
    send_to_char(g, ch, "Example: shimmer goku\nExample 2: shimmer planet-earth\r\n")


_SHIMMER_SELF = (
    "Moving to yourself would be kinda impossible wouldn't it? If not that then it would at least be pointless.\r\n"
)


def _hydromancy_syntax(g: GameWorld, ch: char_data, first: str) -> None:
    send_to_char(g, ch, first)
    send_to_char(g, ch, "Example: hydromancy flood nw\r\n")
    send_to_char(g, ch, "\nSyntax 2: hydromancy spike\r\n")


def _hydromancy_spike(g: GameWorld, ch: char_data, skill: int, chance: int) -> None:
    cost = int(100 + (char_get_skill(ch, SKILL_STYLE) / (1 + (getMaxKI(g, ch) * 0.5))))
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to form an ice spike.\r\n")
        return
    if skill < chance:
        decCurKI(g, ch, cost, 0)
        act(
            g,
            "@CYou press your palms together in front of your body but you fail to produce the proper control to form the spike!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C presses $s palms together and then slowly pulls them apart. Nothing important appears to have happened.",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        improve_skill(g, ch, SKILL_STYLE, 2)
        return

    obj = None
    if skill >= 100:
        obj = read_object(g, obj_vnum(19058))
    elif skill >= 50:
        obj = read_object(g, obj_vnum(19057))
    elif skill >= 1:
        obj = read_object(g, obj_vnum(19056))
    if obj is None:
        send_to_char(g, ch, "You fail to form an ice spike.\r\n")
        return

    decCurKI(g, ch, cost, 0)
    act(
        g,
        "@CYou press your palms together in front of your body and focusing ki you force water up along your body. That water pools between your palms and as pull your palms apart a @c$p@C forms!@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.actor),
    )
    # quirk: act_to.vict with no victim, so the room never sees it
    act(
        g,
        "@c$n@C presses $s palms together in front of $s body and water begins to flow up $s body and pools between $s palms. Slowly pulling them apart reveals a @c$p@C as it forms between them!@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.vict),
    )
    if obj_get_weight(obj) + getCurCarriedWeight(ch) <= getMaxCarryWeight(g, ch):
        obj_to_char(g, obj, ch)
    else:
        send_to_char(g, ch, "You are unable to hold it and so let it go at your feet.\r\n")
        act(g, "@C$n@w drops an ice spike.@n", True, ch, None, None, act_target(act_to.room))
        obj_to_room(g, obj, char_get_in_room(ch))
    improve_skill(g, ch, SKILL_STYLE, 1)
    char_set_con_cooldown(ch, 10)


def _flood_over(g: GameWorld, ch: char_data, vict: char_data, dir_: int, cost: int) -> None:
    """What the flood does to someone else in the room"""
    if not can_kill(g, ch, vict, None, 1):
        # quirk: act_to.vict with no victim, so vict isn't told
        act(g, "@CYou are protected from the water!@n", True, vict, None, None, act_target(act_to.vict))
        act(g, "@C$n@C is protected from the water!@n", True, vict, None, None, act_target(act_to.room))
    elif char_is_kanassan(vict):
        act(g, "@CYou effortlessly swim against the current.@n", True, vict, None, None, act_target(act_to.actor))
        act(g, "@C$n@C effortlessly swims against the current.@n", True, vict, None, None, act_target(act_to.room))
    elif char_get_skills_base(vict, SKILL_BALANCE) >= axion_dice(g, -10):
        act(
            g,
            "@CYou manage to keep your balance and are not swept away!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@C manages to keep $s balance and is not swept away!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.room),
        )
    elif char_aff_flagged(ch, aff_flag.flying):  # quirk: whether ch flies, not vict
        act(
            g,
            "@CYou fly above the rushing waters and are untouched.@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@C flies above the rushing waters and is untouched.@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        act(
            g,
            "@cYou are caught by the rushing waters and sent tumbling away!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@c is caught by the rushing waters and sent tumbling away!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.room),
        )
        do_simple_move(g, vict, dir_, True)
        hurt(g, 0, 0, ch, vict, None, cost * 4, 1)


def _hydromancy_flood(g: GameWorld, ch: char_data, where: str, skill: int, chance: int, cost: int) -> None:
    if not where:
        _hydromancy_syntax(g, ch, "Syntax 1: hydromancy flood (direction)\r\n")
        return
    dir_ = search_block(where, dirs, False)
    if not char_can_go(g, ch, dir_):
        send_to_char(g, ch, "You can not flood the water that direction!\r\n")
        return

    last = char_get_lastattack(ch)
    char_set_lastattack(ch, 500)
    if skill < chance:
        act(
            g,
            "@BUsing your ki you attempt to create a rush of water! @RYou fail!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@b$n@B seems to attempt to create water with $s ki! @RHowever, $e fails!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurKI(g, ch, cost, 0)
        char_set_wait(ch, PULSE_2SEC)
        return  # quirk: lastattack stays 500
    decCurKI(g, ch, cost, 0)
    act(
        g,
        str_format("@BUsing your ki you create a rush of water flooding away toward the @C{}@B!@n", dirs[dir_]),
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        str_format("@B$n@B uses $s ki to create a rush of water flooding away toward the @C{}@B!@n", dirs[dir_]),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    for vict in room_people(g, char_get_in_room(ch)):
        if vict is not ch:
            _flood_over(g, ch, vict, dir_, cost)
    room_set_geffect(g, nn(char_get_exit(g, ch, dir_)).to_room, -3)
    char_set_lastattack(ch, last)
    char_set_wait(ch, PULSE_2SEC)
    char_set_con_cooldown(ch, 15)


@dataclass(frozen=True, slots=True)
class _snare_outcome:
    """How a swing of ensnaring silk turns out"""

    msgs: act_msgs
    ensnares: bool
    vict_zanzoken_spent: bool
    ch_zanzoken_spent: bool


_SNARE_FUMBLED = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Unfortunately you miss and lose the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Fortunately $e misses and loses the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Fortunately $e misses and loses the bundle...@n", True),
    False, False, False)  # fmt: skip
_SNARE_ZANZOKENED = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Unfortunately @c$N@W zanzokens away avoiding it and you lose the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Fortunately you zanzoken away avoiding it and @C$n@W loses the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Fortunately @c$N@W zanzokens away avoiding it and @C$n@W loses the bundle...@n", True),
    False, True, False)  # fmt: skip
_SNARE_BOTH_ZANZOKEN_MISS = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! You both zanzoken! Unfortunately @c$N@W manages to avoid it and you lose the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! You both zanzoken! Fortunately you manage to avoid it and @C$n@W loses the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! They both zanzoken! Fortunately @c$N@W manages to avoid it and @C$n@W loses the bundle...@n", True),
    False, True, True)  # fmt: skip
_SNARE_BOTH_ZANZOKEN_HIT = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Fortunately you manage to hit $M! You both zanzoken! Quickly you spin around $M and ensnare $S arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Unfortunately $e manages to hit YOU! You both zanzoken! Quickly $e spins around you and ensnares your arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Unfortunately $e manages to hit $M! They both zanzoken! Quickly $e spins around @c$N@W and ensnares $S arms with the silk!@n", True),
    True, True, True)  # fmt: skip
_SNARE_ZANZOKEN_HIT = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Fortunately you manage to hit $M! Quickly you zanzoken and spin around $M and ensnare $S arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Unfortunately $e manages to hit YOU! Quickly $e zanzokens and spins around you and ensnares your arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Unfortunately $e manages to hit $M! Quickly $e zanzokens and spins around @c$N@W and ensnares $S arms with the silk!@n", True),
    True, False, True)  # fmt: skip
_SNARE_DODGED = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Unfortunately @c$N@W manages to avoid it and you lose the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Fortunately you manage to avoid it and @C$n@W loses the bundle...@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Fortunately @c$N@W manages to avoid it and @C$n@W loses the bundle...@n", True),
    False, False, False)  # fmt: skip
_SNARE_HIT = _snare_outcome(act_msgs(
    "@WYou unwind your bundle of silk and grab a loose end of it. Splitting that end to reveal the sticky innards of the strand you swing the strand at @c$N@W! Fortunately you manage to hit $M! Quickly you spin around $M and ensnare $S arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at YOU! Unfortunately $e manages to hit YOU! Quickly $e spins around you and ensnares your arms with the silk!@n",
    "@C$n@W unwinds a bundle of silk and grabs a loose end of it. Splitting that end to reveal the sticky innards of the strand $e swings the strand at @c$N@W! Unfortunately $e manages to hit $M! Quickly $e spins around @c$N@W and ensnares $S arms with the silk!@n", True),
    True, False, False)  # fmt: skip


def _outpaced(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    """vict is quicker than ch, this time"""
    return char_get_speedi(g, ch) + rand_number(g, 1, 100) < char_get_speedi(g, vict) + rand_number(g, 1, 100)


# The seas warp pool reaches: (planet, the rooms of that planet, already there, room)
_WARP_SEAS = (
    ("earth", room_flag.earth, "You are already on Earth!\r\n", 850),
    ("frigid", room_flag.frigid, "You are already on Frigid!\r\n", 4609),
    ("kanassa", room_flag.kanassa, "You are already on Kanasssa!\r\n", 15100),
    ("namek", room_flag.namek, "You are already on Namek!\r\n", 10904),
    ("aether", room_flag.aether, "You are already on Aether!\r\n", 12252),
)


def _in_range(r: room_vnum | None, lo: int, hi: int) -> bool:
    """lo <= r < hi"""
    return opt_ge(r, room_vnum(lo)) and opt_lt(r, room_vnum(hi))


def _at_sea(g: GameWorld, r: room_vnum | None) -> bool:
    return (_in_range(r, 4600, 4700) or _in_range(r, 795, 1099) or _in_range(r, 15100, 15299) or _in_range(r, 13155, 13199)
            or (room_flagged(g, r, room_flag.namek) and room_sect(g, r) == SECT_WATER_NOSWIM) or _in_range(r, 12103, 12289))  # fmt: skip


# The directions a glacial wall can block, and the side of the wall seen from the other room
_WALL_SIDES = (
    ("n", 0, 2),
    ("e", 1, 3),
    ("s", 2, 0),
    ("w", 3, 1),
    ("u", 4, 5),
    ("d", 5, 4),
    ("i", 10, 11),
    ("o", 11, 10),
    ("nw", 6, 8),
    ("ne", 7, 9),
    ("se", 8, 6),
    ("sw", 9, 7),
)


@ported("do_spiritcontrol")
def do_spiritcontrol(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_get_skill(ch, SKILL_SPIRITCONTROL):
        send_to_char(g, ch, "You do not know how to perform that technique.\r\n")
        return
    if char_aff_flagged(ch, aff_flag.spiritcontrol):
        send_to_char(g, ch, "You have already concentrated and have full control of your spirit.\r\n")
        return
    cost = int(getMaxKI(g, ch) * 0.2)
    if getCurST(g, ch) < cost:
        send_to_char(g, ch, "You need at least 20% of your max ki in stamina to prepare this skill.\r\n")
        return
    decCurST(g, ch, cost, 0)
    act(
        g,
        "@YYou concentrate and quantify every last bit of your spiritual and mental energies. You have full control of them and can bring them forth in an instant.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(g, "@y$n@Y seems to concentrate hard for a moment.@n", True, ch, None, None, act_target(act_to.room))
    duration = rand_number(g, 2, 4)
    assign_affect(g, ch, aff_flag.spiritcontrol, SKILL_SPIRITCONTROL, duration, 0, 0, 0, 0, 0, 0)


@ported("do_tailhide")
def do_tailhide(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if not char_is_saiyan(ch) and not char_is_halfbreed(ch):
        send_to_char(g, ch, "You have no need to hide your tail!\r\n")
        return
    if not char_plr_flagged(ch, player_flag.tailhide):
        char_plr_set(ch, player_flag.tailhide, True)
        act(g, "You tuck your tail away, hiding it from view.", False, ch, None, None, act_target(act_to.actor))
        act(g, "$n tucks $s tail away, hiding it from view.", False, ch, None, None, act_target(act_to.room))
    else:
        char_plr_set(ch, player_flag.tailhide, False)
        act(g, "You have decided to display your tail for all to see!", False, ch, None, None, act_target(act_to.actor))
        act(g, "$n has decided to display $s tail for all to see!", False, ch, None, None, act_target(act_to.room))


@ported("do_nogrow")
def do_nogrow(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if not char_is_saiyan(ch) and not char_is_halfbreed(ch):
        send_to_char(g, ch, "What do you mean?\r\n")
        return
    if not char_plr_flagged(ch, player_flag.nogrow):
        char_plr_set(ch, player_flag.nogrow, True)
        send_to_char(g, ch, "You have decided to halt your tail growth!\r\n")
    else:
        char_plr_set(ch, player_flag.nogrow, False)
        send_to_char(g, ch, "You have decided to regrow your tail!\r\n")


@ported("do_multiform")
def do_multiform(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_npc(ch) and not char_get_skill(ch, SKILL_MULTIFORM):
        send_to_char(g, ch, "You do not know how to perform that technique.\r\n")
        return

    arg, _ = take_arg(argument)

    if str_eq_nocase(arg, "merge"):
        if not any(_is_clone_of(g, tch, ch) for tch in room_people(g, char_get_in_room(ch))):
            send_to_char(g, ch, "You have no multiforms present to merge with!\r\n")
            return
        for tch in room_people(g, char_get_in_room(ch)):
            if _is_clone_of(g, tch, ch):
                extract_char(g, tch)
        return

    if not str_eq_nocase(arg, "split"):
        send_to_char(g, ch, "Huh? Try help multiform\r\n")
        return
    cost = int((getMaxKI(g, ch) * 0.005) + (getMaxST(g, ch) * 0.005) + 2)
    penalty = rand_number(g, 8, 15) if char_get_fighting(g, ch) else 0
    roll = axion_dice(g, penalty)
    cost = int(cost * (char_get_skill(ch, SKILL_MULTIFORM) * 0.2))

    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to split!\r\n")
        return
    if getCurST(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough stamina to split!\r\n")
        return
    improve_skill(g, ch, SKILL_MULTIFORM, 1)

    if char_get_skill(ch, SKILL_MULTIFORM) < roll:
        act(
            g,
            "@YYou focus your ki into your body while concentrating on the image of your body splitting into two. @yYou lose your concentration and fail to split though...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@y$n@Y seems to concentrate really hard for a moment, before relaxing.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurST(g, ch, cost, 0)
        decCurKI(g, ch, cost, 0)
        return
    act(
        g,
        "@YYou focus your ki into your body while concentrating on the image of your body splitting into two. Another you splits out of your body!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@YSuddenly @y$n@Y seems to concentrates really and after a brief moment splits into two copies of $mself!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    _generate_multiform(g, ch)


def handle_multi_merge(g: GameWorld, form: char_data) -> None:
    """A multiform rejoining its original (who is told), the form taken out."""
    ch = char_get_original(g, form)
    if ch is None:
        return

    send_to_char(g, ch, "@YYou merge with one of your forms!@n\r\n")
    act(g, "@y$n@Y merges with one of his multiforms!@n\r\n", True, ch, None, None, act_target(act_to.room))
    char_set_clones(ch, max(0, char_get_clones(ch) - 1))
    extract_char(g, form)


@ported("do_moondust")
def do_moondust(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    cost = int(getMaxST(g, ch) * 0.02)

    if not char_is_arlian(ch) or char_get_sex(ch) != SEX_FEMALE:
        send_to_char(g, ch, "You are not an arlian female.\r\n")
        return
    if not char_aff_flagged(ch, aff_flag.group):
        send_to_char(g, ch, "You need to be in a group to use this skill!\r\n")
        return

    cost = int(cost + getMaxLF(g, ch) * 0.02)
    heal = cost * 3
    if getCurPL(g, ch) >= getEffMaxPL(g, ch) * 0.8:
        cost = int(cost * 0.5)
    if getCurST(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough stamina to perform this technique.\r\n")
        return

    chance = axion_dice(g, 0)
    if chance > char_get_aff_abils_wis(ch) + rand_number(g, 1, 10):
        act(
            g,
            "@GYou spread your wings and begin to concentrate. Your wings begin to glow a soft sea green color. As you prepare to release a cloud of your charged wing dust you lose focus and the power you had begun to charge into your wings dissipates.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n@G spreads $s wings and seems to concentrate for a moment. Suddenly $s wings begin to glow a soft sea green color. This soft glow grows brighter for a second before fading completely.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurST(g, ch, cost, 0)
        char_set_wait(ch, PULSE_1SEC)
        return
    incCurHealth(g, ch, heal, True)
    decCurST(g, ch, cost, 0)
    char_set_wait(ch, PULSE_1SEC)

    act(
        g,
        "@GYou spread your wings and begin to concentrate. Your wings begin to glow a soft sea green color. As your wings grow brighter you focus your charged bio energy in a shockwave the unleashes a cloud of glowing green dust. You breath in the dust and feel it rejuvinate your body's cells!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@g$n@G spreads $s wings and seems to concentrate for a moment. Suddenly $s wings begin to glow a soft sea green color. This soft glow grows brighter and as $e flexes $s wings to their full extent a shockwave of energy explodes outward. Carried on this shockwave is a cloud of glowing dust! You notice some of the dust being breathed in by $s!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    send_to_char(g, ch, "@RHeal@Y: @C{}@n\r\n", add_commas(heal))

    for vict in room_people(g, char_get_in_room(ch)):
        if vict is ch or not grouped_with(g, ch, vict):
            continue
        incCurHealth(g, vict, heal, True)
        act(
            g,
            "@CYou breathe in the dust and are healed by it somewhat!@n",
            True,
            vict,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@c$n@C breathes in the dust and is healed somewhat!@n", True, vict, None, None, act_target(act_to.room))
        send_to_char(g, vict, "@RHeal@Y: @C{}@n\r\n", add_commas(heal))


@ported("do_shell")
def do_shell(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_arlian(ch):
        send_to_char(g, ch, "You are not capable of doing that!\r\n")
        return
    if char_get_sex(ch) == SEX_FEMALE:
        send_to_char(g, ch, "Sorry, you can't do that.\r\n")
        return
    if char_aff_flagged(ch, aff_flag.shell):
        act(
            g,
            "@mYou quickly absorb the armor carapace covering your body back inside.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@M$n's@m armored carapce retreats back to its original size.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_aff_set(ch, aff_flag.shell, False)
        return
    if getCurST(g, ch) < getMaxST(g, ch) * 0.2:
        send_to_char(g, ch, "You do not have enough stamina to grow your armored carapace.@n\r\n")
        return
    if axion_dice(g, 0) > char_get_aff_abils_con(ch) + rand_number(g, 1, 10):
        act(
            g,
            "@mYou crouch down and begin to focus on your body's carapace cells encouraging them to multiply! However your control is lacking and you ultimately fail to grow your armor very much.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@M$n@m crouches down and seems to strain for a moment before giving up and resuming $s normal stance.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        return
    act(
        g,
        "@mYou crouch down and begin to focus on your body's carapace cells, encouraging them to multiply! Very quickly millions of new carapace cells have been born and your armored carapace extends over all parts of your body!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@M$n@m crouches down and after a few moments of straining $s body's carapace armor starts to grow thicker and extends to cover all parts of $s body!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    decCurSTPercent(g, ch, 0.2, 0)
    char_aff_set(ch, aff_flag.shell, True)


@ported("do_liquefy")
def do_liquefy(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_majin(ch):
        send_to_char(
            g, ch, "You are not capable of liquefying yourself right now. Try finding a giant blender maybe?\r\n"
        )
        return

    if char_aff_flagged(ch, aff_flag.liquefied):
        act(
            g,
            "@MSuddenly large chunks of goo start to hover up slowly. These very same chunks quickly begin to fly into each other, piling on as the ball of goo grows. Suddenly @m$n@M emerges as the ball of goo takes $s shape!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        act(
            g,
            "@MYou begin to pull the liquid chunks of your body together. Those chunks hover upward and merge into each other until a large ball of goo is formed. Slowly your body emerges as the pieces of your body take on their old form!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        char_aff_set(ch, aff_flag.liquefied, False)
        char_set_wait(ch, PULSE_3SEC)
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg:
        send_to_char(g, ch, _LIQUEFY_SYNTAX)
        return
    if getCurKI(g, ch) < _liquefy_cost(g, ch):
        send_to_char(g, ch, "You do not have enough ki to manage this level of body control!\r\n")
        return

    if str_eq_nocase(arg, "explode"):
        _liquefy_explode(g, ch, arg2)
        return
    if not str_eq_nocase(arg, "hide"):
        send_to_char(g, ch, _LIQUEFY_SYNTAX)
        return
    _let_go(g, ch)
    if axion_dice(g, 0) > char_get_level(ch):
        _liquefy_fumble(g, ch)
        return
    act(
        g,
        "@MYour body starts to become loose and sag. It continues to droop down until it begins to run down like a river of goo flowing from where your body was.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@m$n@M's body starts to become loose and sag. Much of $s body begins to pour down and scatter around as pools of goo.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    decCurKI(g, ch, int(_liquefy_cost(g, ch)), 0)
    char_aff_set(ch, aff_flag.liquefied, True)


@ported("do_lifeforce")
def do_lifeforce(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Syntax: life (0 - 99)\n0 is off.\r\n")
        return

    setting = parse_int(arg)
    if setting > 99:
        send_to_char(g, ch, "Syntax: life (1 - 99)\n{} isn't an acceptable percent.\r\n", add_commas(setting))
        return
    if setting <= 0:
        send_to_char(
            g,
            ch,
            "Your will just isn't in the fight, huh?\nYou will not use up life force to maintain your PL period.\r\n",
        )
        char_set_lifeperc(ch, 0)
        return
    send_to_char(g, ch, "Your life force will automatically kick in at {:d}% of your optimal PL.\r\n", setting)
    char_set_lifeperc(ch, setting)


@ported("do_defend")
def do_defend(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        defending = char_get_defending(g, ch)
        if defending is None:
            send_to_char(g, ch, "Defend who?\r\n")
            return
        act_triple(
            g,
            act_msgs(
                "@YYou stop defending @y$N@Y.@n",
                "@y$n@Y stops defending you.@n",
                "@y$n@Y stops defending @y$N@Y.@n",
                True,
            ),
            ch,
            None,
            defending,
        )
        char_set_defender(defending, None)
        char_set_defending(ch, None)
        return

    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "You can't seem to find that person.\r\n")
    if reject(vict, g, ch):
        return
    if vict is ch:
        send_to_char(g, ch, "Well hopefully you are smart enough to defend yourself.\r\n")
        return
    act_triple(
        g,
        act_msgs(
            "@YYou start defending @y$N@Y.@n",
            "@y$n@Y starts defending you.@n",
            "@y$n@Y starts defending @y$N@Y.@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    # Each has only one, so whoever was paired with these two is let go, and told.
    defending = char_get_defending(g, ch)
    if defending is not None:
        if defending is not vict:
            act(g, "@y$n@Y stops defending you.@n", False, ch, None, defending, act_target(act_to.vict))
        char_set_defender(defending, None)
    defender = char_get_defender(g, vict)
    if defender is not None:
        if defender is not ch:
            act(
                g,
                "@YYou are no longer defending @y$n@Y. Someone else has taken over.@n",
                False,
                vict,
                None,
                defender,
                act_target(act_to.vict),
            )
        char_set_defending(defender, None)
    char_set_defender(vict, ch)
    char_set_defending(ch, vict)


@ported("do_scry")
def do_scry(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    cost = 2000

    if not str_eq_nocase(char_get_name(ch), "Galeos"):
        send_to_char(g, ch, "You do not know how to perform that technique.\r\n")
        return
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Syntax: scry (target)\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "Who are you using Oracle Scry on?\r\n")
    if reject(vict, g, ch):
        return
    if vict is ch:
        send_to_char(g, ch, "You can't do that to yourself!\r\n")
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "No using this on mobs!\r\n")
        return
    if char_get_practice_points(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough PS to Oracle Scry!\r\n")
        return

    reveal_hiding(g, ch, 0)
    act_triple(g, act_msgs(
        "@GYou focus your mind and begin to allow the flood of images and energy to roar through your mind. You then allow those thoughts to make their way into the mind of @c$N@G. You can hardly comprehend the vastness of the information flooding in, yet still glimpse bits and pieces of your own destiny.@n",
        "@GYou see @C$n@G begin to focus, and then without warning, your mind is flooded painfully with images, energy and information. The data streams in a mad torrent through your psyche, and just when you think snapping is possible, the voice of @C$n@G comes to you and eases and guides you. You see images of potential futures, information not yet known, knowledge yet undiscovered. Though you could not fully  grasp what is to come, you feel more prepared at facing the unknown.@n",
        "@C$n@W appears to be performing some sort of ritual or something with @c$N@W.@n", True), ch, None, vict)  # fmt: skip
    boost = int(char_get_aff_abils_intel(ch) * 0.5)
    gainBasePL(vict, int((getBasePL(vict) * 0.01) * boost), False)
    gainBaseKI(vict, int((getBaseKI(vict) * 0.01) * boost), False)
    gainBaseST(vict, int((getBaseST(vict) * 0.01) * boost), False)

    send_to_char(
        g,
        vict,
        "Your Powerlevel, Ki, and Stamina have improved drastically! On top of that your Intelligence and Wisdom have improved permanantly!\r\n",
    )
    char_set_real_abils_intel(vict, char_get_real_abils_intel(vict) + 2)
    char_set_real_abils_wis(vict, char_get_real_abils_wis(vict) + 2)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) - cost)
    if char_get_level(ch) >= 100:
        gainBaseAllPercent(ch, 0.025, True)
        send_to_char(g, ch, "Your Powerlevel, Ki, and Stamina have improved!\r\n")
        return
    send_to_char(g, ch, "@D[@mPractice Sessions@D:@R -2000@D]@n\r\n")
    needed = level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch)
    if needed > 0:
        char_set_exp(ch, char_get_exp(ch) + needed)
        send_to_char(g, ch, "The remaining experience needed for your next level up has been gained!@n\r\n")
    else:
        send_to_char(g, ch, "Due to already having enough experience to level up you gain no expereince.\r\n")


def ash_burn(g: GameWorld, ch: char_data | None) -> None:
    """The burning ash clouds in ch's room choke and blind them (the heartbeat's)."""
    if ch is None or char_get_in_room(ch) is None:
        return
    for obj in room_contents(g, char_get_in_room(ch)):
        if obj_get_vnum(g, obj) != obj_vnum(1306) or axion_dice(g, 0) <= char_get_aff_abils_con(ch):
            continue
        if not char_is_android(ch) and not char_is_demon(ch) and not char_is_icer(ch):
            reveal_hiding(g, ch, 0)
            decCurST(g, ch, int(((getMaxST(g, ch) * 0.005) + 20) * obj_get_cost(obj)), 0)
            act(
                g,
                "@RYou choke on the the burning hot @Da@Ws@wh@Dc@Wl@wo@Du@Wd@R!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@r$n@R chokes on the burning hot @Da@Ws@wh@Dc@Wl@wo@Du@Wd@R!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        if (
            not char_is_android(ch)
            and not char_is_demon(ch)
            and not char_is_npc(ch)
            and not char_plr_flagged(ch, player_flag.eyec)
            and not char_aff_flagged(ch, aff_flag.blind)
        ):
            reveal_hiding(g, ch, 0)
            act(
                g,
                "@DYour eyes sting from the hot ash! You can't see!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(g, "@r$n@D eyes appear to have been hurt by the ash!@n", True, ch, None, None, act_target(act_to.room))
            assign_affect(g, ch, aff_flag.blind, SKILL_SOLARF, 1, 0, 0, 0, 0, 0, 0)


@ported("do_ashcloud")
def do_ashcloud(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_demon(ch):
        send_to_char(g, ch, "You are not trained in the use of ash and fire!\r\n")
        return
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Syntax: ashcloud (1 | 2 | 3)\r\n")
        return

    ash = None  # the last carried
    for obj in char_inventory(g, ch):
        if obj_get_vnum(g, obj) == obj_vnum(1305):
            ash = obj
    if any(obj_get_vnum(g, obj) == obj_vnum(1306) for obj in room_contents(g, char_get_in_room(ch))):
        send_to_char(
            g, ch, "You can not pile more ash into the air without causing it to clump together and settle.\r\n"
        )
        return
    if ash is None:
        send_to_char(g, ch, "You do not have any ash!\r\n")
        return
    level = parse_int(arg)
    if level < 1 or level > 3:
        send_to_char(g, ch, "Syntax: ashcloud (1 | 2 | 3)\r\n")
        return
    intel_mult, ki_share, timer, thickness, aftershock = _ASH_SIZES[level - 1]

    cost = int((getMaxKI(g, ch) * ki_share) + (char_get_aff_abils_intel(ch) * intel_mult))
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki!\r\n")
        return
    if room_sunken(g, char_get_in_room(ch)):
        send_to_char(g, ch, "You can not create an ashcloud here, because it is too wet.\r\n")
        return
    if room_sect(g, char_get_in_room(ch)) == SECT_SPACE:
        send_to_char(g, ch, "You can not create an ashcloud in space.\r\n")
        return
    if char_get_aff_abils_intel(ch) < axion_dice(g, -10):
        reveal_hiding(g, ch, 0)
        act(
            g,
            "@RYou take a handful of ashes, and when you go to blow flames at it you lose focus. The ashes are blown from your hands by your huge gust of breath.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@r$n@R takes a handful of ashes from $s belongings and blows it out of $s hands with a strong gust of air. @YStrange.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        extract_obj(g, ash)
        decCurKI(g, ch, cost, 0)
        return
    reveal_hiding(g, ch, 0)
    decCurKI(g, ch, cost, 0)
    act(
        g,
        "@RYou take a handful of ashes and you create a fierce heat within your lungs. With the heat ready you breathe ki infused flames at the pile of ashes! The flames and ashes mix and fill the surrounding area with a hot burning ash!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@r$n@R takes a handful of ashes and $e breathes ki infused flames at the pile of ashes! The flames and ashes mix and fill the surrounding area with a hot burning ash!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    if aftershock:
        send_to_room(g, char_get_in_room(ch), aftershock)
    cloud = nn(read_object(g, obj_vnum(1306)))
    obj_to_room(g, cloud, char_get_in_room(ch))
    extract_obj(g, ash)
    obj_set_timer(cloud, timer)
    obj_set_cost(cloud, thickness)
    ash_burn(g, ch)


@ported("do_healglow")
def do_healglow(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not char_get_skill(ch, SKILL_HEALGLOW):
        send_to_char(g, ch, "You do not know how to perform that technique.\r\n")
        return

    vict = ch
    if arg:
        if char_get_skill(ch, SKILL_HEALGLOW) < 100:
            send_to_char(
                g,
                ch,
                "You can not target anyone except yourself unless you are a master of this technique.\nSyntax: healingglow\r\n",
            )
            return
        found = find_char(g, ch, search_target(arg), find_flag.char_room, "Nobody around by that name.\r\n")
        if reject(found, g, ch):
            return
        vict = found

    if char_aff_flagged(vict, aff_flag.healglow):
        send_to_char(
            g,
            ch,
            "You already have a healing glow surrounding your body.\r\n"
            if vict is ch
            else "They already have a healing glow surrounding their body.\r\n",
        )
        return
    if char_get_fighting(g, vict):
        send_to_char(g, ch, "You are too busy fighting!@n\r\n" if vict is ch else "They are too busy fighting!@n\r\n")
        return
    cost = int(getMaxKI(g, ch) * 0.5)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki. It requires at least 50% of your ki in cost.\r\n")
        return

    duration = int(char_get_skill(ch, SKILL_HEALGLOW) * 0.1)
    if vict is ch:
        act(
            g,
            "@CPlacing your hands on your body you begin to focus your energies. Slowly a strong blue glow glistens and shines across your skin!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C places $s hands on $s body. Slowly a strong blue glow glistens and shines across $s skin!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_aff_set(vict, aff_flag.healglow, True)
    else:
        act_triple(
            g,
            act_msgs(
                "@CPlacing your hands on @c$N's@C body you begin to focus your energies. Slowly a strong blue glow glistens and shines across $S skin!@n",
                "@c$n@C places $s hands on YOUR body. Slowly a strong blue glow glistens and shines across your skin!@n",
                "@c$n@C places $s hands on @c$N's@C body. Slowly a strong blue glow glistens and shines across $S skin!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        duration += rand_number(g, -2, 1)
    if duration <= 0:
        duration = 1
    assign_affect(g, vict, aff_flag.healglow, SKILL_HEALGLOW, duration, 0, 0, 0, 0, 0, 0)
    decCurKI(g, ch, cost, 0)


@ported("do_metamorph")
def do_metamorph(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Demon's lame skill"""
    if char_is_npc(ch):
        return
    if not know_skill(g, ch, SKILL_METAMORPH):
        return
    if char_get_alignment(ch) >= 51:
        send_to_char(g, ch, "Your heart is too pure to use that technique!\r\n")
        return

    cost = int(getMaxKI(g, ch) * 0.16)
    if char_aff_flagged(ch, aff_flag.metamorph):
        send_to_char(g, ch, "You are already surrounded by a dark aura!\r\n")
        return
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki. You need {}.\r\n", add_commas(cost))
        return

    chance, perc = axion_dice(g, 0), char_get_aff_abils_wis(ch) * 2
    if 60 < perc < 100:
        perc = 100
    elif perc < 100:
        perc += 10

    decCurKI(g, ch, cdiv(cost, 2), 0)
    if perc < chance:
        act(
            g,
            "@WYou focus your energies and prepare your @RDark Metamorphisis@W but screw up your focus!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@WA dark @Rred@W glow starts to surround @C$n@W, but it fades quickly.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        return
    act(
        g,
        "'@RDark@W...' An explosion of sanguine aura erupts over the surface of your body, your eyes darkening to a bleeding crimson. The flaring glow emanating from your body pronounces the shadows cast, a darkening umbrage that threatens a malicious promise. Fists clench tightly, muscles bulking as you hiss; You complete the transition, relaxing visibly, '...@RMetamorphosis@W'@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "'@RDark@W...' An explosion of sanguine aura erupts over the surface of @C$n@W's body, $s eyes darkening to a bleeding crimson. The flaring glow emanating from $s body pronounces the shadows cast, a darkening umbrage that threatens a malicious promise. Fists clench tightly, muscles bulking as $e hisses; $e completes the transition, relaxing visibly, '...@RMetamorphosis@W'@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    assign_affect(g, ch, aff_flag.metamorph, SKILL_METAMORPH, cdiv(char_get_aff_abils_intel(ch), 12), 0, 0, 0, 0, 0, 0)
    incCurHealthPercent(g, ch, 0.6, True)


@ported("do_shimmer")
def do_shimmer(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.arenawatch):
        char_prf_set(g, ch, pref_flag.arenawatch, False)
        char_set_arenawatch(ch, -1)
        send_to_char(g, ch, "You stop watching the arena action.\r\n")
    if not str_eq_nocase(char_get_name(ch), "Anubis"):
        send_to_char(g, ch, "You do not even know how to perform that skill!\r\n")
        return
    if char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "You are busy piloting a ship!\r\n")
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if opt_ge(char_get_in_room(ch), room_vnum(19800)) and opt_le(char_get_in_room(ch), room_vnum(19899)):
        send_to_char(g, ch, "@rYou are in a pocket dimension!@n\r\n")
        return
    if not arg:
        _shimmer_usage(g, ch)
        return

    cost = cdiv(getMaxKI(g, ch), 40)
    if getCurKI(g, ch) - cost < 0:
        send_to_char(g, ch, "You do not have enough ki to instantaneously move.\r\n")
        return

    perc, skill = axion_dice(g, 0), 100
    location = room_vnum(0)
    tar: char_data | None = None
    place = next((room for name, room in _SHIMMER_PLACES if str_eq_nocase(arg, name)), None)
    if place is not None:
        location = room_vnum(place)
    else:
        tar = get_char_vis(g, ch, search_target(arg), find_flag.char_world)
        if tar is None:
            send_to_char(g, ch, "@RThat target doesn't exist.@n\r\n")
            _shimmer_usage(g, ch)
            return

    if skill < perc or (char_get_fighting(g, ch) and rand_number(g, 1, 2) <= 1):
        if tar is ch:
            send_to_char(g, ch, _SHIMMER_SELF)
            return
        send_to_char(g, ch, "You prepare to move instantly but mess up the process and waste some of your ki!\r\n")
        decCurKI(g, ch, cost, 0)
        char_set_wait(ch, PULSE_2SEC)
        return

    reveal_hiding(g, ch, 0)
    char_set_wait(ch, PULSE_2SEC)
    if tar is None:
        decCurKI(g, ch, cost, 0)
        act(
            g,
            "@wYour body begins to fade away almost appearing ghost like, before a ripple passes through your image and your are gone in an instant!@n",
            True,
            ch,
            None,
            tar,
            act_target(act_to.actor),
        )
        act(
            g,
            "@w$n@w body begins to fade away almost appearing ghost like, before a ripple passes through $s image and $e is gone in an instant!@n",
            True,
            ch,
            None,
            tar,
            act_target(act_to.notvict),
        )
        handle_teleport(g, ch, None, location)
        return
    if tar is ch:
        send_to_char(g, ch, _SHIMMER_SELF)
        return
    if char_get_grappling(g, ch) and char_get_grappling(g, ch) is tar:
        send_to_char(g, ch, "You are already in the same room with them and are grappling with them!\r\n")
        return
    if char_get_admlevel(tar) > 0 and char_get_admlevel(ch) < 1:
        send_to_char(g, ch, "That immortal prevents you from reaching them.\r\n")
        return
    if room_flagged(g, char_get_in_room(tar), room_flag.noinstant):
        send_to_char(g, ch, "You can not go there as it is a protected area!\r\n")
        return
    grappling, drag, grappled = char_get_grappling(g, ch), char_get_drag(g, ch), char_get_grappled(g, ch)
    if (
        (grappling is not None and char_aff_flagged(grappling, aff_flag.spirit))
        or (drag is not None and char_aff_flagged(drag, aff_flag.spirit))
        or (grappled is not None and char_aff_flagged(grappled, aff_flag.spirit))
    ):
        send_to_char(g, ch, "You can not take the dead with you!\r\n")
        return

    decCurKI(g, ch, cost, 0)
    act_triple(
        g,
        act_msgs(
            "@wYour body begins to fade away almost appearing ghost like, before a ripple passes through your image and your are gone in an instant!@n",
            "@w$n@w appears in an instant out of nowhere right next to you!@n",
            "@w$n@w body begins to fade away almost appearing ghost like, before a ripple passes through $s image and $e is gone in an instant!@n",
            True,
        ),
        ch,
        None,
        tar,
    )
    char_plr_set(ch, player_flag.transmission, True)
    handle_teleport(g, ch, tar, room_vnum(0))


@ported("do_channel")
def do_channel(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_demon(ch) or char_get_skills_base(ch, SKILL_STYLE) < 40:
        send_to_char(g, ch, "You are not a Demon!\r\n")
        return

    cost = int(getMaxKI(g, ch) * 0.15)
    chance, skill = axion_dice(g, 0), char_get_skill(ch, SKILL_STYLE)
    if cost > getCurKI(g, ch):
        send_to_char(g, ch, "You do not have enough ki to channel with!\r\n")
        return

    ruby = next(
        (
            obj
            for obj in char_inventory(g, ch)
            if obj_get_vnum(g, obj) == obj_vnum(6600) and not obj_extra_flagged(obj, extra_flag.hot)
        ),
        None,
    )
    if ruby is None:
        send_to_char(g, ch, "You do not have any uncharged blood rubies.\r\n")
        return
    if room_get_geffect(g, char_get_in_room(ch)) <= 0:
        send_to_char(g, ch, "There is no lava here!\r\n")
        return

    if skill < chance:
        act(
            g,
            "@RAs you move your ki through the lava you begin to draw heat away from it into the ruby. You screw up the rate of heating though and cause the ruby to crumble to dust!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@RAs $n@R moves $s ki through the lava $e begins to draw heat away from it into a blood ruby. However $e screws up the rate of heating and causes the ruby to crumble to dust!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        extract_obj(g, ruby)
    else:
        act(
            g,
            "@RAs you move your ki through the lava you begin to draw heat away from it into the ruby. You do so at an even rate and end up with a glowing red hot blood ruby!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@RAs $n@R moves $s ki through the lava $e begins to draw heat away from it into a blood ruby. The ruby glows red hot as $e finishes the process of channeling the heat!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        room_set_geffect(g, char_get_in_room(ch), 0)
        obj_extra_set(ruby, extra_flag.hot, True)
    decCurKI(g, ch, cost, 0)
    char_set_wait(ch, PULSE_1SEC)


@ported("do_hydromancy")
def do_hydromancy(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_tsuna(ch) or char_get_skills_base(ch, SKILL_STYLE) <= 0:
        send_to_char(g, ch, "You know nothing about hydromancy!\r\n")
        return

    skill, chance = char_get_skills_base(ch, SKILL_STYLE), axion_dice(g, 0)
    cost = cdiv(getMaxKI(g, ch), 12) - (char_get_aff_abils_intel(ch) * char_get_level(ch))

    here = char_get_in_room(ch)
    if (
        room_get_geffect(g, here) >= 0
        and room_sect(g, here) != SECT_WATER_SWIM
        and room_sect(g, here) != SECT_WATER_NOSWIM
    ):
        if room_sect(g, here) != SECT_UNDERWATER:
            send_to_char(g, ch, "There is not sufficient water here.\r\n")
        else:
            send_to_char(g, ch, "There is too much water here to control!\r\n")
        return
    if cost <= 0:
        cost = 100
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to manipulate any water around you.\r\n")
        return
    if char_get_con_cooldown(ch) > 0:
        send_to_char(g, ch, "You must wait a short period before concentrating again.\r\n")
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg:
        _hydromancy_syntax(g, ch, "Syntax 1: hydromancy flood (direction)\r\n")
    elif str_eq_nocase(arg, "spike"):
        _hydromancy_spike(g, ch, skill, chance)
    elif str_eq_nocase(arg, "flood"):
        _hydromancy_flood(g, ch, arg2, skill, chance, cost)
    else:
        _hydromancy_syntax(g, ch, "Syntax 1: hydromancy (flood) (direction)\r\n")


@ported("do_kanso")
def do_kanso(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if not str_eq_nocase(char_get_name(ch), "Levanthoth"):  # NOT the right player
        send_to_char(g, ch, "You do not know how to perform that technique. \r\n")
        return

    arg, _ = take_arg(argument)
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "Perform Kanso Suru on who?\r\n")
    if reject(vict, g, ch):
        return
    if char_is_android(vict):
        send_to_char(g, ch, "Mechanical beings are not effected by this technique.\r\n")
        return
    if not can_kill(g, ch, vict, None, 0):
        return

    cost = cdiv(getMaxKI(g, ch), char_get_aff_abils_intel(ch))
    dice, skill, pdice = axion_dice(g, -5), char_get_aff_abils_intel(ch), axion_dice(g, 0)
    dam = rand_number(g, 1, 4)
    if char_get_aff_abils_wis(ch) > axion_dice(g, -5):  # Bonus based on wisdom
        dam += 1

    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki.\r\n")
        return
    if skill < dice:
        act_triple(
            g,
            act_msgs(
                "You close your eyes and focus, before bounding effortlessly toward $N. Closing the distance, you place your hands on $N's chest but nothing happens!\r\n",
                "$n closes $s eyes and bounds effortlessly towards you. Closing the distance, $e places $s hands on your chest but nothing happens!\r\n",
                "$n closes $s eyes and bounds toward $N. Smirking, $e puts $m hands on $N's chest but nothing seems to happen.\r\n",
                True,
            ),
            ch,
            None,
            vict,
        )
        decCurKI(g, ch, cost, 0)
        char_set_wait(ch, PULSE_2SEC)
        return

    act_triple(
        g,
        act_msgs(
            "You close your eyes and focus, before effortlessly bounding towards $N. Closing the distance, you smirk at $N and place your hands on their chest. Electricity flows into their body as you draw water out of their very cells!\r\n",
            "$n closes $s eyes and focuses, before effortlessly bounding toward you. Closing the distance, $e smirks and places both of $s hands on your chest. Electricity begins to pulse through your body and a great thirst takes hold, as if $n is drawing the water from your body!\r\n",
            "$n closes $s eyes, before effortlessly bounding toward $N. Closing the distance, $n smirks and places both $s hands on $N's chest. Electricity seems to pass from $n's body to $N's!\r\n",
            True,
        ),
        ch,
        None,
        vict,
    )
    decCurKI(g, ch, cost, 0)

    # The thirst moves from vict to ch
    char_set_conditions(g, vict, THIRST, max(char_get_conditions(g, vict, THIRST) - dam, 0))
    char_set_conditions(g, ch, THIRST, min(char_get_conditions(g, ch, THIRST) + dam, 48))
    incCurHealth(g, ch, int((getEffMaxPL(g, ch) * 0.01) * dam), True)
    char_set_wait(ch, PULSE_2SEC)

    if not is_affected(vict, aff_flag.hydrozap):  # Drop their AGL/CON if not already lowered
        send_to_char(g, vict, "@RYou feel less agile and your muscles ache!@n\r\n")
        assign_affect(g, vict, aff_flag.hydrozap, 0, -1, 0, -4, -4, 0, 0, 0)
        save_char(g, vict)
    if skill > pdice and not char_aff_flagged(vict, aff_flag.para):  # Paralyze them too
        act_triple(
            g,
            act_msgs(
                "@R$N@W is paralyzed by the attack!@n",
                "@RYou are paralyzed by the attack!@n",
                "@R$N@Wis paralyzed by the attack!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        af = affected_type()
        af.type = SKILL_PARALYZE
        af.duration = rand_number(g, 1, 3)
        af.modifier = 0
        af.location = APPLY_NONE
        af.bitvector = aff_flag.para
        affect_join(g, vict, af, False, False, False, False)


@ported("do_hayasa")
def do_hayasa(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not char_is_npc(ch) and not char_get_skill(ch, SKILL_HAYASA):
        send_to_char(g, ch, "You do not know how to perform this technique!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.hayasa):
        send_to_char(g, ch, "You are already focusing ki to continually speed up your movements.\r\n")
        return

    skill, prob = char_get_skill(ch, SKILL_HAYASA), axion_dice(g, 0)
    cost = cdiv(getMaxKI(g, ch), max(cdiv(skill, 2), 1))
    duration = 6 if skill >= 100 else 5 if skill >= 80 else 4 if skill >= 50 else 3 if skill >= 25 else 2

    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki.\r\n")
        return
    decCurKI(g, ch, cost, 0)
    if skill < prob:
        act(
            g,
            "@CYou close your eyes for a brief moment and focus your ki around your body as a soft blue glow. The glow disappears though as you fail to maintain the effect...@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C closes $s eyes for a brief moment and a soft blue glow begins to form around $s body. The glow disappears a second later though and $e frowns.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        af = affected_type()
        af.type = SPELL_HAYASA
        af.duration = duration
        af.modifier = 0
        af.location = APPLY_NONE
        af.bitvector = aff_flag.hayasa
        affect_join(g, ch, af, False, False, False, False)
        char_set_speedboost(ch, int(char_get_speedcalc(g, ch) * 0.5))
        reveal_hiding(g, ch, 0)
        act(
            g,
            "@CYou close your eyes for a brief moment and focus your ki around your body as a soft blue glow. All your movements are faster now!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C closes $s eyes for a brief moment and a soft blue glow begins to form around $s body. The glow pulsates gently as $e opens his eyes and smiles.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    improve_skill(g, ch, SKILL_HAYASA, 1)
    char_set_wait(ch, PULSE_2SEC)


@ported("do_ensnare")
def do_ensnare(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not know_skill(g, ch, SKILL_ENSNARE):
        return

    obj = next(
        (o for o in char_inventory(g, ch) if valid_silk(g, o) and not obj_extra_flagged(o, extra_flag.forged)), None
    )
    if obj is None:
        send_to_char(g, ch, "You do not have a bundle of silk to ensnare an opponent with!\r\n")
        return

    prob, perc = char_get_skill(ch, SKILL_ENSNARE), axion_dice(g, 0)
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Syntax: ensnare (target)\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "Who are you trying to target with ensnare?\r\n")
    if reject(vict, g, ch):
        return
    if char_aff_flagged(vict, aff_flag.ensnared):
        send_to_char(g, ch, "They are already ensnared!\r\n")
        return
    if not char_has_arms(g, vict):
        send_to_char(g, ch, "They don't have arms to ensnare!\r\n")
        return

    vict_zanzoken, ch_zanzoken = char_aff_flagged(vict, aff_flag.zanzoken), char_aff_flagged(ch, aff_flag.zanzoken)
    if prob <= perc:
        outcome = _SNARE_FUMBLED
    elif vict_zanzoken and not ch_zanzoken:
        outcome = _SNARE_ZANZOKENED
    elif vict_zanzoken:
        outcome = _SNARE_BOTH_ZANZOKEN_MISS if _outpaced(g, ch, vict) else _SNARE_BOTH_ZANZOKEN_HIT
    elif ch_zanzoken:
        outcome = _SNARE_ZANZOKEN_HIT
    else:
        outcome = _SNARE_DODGED if _outpaced(g, ch, vict) else _SNARE_HIT

    act_triple(g, outcome.msgs, ch, None, vict)
    extract_obj(g, obj)
    if outcome.ensnares:
        char_aff_set(vict, aff_flag.ensnared, True)
    char_set_wait(ch, PULSE_3SEC)
    improve_skill(g, ch, SKILL_ENSNARE, 0)
    if outcome.vict_zanzoken_spent:
        char_aff_set(vict, aff_flag.zanzoken, False)
    if outcome.ch_zanzoken_spent:
        char_aff_set(ch, aff_flag.zanzoken, False)


@ported("do_adrenaline")
def do_adrenaline(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Let's an Arlian trade Stamina for either PL or Ki"""
    bio_arlian = char_is_bio(ch) and (char_get_genome(ch, 0) == 6 or char_get_genome(ch, 1) == 6)
    if not char_is_arlian(ch) and not bio_arlian:
        send_to_char(g, ch, "You are not an arlian and do not possess this ability\r\n")
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: adrenaline (pl or ki) (percent)\r\nExample: adrenaline pl 10\r\n")
        return
    if parse_int(arg2) < 0 or parse_int(arg2) > 100:
        send_to_char(g, ch, "The percent must be between 1 and 100%.\r\n")
        return

    percent = parse_int(arg2) * 0.01
    if getCurST(g, ch) - (getBasePL(ch) * percent) < 0:  # quirk: measured against base PL, though stamina is traded
        send_to_char(g, ch, "You do not have enough stamina to trade for adrenaline!\r\n")
        return

    trade = int(getBaseST(ch) * percent)
    if str_eq_nocase(arg, "pl"):
        act(
            g,
            "@GYou focus your mind and begin to overwork your powerful adrenal glands and your wounds begin to heal!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n@G seems to concentrate and $s wounds begin to heal!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        if getCurPL(g, ch) + trade > getEffMaxPL(g, ch):
            send_to_char(g, ch, "Some of your stamina was wasted because your powerlevel maxed out.\r\n")
        incCurHealth(g, ch, trade, True)
        decCurST(g, ch, trade, 0)
    elif str_eq_nocase(arg, "ki"):
        act(
            g,
            "@GYou focus your mind and begin to overwork your powerful adrenal glands and you feel your ki replenish!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@g$n@G seems to concentrate and $e appears energized!@n", True, ch, None, None, act_target(act_to.room))
        if getCurKI(g, ch) + trade > getMaxKI(g, ch):
            send_to_char(g, ch, "Some of your stamina was wasted because your ki maxed out.\r\n")
        incCurKI(g, ch, trade, True)
        decCurST(g, ch, trade, 0)
    # quirk: anything else says nothing


@ported("do_fireshield")
def do_fireshield(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """This allows a player to cover their body in a shield of fire."""
    if not know_skill(g, ch, SKILL_FIRESHIELD):
        return
    if char_aff_flagged(ch, aff_flag.fireshield):
        send_to_char(g, ch, "You are already covered in a fireshield!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.sanctuary):
        send_to_char(g, ch, "You are covered in a barrier!\r\n")
        return
    if room_sunken(g, char_get_in_room(ch)):
        send_to_char(g, ch, "There is way too much water here!\r\n")
        return
    cost = int(getMaxKI(g, ch) * 0.03)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki!\r\n")
        return

    skill, prob = init_skill(g, ch, SKILL_FIRESHIELD), axion_dice(g, 0)
    if skill <= prob:
        act(
            g,
            "@WYou hold your hands up in front of you on either side and try to summon defensive @rf@Rl@Ya@rm@Re@Ys@W to cover your body. Yet you screw up and the technique fails!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@W holds $s hands up in front of $m on either side and tries to summon defensive @rf@Rl@Ya@rm@Re@Ys@W to cover $s body. Yet $e seems to screw up and the technique fails!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        improve_skill(g, ch, SKILL_FIRESHIELD, 0)
        decCurKI(g, ch, cost, 0)
        return
    act(
        g,
        "@WYou hold your hands up in front of you on either side and try to summon defensive @rf@Rl@Ya@rm@Re@ys@W to cover your body. The ki you have gathered pours out of your body and creates intense black @rf@Rl@Ya@rm@Re@Ys@W that cover your entire body in a protective layer!",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@c$n@W holds $s hands up in front of $m on either side and tries to summon defensive @rf@Rl@Ya@rm@Re@ys@W to cover $s body. The ki $e has gathered pours out of $s body and creates intense black @rf@Rl@Ya@rm@Re@Ys@W that cover $s entire body in a protective layer!",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    improve_skill(g, ch, SKILL_FIRESHIELD, 0)
    decCurKI(g, ch, cost, 0)
    char_aff_set(ch, aff_flag.fireshield, True)


@ported("do_warppool")
def do_warppool(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """This allows a player to warp from one ocean/sea to another."""
    if char_is_npc(ch):
        return
    if not know_skill(g, ch, SKILL_WARP):
        return
    if char_get_grappling(g, ch) or char_get_grappled(g, ch):
        send_to_char(g, ch, "You are grappling with someone!\r\n")
        return
    if char_get_absorbing(g, ch) or char_get_absorbby(g, ch):
        send_to_char(g, ch, "You are struggling with someone!\r\n")
        return
    if char_get_sits(g, ch):
        send_to_char(g, ch, "You should get up first.\r\n")
        return

    perc = char_get_skill(ch, SKILL_WARP)
    cost = cdiv(getMaxKI(g, ch), 20)
    prob = axion_dice(g, 0)
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(
            g, ch, "What planet are you wanting to warp to?\n[ earth | frigid | kanassa | namek | aether ]\r\n"
        )
        return
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to perform the technique.\r\n")
        return
    if not _at_sea(g, char_get_in_room(ch)):
        send_to_char(g, ch, "You must be on or in a sea or ocean for warp pool to work.\r\n")
        return

    sea = next((s for s in _WARP_SEAS if str_eq_nocase(s[0], arg)), None)
    if sea is None:
        send_to_char(
            g,
            ch,
            "That is not an acceptable choice. It must be a planet with a large body of water.\n[ earth | frigid | kanassa | namek | aether ]\r\n",
        )
        return
    _, flag, already, room = sea
    if room_flagged(g, char_get_in_room(ch), flag):
        send_to_char(g, ch, already)
        return

    if prob > perc:
        act(
            g,
            "@CYou reach your hand out and begin to swirl nearby water with it. At the same time you release ki into the water and focus your mind on sensing out the distant body of water you wish to travel to. You lose your concentration and the ritual fails!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C reaches $s hand out and begins to swirl nearby water with it. The water that is being swirled begins to glow @wbright@B blue@C and has a distinct separation from the rest of the waters. Suddenly a puzzled look comes across @c$n's @Cface and the water returns to normal.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurKI(g, ch, cost, 0)
        improve_skill(g, ch, SKILL_WARP, 1)
        return
    act(
        g,
        "@CYou reach your hand out and begin to swirl nearby water with it. At the same time you release ki into the water and focus your mind on sensing out the distant body of water you wish to travel to. As you complete the ritual you connect the water you disturbed with the water you envisioned and warp between the two points!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@c$n@C reaches $s hand out and begins to swirl nearby water with it. The water that is being swirled begins to glow @wbright@B blue@C and has a distinct separation from the rest of the waters. Suddenly @c$n@C vanishes into this water! A moment later the waters return to normal.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    improve_skill(g, ch, SKILL_WARP, 1)
    char_from_room(g, ch)
    char_to_room(g, ch, room_vnum(room))
    act(
        g,
        "@CSuddenly a large whirlpool of flashing water begins to form nearby. After a few seconds @c$n@C pops out of the center of the pool! The water then return to normal a moment laterr...@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    decCurKI(g, ch, cost, 0)


@ported("do_obstruct")
def do_obstruct(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """This allows a player to block off the exit of a room"""
    if char_is_npc(ch):
        return
    if not know_skill(g, ch, SKILL_HYOGA_KABE):
        return
    if room_flagged(g, char_get_in_room(ch), room_flag.peaceful):
        send_to_char(g, ch, "You can not use this in such a peaceful area.\r\n")
        return
    if room_sect(g, char_get_in_room(ch)) == SECT_SPACE or room_flagged(g, char_get_in_room(ch), room_flag.space):
        send_to_char(g, ch, "You can not wall off the vastness of space.\r\n")
        return
    if room_sect(g, char_get_in_room(ch)) == SECT_FLYING:
        send_to_char(g, ch, "You can not create gravity defying glacial walls.\r\n")
        return

    skill = char_get_skill(ch, SKILL_HYOGA_KABE)
    prob = axion_dice(g, 0)
    cost = int(cdiv(getMaxKI(g, ch), max(skill, 1)) * 2.5)
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(
            g,
            ch,
            "What direction are you wanting to block off?\n[ N | E | S | W | NE | NW | SE | SW | U | D | I | O ]\r\n",
        )
        return
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to perform the technique.\r\n")
        return
    side = next((s for s in _WALL_SIDES if str_eq_nocase(s[0], arg)), None)
    if side is None:
        send_to_char(
            g, ch, "That is not an acceptable direction.\n[ N | E | S | W | NE | NW | SE | SW | U | D | I | O ]\r\n"
        )
        return
    _, dir_, dir2 = side

    if char_get_exit(g, ch, dir_) is None:
        send_to_char(g, ch, "That direction does not exist here.\r\n")
        return
    if skill < prob:
        act(
            g,
            "@CYou channel your ki and start to create a wall of water, but lose your concentration and the water promptly disappears.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C channels $s ki and starts to create a wall of water, but loses $s concentration and the water promptly disappears.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurKI(g, ch, cost, 0)
        improve_skill(g, ch, SKILL_HYOGA_KABE, 0)
        return
    newroom = nn(room_get_dir_option(g, char_get_in_room(ch), dir_)).to_room
    if room_flagged(g, newroom, room_flag.peaceful):
        send_to_char(g, ch, "You can not block off a peaceful area.\r\n")
        return

    # A wall already there, facing this way, is melted instead
    wall = next(
        (
            obj
            for obj in room_contents(g, newroom)
            if obj_get_vnum(g, obj) == obj_vnum(79) and obj_get_cost(obj) == dir2
        ),
        None,
    )
    if wall is not None:
        act(
            g,
            "@CYou place your hands on the glacial wall and concentrate. You unfreeze the wall and evaporate the water effortlessly.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C places $s hands on the glacial wall and concentrates. Suddenly the wall melts and then evaporates!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurKI(g, ch, cdiv(cost, 2), 0)
        extract_obj(g, wall)
        return

    far_side = nn(read_object(g, obj_vnum(79)))
    obj_to_room(g, far_side, newroom)
    near_side = nn(read_object(g, obj_vnum(79)))
    obj_to_room(g, near_side, char_get_in_room(ch))

    strength = int(
        (((char_get_aff_abils_intel(ch) * skill) * char_get_aff_abils_wis(ch)) * 20) + (getMaxKI(g, ch) * 0.001)
    )
    for times in (20, 15, 10, 5, 2):
        if strength > getEffMaxPL(g, ch) * times:
            strength = getEffMaxPL(g, ch) + cdiv(strength, times)
            break

    obj_set_cost(far_side, dir2)
    obj_set_weight(far_side, strength)
    obj_set_cost(near_side, dir_)
    obj_set_weight(near_side, strength)
    obj_set_fellow_wall(far_side, near_side)
    obj_set_fellow_wall(near_side, far_side)
    act(
        g,
        "@CYou concentrate and channel your ki. A wall of water starts to form in such a way to block off the direction of your choice. As the wall becomes complete it freezes solid by your will!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@c$n@C concentrates and channels $s ki. A wall of water starts to form in such a way to block off one of the directions of this area. As the wall becomes complete it freezes solid by @c$n's@C will!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    send_to_room(
        g,
        newroom,
        str_format(
            "@cA wall of water forms slowly upward blocking off the {} direction. This wall of water then freezes instantly once it stops growing.@n\r\n",
            dirs[dir2],
        ),
    )
    improve_skill(g, ch, SKILL_HYOGA_KABE, 0)
    decCurKI(g, ch, cost, 0)


@ported("do_dimizu")
def do_dimizu(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """This allows a player to flood a room."""
    if char_is_npc(ch):
        return
    if not know_skill(g, ch, SKILL_DIMIZU):
        return

    skill = char_get_skill(ch, SKILL_DIMIZU)
    prob = axion_dice(g, 0)
    here = char_get_in_room(ch)

    if room_get_geffect(g, here) < 0:
        act(
            g,
            "@CYou concentrate and distabilie the water, separating the hydrogen and oxygen. The gases dissipate quickly.",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C concentrates and the water filling the area seems to shudder. Suddenly the water begins to evaporate as the hydrogen and oxygen are separated.",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        room_set_geffect(g, here, 0)
        char_set_wait(ch, PULSE_1SEC)
        return
    if room_sect(g, here) == SECT_UNDERWATER:
        send_to_char(g, ch, "The area is already underwater!\r\n")
        return
    if room_sect(g, here) == SECT_SPACE or room_flagged(g, here, room_flag.space):
        send_to_char(g, ch, "You can't flood space!\r\n")
        return
    if getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 12):
        send_to_char(g, ch, "You do not have enough ki to perform the technique.\r\n")
        return
    if skill < prob:
        act(
            g,
            "@CYou gather your ki and concentrate on creating water from it. Water begins to flow upward around the entire area, but you lose your concentration and it all goes flooding away!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@C gathers $s ki and concentrates on creating water from it. Water begins to flow upward around the entire area, but $e loses $s concentration and all the water goes flooding away!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurKI(g, ch, cdiv(getMaxKI(g, ch), 12), 0)
        improve_skill(g, ch, SKILL_DIMIZU, 0)
        return
    act(
        g,
        "@CYou gather your ki and concentrate on creating water from it. Water begins to flow upward around the entire area. You form the water into a perfect cube with barely any ripples in its walls. It will maintain this form for a while.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@c$n@C gathers $s ki and concentrates on creating water from it. Water begins to flow upward around the entire area. @c$n@C forms the water into a perfect cube with barely any ripples in its walls. It appears the water will maintain this form for a while.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    decCurKI(g, ch, cdiv(getMaxKI(g, ch), 12), 0)
    room_set_geffect(g, here, -3)
    improve_skill(g, ch, SKILL_DIMIZU, 0)


@ported("do_beacon")
def do_beacon(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Allows a player to place a "beacon" on a room they want to return to if they revive from death."""
    if char_is_npc(ch):
        return
    if char_aff_flagged(ch, aff_flag.spirit):
        send_to_char(g, ch, "You are dead. You can not stake out a room to return to upon revival.\r\n")
        return
    if opt_ge(char_get_in_room(ch), room_vnum(0)) and opt_le(char_get_in_room(ch), room_vnum(14)):
        send_to_char(g, ch, "You can not stake out an immortal room to be revived in.\r\n")
        return
    send_to_char(g, ch, "You stake out the room you are in and will return to it if you die and are revived.\r\n")
    char_set_droom(ch, char_get_in_room(ch))
