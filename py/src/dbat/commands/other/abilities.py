"""Racial and special abilities, as libs/dbat/src/commands/other/abilities.cpp (split from act.other.c): willpower,
infuse, paralyze, taisha, kuraiiro, candy, future, suppress, hasshuken, implant, fury, majinize, spit, absorb,
regenerate, kaioken, zanzoken, eyec, solar flare, heal, barrier, instant transmission, transform, aid and aura.

Starting a fight (set_fighting) or a death (die) raises until fighting is ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass
from typing import NoReturn

from dbat.commands.act_movement import handle_teleport
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import acmd, ported
from dbat.consts import (
    APPLY_NONE,
    BONUS_ARROGANT,
    BONUS_DULL,
    BONUS_HEALER,
    BONUS_INSOMNIAC,
    BONUS_SLOW,
    POS_SLEEPING,
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    SKILL_ABSORB,
    SKILL_AQUA_BARRIER,
    SKILL_BARRIER,
    SKILL_CONCENTRATION,
    SKILL_FIRST_AID,
    SKILL_FOCUS,
    SKILL_HASSHUKEN,
    SKILL_HEAL,
    SKILL_INFUSE,
    SKILL_INSTANTT,
    SKILL_KAIOKEN,
    SKILL_KURA,
    SKILL_PARALYZE,
    SKILL_REGENERATE,
    SKILL_SENSE,
    SKILL_SOLARF,
    SKILL_SPIT,
    SKILL_TAISHA,
    SKILL_ZANZOKEN,
    SPELL_PARALYZE,
    act_to,
    aff_flag,
    aura_types,
    extra_flag,
    find_flag,
    mob_flag,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.db.players.pfile import save_char
from dbat.dg.dg_comm import send_to_zone
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_absorbs,
    char_get_admlevel,
    char_get_aff_abils_intel,
    char_get_aff_abils_wis,
    char_get_alignment,
    char_get_aura,
    char_get_bonuses,
    char_get_boosts,
    char_get_charge,
    char_get_con_cooldown,
    char_get_exp,
    char_get_fighting,
    char_get_fury,
    char_get_grappled,
    char_get_grappling,
    char_get_id,
    char_get_in_room,
    char_get_kaioken,
    char_get_limb_condition,
    char_get_majinize,
    char_get_majinizer,
    char_get_master,
    char_get_position,
    char_get_practice_points,
    char_get_race,
    char_get_real_abils_cha,
    char_get_real_abils_intel,
    char_get_starphase,
    char_get_suppression,
    char_set_absorbby,
    char_set_absorbing,
    char_set_absorbs,
    char_set_arenawatch,
    char_set_barrier,
    char_set_boosts,
    char_set_charge,
    char_set_con_cooldown,
    char_set_exp,
    char_set_fury,
    char_set_limb_condition,
    char_set_majinize,
    char_set_majinizer,
    char_set_position,
    char_set_practice_points,
    char_set_real_abils_cha,
    char_set_real_abils_intel,
    char_set_suppression,
    char_set_wait,
    getBaseKI,
    getBasePL,
    getBaseST,
)
from dbat.entities.affect import affect_join
from dbat.entities.character_utils import (
    apply_kaioken,
    assign_affect,
    can_kill,
    char_aff_flagged,
    char_aff_set,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_speedi,
    char_is_android,
    char_is_bio,
    char_is_halfbreed,
    char_is_hoshijin,
    char_is_humanoid,
    char_is_icer,
    char_is_kanassan,
    char_is_majin,
    char_is_nail,
    char_is_namek,
    char_is_npc,
    char_is_saiyan,
    char_is_transformed,
    char_mob_set,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_prf_set,
    check_skill,
    decCurKI,
    decCurKIPercent,
    decCurLF,
    decCurLFPercent,
    decCurST,
    gainBaseKI,
    gainBasePL,
    gainBasePLPercent,
    gainBaseST,
    getCurKI,
    getCurLF,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxHealth,
    getMaxKI,
    getMaxLF,
    getMaxPLTrans,
    getMaxST,
    improve_skill,
    incCurHealth,
    incCurKI,
    incCurLF,
    incCurLFPercent,
    incCurST,
    init_skill,
    is_affected,
    is_soft_cap,
    know_skill,
    limb_ok,
    loseBasePL,
    null_affect,
    read_sense_memory,
    remove_affect,
    remove_kaioken,
    restoreHealth,
    reveal_hiding,
    send_to_char,
    send_to_imm,
    trans_req,
)
from dbat.entities.extract import extract_obj
from dbat.entities.iterate import char_inventory, room_people
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import add_unique_id, obj_get_vnum, read_object
from dbat.entities.relocate import obj_from_char, obj_to_char
from dbat.entities.room_utils import room_flagged, room_get_gravity, room_get_light, room_set_flag, room_set_light
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.olc.genzon import find_zone_by_thing
from dbat.structs import GameWorld, affected_type, char_data, obj_data, obj_vnum, room_vnum
from dbat.systems.broadcast import send_to_scouter, send_to_sense
from dbat.systems.class_ import level_exp
from dbat.systems.races import (
    race_can_revert,
    race_can_transform,
    race_check_can_transform,
    race_check_trans_unlock,
    race_current_form,
    race_display_forms,
    race_display_trans_req,
    race_echo_revert,
    race_echo_transform,
    race_find_form,
    race_flag_to_tier,
    race_has_noisy_transformations,
)
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, int32, nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, parse_int, str_eq_nocase
from dbat.vnum import opt_ge, opt_le, raw_or_none

__all__ = [
    "do_absorb",
    "do_aid",
    "do_aura",
    "do_barrier",
    "do_candy",
    "do_eyec",
    "do_fury",
    "do_future",
    "do_hass",
    "do_heal",
    "do_implant",
    "do_infuse",
    "do_instant",
    "do_kaioken",
    "do_kura",
    "do_majinize",
    "do_paralyze",
    "do_regenerate",
    "do_solar",
    "do_spit",
    "do_suppress",
    "do_taisha",
    "do_transform",
    "do_willpower",
    "do_zanzoken",
]


def _set_fighting(g: GameWorld, ch: char_data, vict: char_data | None) -> NoReturn:
    raise NotImplementedError("the game's set_fighting(): P5h")


def _die(g: GameWorld, ch: char_data, killer: char_data | None) -> NoReturn:
    raise NotImplementedError("dying (die()): P5h")


@ported("do_willpower")
def do_willpower(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if char_get_majinize(ch) <= 0:
        send_to_char(g, ch, "You are not majinized and have no need to reclaim full control of your own will.\r\n")
        return
    # each that's lacking is said
    fail = False
    if char_get_practice_points(g, ch) < (200 if char_get_level(ch) >= 100 else 100):
        send_to_char(g, ch, "You do not have enough PS to focus your attempt to break free.\r\n")
        fail = True
    if char_get_exp(ch) < level_exp(ch, char_get_level(ch) + 1) and char_get_level(ch) < 100:
        send_to_char(g, ch, "You need a full level's worth of experience stored up to try and break free.\r\n")
        fail = True
    if fail:
        return

    def pay() -> None:
        char_set_exp(ch, 0)
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) - (200 if char_get_level(ch) >= 100 else 100))

    pay()
    failed = rand_number(g, 10, 100) - char_get_aff_abils_intel(ch) > 60
    if failed:
        reveal_hiding(g, ch, 0)  # which rolls dice of its own, so after the roll
        act(
            g,
            "@WYou focus all your knowledge and will on breaking free. Dark purple energy swirls around your body and the M on your forehead burns brightly. After a few moments you give up, having failed to overcome the majinization!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@W$n focuses hard with $s eyes closed. Dark purple energy swirls around $s body and the M on $s head burns brightly. After a few moments $n seems to give up and the commotion dies down.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        return
    pay()  # quirk: success costs it all again
    reveal_hiding(g, ch, 0)
    act(
        g,
        "@WYou focus all your knowledge and will on breaking free. Dark purple energy swirls around your body and the M on your forehead burns brightly. After a few moments the ground splits beneath you and while letting out a piercing scream the M disappears from your forehead! You are free while still keeping the boost you had recieved from the majinization!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@W$n focuses hard with $s eyes closed. Dark purple energy swirls around $s body and the M on $s head burns brightly. After a few moments the ground beneath $n splits and $e lets out a piercing scream. The M on $s forehead disappears!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    char_set_majinize(ch, 3)


@ported("do_infuse")
def do_infuse(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not know_skill(g, ch, SKILL_INFUSE):
        return
    if char_aff_flagged(ch, aff_flag.infuse):
        act(g, "You stop infusing ki into your attacks.", True, ch, None, None, act_target(act_to.actor))
        act(g, "$n stops infusing ki into $s attacks.", True, ch, None, None, act_target(act_to.room))
        char_aff_set(ch, aff_flag.infuse, False)
        return
    if getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 100):
        send_to_char(g, ch, "You don't have enough ki to infuse into your attacks!\r\n")
        return
    reveal_hiding(g, ch, 0)
    act(g, "You start infusing ki into your attacks.", True, ch, None, None, act_target(act_to.actor))
    act(g, "$n starts infusing ki into $s attacks.", True, ch, None, None, act_target(act_to.room))
    char_aff_set(ch, aff_flag.infuse, True)
    decCurKI(g, ch, cdiv(getMaxKI(g, ch), 100), 0)


@ported("do_paralyze")
def do_paralyze(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not know_skill(g, ch, SKILL_PARALYZE):
        return
    if not arg:
        send_to_char(g, ch, "Who are you wanting to paralyze?\r\n")
        return
    if not limb_ok(g, ch, 0):
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "That target isn't here.\r\n")
    if reject(vict, g, ch):
        return
    if not can_kill(g, ch, vict, None, 0):
        return
    if char_aff_flagged(vict, aff_flag.para):
        send_to_char(g, ch, "They are already partially paralyzed!\r\n")
        return
    if getCurKI(g, ch) < cdiv(getCurPL(g, vict), 10) + cdiv(getMaxKI(g, ch), 20):
        send_to_char(g, ch, "You realize you can't paralyze them. You don't have enough ki to restrain them!\r\n")
        return

    prob, perc = char_get_skill(ch, SKILL_PARALYZE), axion_dice(g, 0)
    if char_get_speedi(g, ch) * 2 < char_get_speedi(g, vict):
        prob -= 10
    if char_get_speedi(g, ch) + char_get_speedi(g, ch) / 2 < char_get_speedi(g, vict):
        prob -= 5
    cost = cdiv(getCurPL(g, vict), 6) + cdiv(getMaxKI(g, ch), 20)

    if char_get_bonuses(vict, BONUS_INSOMNIAC):
        decCurKI(g, ch, cost, 0)
        act_triple(
            g,
            act_msgs(
                "@RYou focus ki and point both your arms at @r$N@R. However $N seems to shake off your paralysis attack!@n",
                "@r$n @Rfocuses ki and points both $s arms at YOU! Your insomnia makes you immune to $s feeble paralysis attempt.@n",
                "@r$n @Rfocuses ki and points both $s arms at @r$N@R. However $N seems to shake off $s paralysis attack!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        return
    reveal_hiding(g, ch, 0)
    if prob < perc:
        act_triple(
            g,
            act_msgs(
                "@RYou focus ki and point both your arms at @r$N@R. However $E manages to avoid your attempt to paralyze $M!@n",
                "@r$n @Rfocuses ki and points both $s arms at YOU! You manage to avoid $s technique though...@n",
                "@r$n @Rfocuses ki and points both $s arms at @r$N@R. However $E manages to avoid @r$n's@R attempted technique...@n",
                True,
            ),
            ch,
            None,
            vict,
        )
    else:
        act_triple(
            g,
            act_msgs(
                "@RYou focus ki and point both your arms at @r$N@R. Your ki flows into $S body and partially paralyzes $M!@n",
                "@r$n @Rfocuses ki and points both $s arms at YOU! You are caught in $s paralysis technique and now can barely move!@n",
                "@r$n @Rfocuses ki and points both $s arms at @r$N@R. @r$n's@R ki flows into @r$N@R body and partially paralyzes $M!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        assign_affect(g, vict, aff_flag.para, SKILL_PARALYZE, cdiv(char_get_aff_abils_intel(ch), 15), 0, 0, 0, 0, 0, 0)
    decCurKI(g, ch, cost, 0)
    improve_skill(g, ch, SKILL_PARALYZE, 0)


@ported("do_taisha")
def do_taisha(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch) or not know_skill(g, ch, SKILL_TAISHA):
        return
    refusal = ""
    if room_flagged(g, char_get_in_room(ch), room_flag.aura):
        refusal = "This area already has an aura of regeneration around it.\r\n"
    elif room_get_gravity(g, char_get_in_room(ch)) > 0:
        refusal = "This area's gravity is too hostile to an aura.\r\n"
    elif getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 3):
        refusal = "You don't have enough ki.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    prob, perc = char_get_skill(ch, SKILL_TAISHA), axion_dice(g, 0)
    decCurKI(g, ch, cdiv(getMaxKI(g, ch), 3), 0)
    reveal_hiding(g, ch, 0)
    if prob < perc:
        act(
            g,
            "@WYou hold up your hands while channeling ki. Your technique fails to produce an aura though....@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n@W holds up $s hands while channeling ki. $s technique fails to produce an aura though....",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        improve_skill(g, ch, SKILL_TAISHA, 1)
        return
    act(
        g,
        "@WYou hold up your hands while channeling ki. Suddenly a @wburst@W of calming @Cblue@W light covers the surrounding area!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@g$n holds up $s hands while channeling ki. Suddenly a @wburst@W of calming @Cblue@W light covers the surrounding area!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    improve_skill(g, ch, SKILL_TAISHA, 1)
    room_set_flag(g, char_get_in_room(ch), room_flag.aura, True)


@ported("do_kura")
def do_kura(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not know_skill(g, ch, SKILL_KURA):
        return
    if getCurKI(g, ch) >= getMaxKI(g, ch):
        send_to_char(g, ch, "Your ki is already maxed out!\r\n")
        return
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Syntax: kuraiiro (1-100).\r\n")
        return
    num, skill = parse_int(arg), char_get_skill(ch, SKILL_KURA)
    if num > skill:
        send_to_char(g, ch, "The number can not be greater than your skill.\r\n")
        return
    if num <= 0:
        send_to_char(g, ch, "The number can not be less than 1.\r\n")
        return
    cost = cdiv(getMaxKI(g, ch), 100) * num
    if getCurST(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough stamina for that high a number.\r\n")
        return
    failed = skill <= axion_dice(g, 0)
    decCurST(g, ch, cost, 0)
    if not failed:
        incCurKI(g, ch, cost, True)
    reveal_hiding(g, ch, 0)
    if failed:
        act(
            g,
            "You crouch down and scream as your eyes turn red. You attempt to tap into your dark energies but you fail!",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@w crouches down and screams as $s eyes turn red and $e attempts to tap into dark energies but fails!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        act(
            g,
            "You crouch down and scream as your eyes turn red. You attempt to tap into your dark energies and succeed as a rush of energy explodes around you!",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@c$n@w crouches down and screams as $s eyes turn red. Suddenly $e manages to tap into dark energies and a rush of energy explodes around $m!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    improve_skill(g, ch, SKILL_KURA, 0)
    char_set_wait(ch, PULSE_2SEC)


@ported("do_candy")
def do_candy(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not char_is_majin(ch):
        send_to_char(g, ch, "You are not a majin, how can you do that?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "Turn who into candy?\r\n")
    if reject(vict, g, ch):
        return
    if not can_kill(g, ch, vict, None, 0):
        return
    ch_max, vict_max = getMaxPLTrans(g, ch), getMaxPLTrans(g, vict)
    refusal = ""
    if not char_is_npc(vict):
        refusal = "You can't turn them into candy.\r\n"
    elif vict_max > ch_max * 2:
        refusal = "They are too powerful.\r\n"
    elif (vict_max < ch_max * 0.25 and char_get_level(ch) < 100) or (
        vict_max < ch_max * 0.09 and char_get_level(ch) == 100
    ):
        refusal = "They are too weak.\r\n"
    elif getCurKI(g, ch) < cdiv(ch_max, 15):
        refusal = "You do not have enough ki.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    dodged = rand_number(g, 1, 6) == 6
    decCurKI(g, ch, cdiv(getMaxKI(g, ch), 15), 0)
    reveal_hiding(g, ch, 0)
    if dodged:
        act_triple(
            g,
            act_msgs(
                "@cYou aim your forelock at @R$N@c and fire a beam of energy but it is dodged!@n",
                "",
                "@C$n@c aims $s forelock at @R$N@c and fires a beam of energy but the beam is dodged!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        if not char_get_fighting(g, ch):
            _set_fighting(g, ch, vict)
        if not char_get_fighting(g, vict):
            _set_fighting(g, vict, ch)
        char_set_wait(ch, PULSE_3SEC)
        return
    act_triple(
        g,
        act_msgs(
            "@cYou aim your forelock at @R$N@c and fire a beam of energy that envelopes $S entire body and changes $M into candy!@n",
            "",
            "@C$n@c aims $s forelock at @R$N@c and fires a beam of energy that envelopes $S entire body and changes $M into candy!@n ",
            True,
        ),
        ch,
        None,
        vict,
    )
    # the better the candy, the stronger they were
    candy = obj_vnum(
        95
        if vict_max >= ch_max * 1.5
        else 94
        if vict_max >= ch_max
        else 93
        if vict_max >= ch_max * (0.5 if char_get_level(ch) < 100 else 0.1)
        else 53
    )
    send_to_char(g, ch, "You grab the candy as it falls.\r\n")
    obj_to_char(g, nn(read_object(g, candy)), ch)
    char_mob_set(vict, mob_flag.husk, True)
    _die(g, vict, ch)


@ported("do_future")
def do_future(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch) or not char_is_kanassan(ch):
        send_to_char(g, ch, "You are incapable of this ability.\r\n")
        return
    if not arg:
        send_to_char(g, ch, "Bestow advance future sight on who?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "Bestow advance future sight on who?\r\n")
    if reject(vict, g, ch):
        return
    self = vict is ch
    refusal = ""
    if char_aff_flagged(vict, aff_flag.future):
        refusal = "They already can see the future.\r\n"
    elif char_is_npc(vict):
        refusal = "You can't target them, there would be no point.\r\n"
    elif getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 40):
        refusal = "You do not have enough ki.\r\n"
    elif char_get_practice_points(g, ch) < 100:
        refusal = "You do not have enough PS to activate or pass on this ability.\r\n"
    elif char_get_real_abils_cha(vict) + 5 > 70 and char_get_bonuses(vict, BONUS_SLOW) > 0:
        refusal = (
            "You can't handle having your speed increased beyond 70.\r\n"
            if self
            else "They can't handle having their speed increased beyond 70.\r\n"
        )
    elif char_get_real_abils_intel(vict) + 2 > 70 and char_get_bonuses(vict, BONUS_DULL) > 0:
        refusal = (
            "You can't handle having your intelligence increased beyond 70.\r\n"
            if self
            else "They can't handle having their intelligence increased beyond 70.\r\n"
        )
    if refusal:
        send_to_char(g, ch, refusal)
        return
    decCurKI(g, ch, cdiv(getMaxKI(g, ch), 40), 0)
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) - 100)
    reveal_hiding(g, ch, 0)
    if self:
        act_triple(
            g,
            act_msgs(
                "@CYou focus your energy into your mind and awaken your latent Future Sight powers!@n",
                "@C$n focuses $s energy while closing $s eyes for a moment.@n",
                "@C$n focuses $s energy while closing $s eyes for a moment.@n",
                True,
            ),
            ch,
            None,
            vict,
        )
    else:
        act_triple(
            g,
            act_msgs(
                "@CYou focus your energy into your fingers before stabbing your claws into $N and bestowing the power of Future Sight upon $M. Shortly after $E passes out.@n",
                "@C$n focuses $s energy into $s fingers before stabbing $s claws into YOUR neck and bestowing the power of Future Sight upon you! Soon after you pass out!@n",
                "@C$n focuses $s energy into $s fingers before stabbing $s claws into $N's neck and bestowing the power of Future Sight upon $M! Soon after $E passes out!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
    char_aff_set(vict, aff_flag.future, True)
    char_set_real_abils_cha(vict, char_get_real_abils_cha(vict) + 5)
    char_set_real_abils_intel(vict, char_get_real_abils_intel(vict) + 2)
    char_set_position(vict, POS_SLEEPING)
    save_char(g, vict)


@ported("do_suppress")
def do_suppress(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch):
        return
    refusal = ""
    if char_is_android(ch):
        refusal = "You are unable to suppress your powerlevel.\r\n"
    elif char_get_bonuses(ch, BONUS_ARROGANT) > 0:
        refusal = "You are far too arrogant to hide your strength.\r\n"
    elif char_plr_flagged(ch, player_flag.powerup):
        refusal = "You are currently powering up, can't suppress.\r\n"
    elif char_get_kaioken(ch):
        refusal = "You are currently concentrating on kaioken!\r\n"
    elif not arg:
        refusal = "Suppress to what percent?\r\nSyntax: suppress (1 - 99 | release)\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    if str_eq_nocase(arg, "release"):
        if not char_get_suppression(ch):
            send_to_char(g, ch, "You are not suppressing!\r\n")
            return
        reveal_hiding(g, ch, 0)
        act(g, "@GYou stop suppressing your current powerlevel!@n", True, ch, None, None, act_target(act_to.actor))
        act(
            g,
            "@G$n smiles as a rush of power erupts around $s body briefly.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_set_suppression(ch, 0)
        return
    num = parse_int(arg)
    if num > 99 or num <= 0:
        send_to_char(g, ch, "Out of suppression range.\r\nSyntax: suppress (1 - 99 | release)\r\n")
        return
    reveal_hiding(g, ch, 0)
    act(
        g,
        "@GYou alter your suppression level!@n"
        if char_get_suppression(ch) != 0
        else "@GYou suppress your current powerlevel!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(g, "@G$n seems to concentrate for a moment.@n", True, ch, None, None, act_target(act_to.room))
    char_set_suppression(ch, num)


@ported("do_hass")
def do_hass(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not check_skill(g, ch, SKILL_HASSHUKEN):
        return
    if getCurST(g, ch) < cdiv(getMaxST(g, ch), 30):
        send_to_char(g, ch, "You do not have enough stamina.\r\n")
        return
    perc, prob = init_skill(g, ch, SKILL_HASSHUKEN), axion_dice(g, 0)
    reveal_hiding(g, ch, 0)
    if perc < prob:
        act(
            g,
            "@WYou try to move your arms at incredible speeds but screw up and waste some of your stamina.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W tries to move $s arms at incredible speeds but screws up and wastes some of $s stamina.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        act(
            g,
            "@WYou concentrate and start to move your arms at incredible speeds.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W concentrates and starts to move $s arms at incredible speeds.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        assign_affect(g, ch, aff_flag.hass, SKILL_HASSHUKEN, cdiv(perc, 15), 0, 0, 0, 0, 0, 0)
    decCurST(g, ch, cdiv(getMaxST(g, ch), 30), 0)
    improve_skill(g, ch, SKILL_HASSHUKEN, 0)


# The limbs implant replaces: its word, the limb's index, the flag it gets, and what it's called
_IMPLANTS = (
    ("rarm", 0, player_flag.crarm, "right arm"),
    ("larm", 1, player_flag.clarm, "left arm"),
    ("rleg", 2, player_flag.crleg, "right leg"),
    ("lleg", 3, player_flag.clleg, "left leg"),
)


def _sound_kit(g: GameWorld, ch: char_data, vnum: int) -> obj_data | None:
    """The first of ch's things of this number that's neither broken nor fake"""
    return next(
        (
            obj
            for obj in char_inventory(g, ch)
            if obj_get_vnum(g, obj) == obj_vnum(vnum)
            and not obj_extra_flagged(obj, extra_flag.broken)
            and not obj_extra_flagged(obj, extra_flag.forged)
        ),
        None,
    )


@ported("do_implant")
def do_implant(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not limb_ok(g, ch, 0):
        return
    if not arg:
        send_to_char(g, ch, "Syntax: implant (rarm | larm | rleg | lleg) (target)\r\n")
        return
    vict = ch
    if arg2:
        found = find_char(g, ch, search_target(arg2), find_flag.char_room, "That person isn't here.\r\n")
        if reject(found, g, ch):
            return
        vict = found
    limb = _sound_kit(g, ch, 66)
    if limb is None:
        send_to_char(g, ch, "You do not have a cybernetic limb to implant.\r\n")
        return
    implant = next((i for i in _IMPLANTS if arg == i[0]), None)
    if implant is None:
        send_to_char(g, ch, "Syntax: implant (rarm | larm | rleg | rleg)\r\n")
        return
    _, index, flag, name = implant
    if char_get_limb_condition(vict, index) >= 1:
        send_to_char(g, ch, "{} already have a {}!\r\n", "You" if vict is ch else "They", name)
        return
    reveal_hiding(g, ch, 0)
    if vict is not ch:
        act_triple(
            g,
            act_msgs(
                str_format(
                    "@WYou place the $p@W up to @c$N@W's body. It automaticly adjusts itself, becoming a new {}!@n",
                    name,
                ),
                str_format(
                    "@C$n@W places a $p@W up to your body. It automaticly adjusts itself, becoming a new {}!@n", name
                ),
                str_format(
                    "@C$n@W places a $p@W up to @c$N@W's body. It automaticly adjusts itself, becoming a new {}!@n",
                    name,
                ),
                True,
            ),
            ch,
            limb,
            vict,
        )
    else:
        act(
            g,
            str_format(
                "@WYou place the $p@W up to your body. It automaticly adjusts itself, becoming a new {}!@n", name
            ),
            True,
            ch,
            limb,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            str_format(
                "@C$n@W places the $p@W up to $s body. It automaticly adjusts itself, becoming a new {}!@n", name
            ),
            True,
            ch,
            limb,
            None,
            act_target(act_to.room),
        )
    char_plr_set(vict, flag, True)
    obj_from_char(g, limb)
    extract_obj(g, limb)


@ported("do_fury")
def do_fury(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """do_fury for halfbreeds to release their raaaage, rawrg!"""
    arg, _ = take_arg(argument)

    refusal = ""
    if not char_is_halfbreed(ch) or char_is_npc(ch):
        refusal = "You are furious, but you'll get over it.\r\n"
    elif char_plr_flagged(ch, player_flag.fury):
        refusal = "You are already furious, your next attack will devestate, hurry use it!\r\n"
    elif char_get_fury(ch) < 100:
        refusal = "You do not have enough anger to release your fury upon your foes!\r\n"
    elif arg and not str_eq_nocase(arg, "attack"):
        refusal = "Syntax: fury (attack) <--- this will not use up your LF to restore PL.\n        fury <--- fury by itself will do both LF to PL restore and attack boost.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    if not arg:  # life force to powerlevel, too
        if getCurPL(g, ch) < getEffMaxPL(g, ch):
            if getCurLF(g, ch) >= getMaxLF(g, ch) * 0.2:
                restoreHealth(ch, False)
                decCurLFPercent(g, ch, 0.2, 0)
            else:
                incCurHealth(g, ch, getCurLF(g, ch), True)
                decCurLFPercent(g, ch, 2, -1)
        char_set_fury(ch, 0)
    else:
        char_set_fury(ch, 50)
    reveal_hiding(g, ch, 0)
    act(
        g,
        "You release your fury! Your very next attack is guaranteed to rip your foes a new one!",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(g, "$n screams furiously as a look of anger appears on $s face!", True, ch, None, None, act_target(act_to.room))
    char_plr_set(ch, player_flag.fury, True)


@ported("do_majinize")
def do_majinize(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not char_is_majin(ch):
        send_to_char(g, ch, "You are not a majin and can not majinize anyone.\r\n")
        return
    if not arg:
        send_to_char(g, ch, "Who do you want to majinize?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "That target isn't here.\r\n")
    if reject(vict, g, ch):
        return
    alignment_total = char_get_alignment(ch) - char_get_alignment(vict)
    ours = char_get_majinize(vict) > 0 and char_get_majinize(vict) == char_get_id(ch)
    refusal = ""
    if char_is_npc(vict):
        refusal = "Why would you waste your time majinizing them?\r\n"
    elif vict is ch:
        refusal = "You can't majinize yourself.\r\n"
    elif char_plr_flagged(vict, player_flag.pr):
        refusal = "You can't majinize them their potential has been released!\r\n"
    elif char_get_majinize(vict) > 0 and not ours:
        refusal = "They are already majinized before by someone else.\r\n"
    elif char_get_master(g, vict) is not ch:
        refusal = "They must be following you in order for you to majinize them.\r\n"
    elif alignment_total < -1500 or alignment_total > 1500:
        refusal = "Their alignment is so opposed to your's that they resist your attempts to enslave them!\r\n"
    elif getEffMaxPL(g, vict) > getEffMaxPL(g, ch) * 4:
        refusal = "Their powerlevel is so much higher than yours they resist your attempts to enslave them!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    if ours:  # undone, taking back what it gave
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "You remove $N's majinization, freeing them from your influence, but also weakening them.",
                "$n removes your majinization, freeing you from their influence, and weakening you!",
                "$n waves a hand at $N, and instantly the glowing M on $S forehead disappears!",
                True,
            ),
            ch,
            None,
            vict,
        )
        char_set_majinize(vict, 0)
        char_set_boosts(ch, char_get_boosts(ch) + 1)
        if char_get_majinizer(vict) == 0:
            char_set_majinizer(vict, int(getBasePL(vict) * 0.4))
        loseBasePL(vict, char_get_majinizer(vict), False)
        return
    if char_get_boosts(ch) == 0:
        send_to_char(
            g, ch, "You are incapable of majinizing{}.\r\n", " right now" if char_get_level(ch) < 100 else " anymore"
        )
        if char_get_level(ch) < 100:
            send_to_char(
                g, ch, "Your next available majinize will be at level {:d}\r\n", (cdiv(char_get_level(ch), 25) + 1) * 25
            )
        return
    reveal_hiding(g, ch, 0)
    act_triple(
        g,
        act_msgs(
            "You focus your power into $N, influencing their mind and increasing their strength! After the struggle ends in $S mind a glowing purple M forms on $S forehead.",
            "$n focuses power into you, influencing your mind and increasing your strength! After the struggle in your mind ends a glowing purple M forms on your forehead.",
            "$n focuses power into $N, influencing their mind and increasing their strength! After the struggle ends in $S mind a glowing purple M forms on $S forehead.",
            True,
        ),
        ch,
        None,
        vict,
    )
    char_set_majinize(vict, char_get_id(ch))
    char_set_boosts(ch, char_get_boosts(ch) - 1)
    char_set_majinizer(vict, int(getBasePL(vict) * 0.4))
    gainBasePLPercent(vict, 0.4, True)


@ported("do_spit")
def do_spit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not know_skill(g, ch, SKILL_SPIT):
        return
    if char_get_fighting(g, ch):
        send_to_char(g, ch, "You can't manage to spit in this fight!\r\n")
        return
    if not arg:
        send_to_char(g, ch, "Yes but who do you want to petrify?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "That target isn't here.\r\n")
    if reject(vict, g, ch):
        return
    if not can_kill(g, ch, vict, None, 0):
        return
    if char_aff_flagged(vict, aff_flag.paralyze):
        act(g, "$N has already been turned to stone.", True, ch, None, vict, act_target(act_to.actor))
        return
    if char_get_fighting(g, vict):
        send_to_char(
            g, vict, "You can't manage to spit on them, they are moving around too much!\r\n"
        )  # quirk: told to vict
        return
    cost = int32(cdiv(getMaxKI(g, ch), max(cdiv(char_get_skill(ch, SKILL_SPIT), 4), 1)) + cdiv(getMaxKI(g, ch), 100))
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to petrifiy with your spit!\r\n")
        return
    if char_get_skill(ch, SKILL_SPIT) < axion_dice(g, 0):
        decCurKI(g, ch, cost, 0)
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "@WGathering spit you concentrate ki into a wicked loogie and let it loose, but it falls short of hitting @c$N@W!@n",
                "@C$n@W seems to focus ki before hawking a loogie at you! Fortunatly the loogie falls short.@n",
                "@C$n@W seems to focus ki before hawking a loogie at @c$N@W! Fortunatly for @c$N@W the loogie falls short.@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        improve_skill(g, ch, SKILL_SPIT, 1)
        char_set_wait(ch, PULSE_2SEC)
        return
    if char_aff_flagged(vict, aff_flag.zanzoken) and getCurST(g, vict) >= 1 and char_get_position(vict) != POS_SLEEPING:
        decCurKI(g, ch, cost, 0)
        reveal_hiding(g, ch, 0)
        act_triple(
            g,
            act_msgs(
                "@C$N@c disappears, avoiding your spit before reappearing!@n",
                "@cYou disappear, avoiding @C$n's@c @rstone spit@c before reappearing!@n",
                "@C$N@c disappears, avoiding @C$n's@c @rstone spit@c before reappearing!@n",
            ),
            ch,
            None,
            vict,
        )
        char_aff_set(vict, aff_flag.zanzoken, False)
        char_set_wait(ch, PULSE_2SEC)
        improve_skill(g, ch, SKILL_SPIT, 1)
        return
    af = affected_type()
    af.type = SPELL_PARALYZE
    af.duration = rand_number(g, 1, 2)
    af.location = APPLY_NONE
    af.bitvector = aff_flag.paralyze
    affect_join(g, vict, af, False, False, False, False)
    decCurKI(g, ch, cost, 0)
    reveal_hiding(g, ch, 0)
    act_triple(
        g,
        act_msgs(
            "@WGathering spit you concentrate ki into a wicked loogie and let it loose, and it smacks into @c$N@W turning $M into stone!@n",
            "@C$n@W seems to focus ki before hawking a loogie at you! It manages to hit and you instantly turn to stone!@n",
            "@C$n@W seems to focus ki before hawking a loogie at @c$N@W! It manages to hit and $E instantly turns to stone!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    improve_skill(g, ch, SKILL_SPIT, 1)
    char_set_wait(ch, PULSE_2SEC)


_ABSORB_AVOIDED = act_msgs(
    "@WYou rush at @c$N@W and try to absorb from them, but $E manages to avoid you!@n",
    "@C$n@W rushes at you and tries to grab you, but you manage to avoid $m!@n",
    "@C$n@w rushes at @c$N@W and tries to grab $M, but @c$N@W manages to avoid @c$n@W!@n",
    True,
)


def _fight_each_other(g: GameWorld, ch: char_data, vict: char_data) -> None:
    if not char_get_fighting(g, ch):
        _set_fighting(g, ch, vict)
    if not char_get_fighting(g, vict):
        _set_fighting(g, vict, ch)


def _android_absorb(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """An android grabbing on to drain vict"""
    if not char_is_npc(ch) and not char_plr_flagged(ch, player_flag.absorb):
        send_to_char(g, ch, "You are not an absorbtion model.\r\n")
        return
    if not can_kill(g, ch, vict, None, 0):
        return
    absorbby = char_get_absorbby(g, vict)
    if absorbby is not None:
        send_to_char(g, ch, "{} is already absorbing from them!", char_get_name(absorbby))
        return
    refusal = ""
    if getEffMaxPL(g, vict) > getEffMaxPL(g, ch) * 2:
        refusal = "They are too strong for you to absorb from.\r\n"
    elif getEffMaxPL(g, vict) * 20 < getEffMaxPL(g, ch):
        refusal = "They are too weak for you to bother absorbing from.\r\n"
    elif getCurST(g, vict) < cdiv(getMaxST(g, vict), 20) and getCurKI(g, vict) < cdiv(getMaxKI(g, vict), 20):
        refusal = "They have nothing to absorb right now, they are drained...\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    reveal_hiding(g, ch, 0)
    if init_skill(g, ch, SKILL_ABSORB) < axion_dice(g, 0):
        act_triple(g, _ABSORB_AVOIDED, ch, None, vict)
        improve_skill(g, ch, SKILL_ABSORB, 1)
        if char_is_npc(vict) and char_is_humanoid(vict) and rand_number(g, 1, 3) == 3:
            _fight_each_other(g, ch, vict)
    else:
        act_triple(
            g,
            act_msgs(
                "@WYou rush at @c$N@W and try to absorb from them, and manage to grab on!@n",
                "@C$n@W rushes at you and tries to grab you, and manages to grab on!@n",
                "@C$n@w rushes at @c$N@W and tries to grab $M, and manages to grab on!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        improve_skill(g, ch, SKILL_ABSORB, 1)
        char_set_absorbing(ch, vict)
        char_set_absorbby(vict, ch)
    char_set_wait(ch, PULSE_3SEC)


def _bio_swallow(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """A bio-android swallowing vict whole with its tail"""
    absorbby = char_get_absorbby(g, vict)
    if absorbby is not None:
        send_to_char(g, ch, "{} is already absorbing from them!", char_get_name(absorbby))
        return
    if not can_kill(g, ch, vict, None, 0):
        return
    if char_get_absorbs(ch) < 1:
        send_to_char(g, ch, "You already have already absorbed 3 people.\r\n")
        return
    if getEffMaxPL(g, vict) >= getBasePL(ch) * 3:
        send_to_char(g, ch, "You are too weak to absorb them into your cellular structure!\r\n")
        return
    reveal_hiding(g, ch, 0)
    if char_get_skill(ch, SKILL_ABSORB) < axion_dice(g, 0):
        act_triple(g, _ABSORB_AVOIDED, ch, None, vict)
        improve_skill(g, ch, SKILL_ABSORB, 1)
        _fight_each_other(g, ch, vict)
        char_set_wait(ch, PULSE_3SEC)
        return
    act_triple(
        g,
        act_msgs(
            "@WYou rush at @c$N@W and your tail engulfs $M! You quickly suck $S squirming body into your tail, absorbing $m!@n",
            "@C$n@W rushes at you and $s tail engulfs you! $e quickly sucks your squirming body into $s tail, absorbing you!@n",
            "@C$n@w rushes at @c$N@W and $s tail engulfs $M! You quickly suck $S squirming body into your tail, absorbing @c$N@W!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    char_set_absorbs(ch, char_get_absorbs(ch) - 1)
    stam, ki, pl = cdiv(getBaseST(vict), 5), cdiv(getBaseKI(vict), 5), cdiv(getBasePL(vict), 5)
    gainBasePL(ch, pl, True)
    gainBaseST(ch, stam, True)
    gainBaseKI(ch, ki, True)
    if not char_is_npc(vict) and not char_is_npc(ch):
        send_to_imm(
            g,
            str_format(
                "[PK] {} killed {} at room [{:d}]\r\n",
                char_get_name(ch),
                char_get_name(vict),
                raw_or_none(char_get_in_room(vict)),
            ),
        )
        char_plr_set(vict, player_flag.absorbed, True)
    send_to_char(
        g,
        ch,
        "@D[@gABSORB@D] @rPL@W: @D(@y{}@D) @cKi@W: @D(@y{}@D) @gSt@W: @D(@y{}@D)@n\r\n",
        add_commas(pl),
        add_commas(ki),
        add_commas(stam),
    )
    improve_skill(g, ch, SKILL_ABSORB, 1)
    _die(g, vict, None)


def _bio_extract(g: GameWorld, ch: char_data, vict: char_data) -> None:
    """A bio-android draining a mob's bio extract, leaving a husk"""
    failthresh = rand_number(g, 1, 125)
    if char_get_level(vict) > 99:
        failthresh += (char_get_level(vict) - 95) * 2
    absorbby = char_get_absorbby(g, vict)
    if absorbby is not None:
        send_to_char(g, ch, "{} is already absorbing from them!", char_get_name(absorbby))
        return
    if not can_kill(g, ch, vict, None, 0):
        return
    refusal = ""
    if getEffMaxPL(g, vict) >= getEffMaxPL(g, ch):
        refusal = "You are too weak to absorb them into your cellular structure!\r\n"
    elif getEffMaxPL(g, vict) < cdiv(getEffMaxPL(g, ch), 5):
        refusal = "They would be worthless to you at your strength!\r\n"
    elif not char_is_npc(vict):
        refusal = "You can't absorb their bio extract, you need to swallow them with your tail!\r\n"
    elif is_soft_cap(ch, 0, 1.0):
        refusal = "You can not handle any more bio extract at your current level.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    if char_get_skill(ch, SKILL_ABSORB) < failthresh:
        act_triple(g, _ABSORB_AVOIDED, ch, None, vict)
        improve_skill(g, ch, SKILL_ABSORB, 0)
        _fight_each_other(g, ch, vict)
        char_set_wait(ch, PULSE_4SEC)
        return
    act_triple(
        g,
        act_msgs(
            "@WYou rush at @c$N@W and stab them with your tail! You quickly suck out all the bio extract you need and leave the empty husk behind!",
            "",
            "@C$n@w rushes at @c$N@W and stabs $M with $s tail! $e quickly sucks out all the bio extract and leaves the empty husk of @c$N@W behind!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    stam, ki, pl = cdiv(getBaseST(vict), 2000), cdiv(getBaseKI(vict), 2000), cdiv(getBasePL(vict), 2000)
    stam += rand_number(g, char_get_level(ch), char_get_level(ch) * 2)
    pl += rand_number(g, char_get_level(ch), char_get_level(ch) * 2)
    ki += rand_number(g, char_get_level(ch), char_get_level(ch) * 2)
    stam, ki, pl = min(stam, 1500000), min(ki, 1500000), min(pl, 1500000)
    gainBasePL(ch, pl, True)
    gainBaseST(ch, stam, True)
    gainBaseKI(ch, ki, True)
    incCurLFPercent(g, ch, 0.05, True)
    send_to_char(
        g,
        ch,
        "@D[@gABSORB@D] @rPL@W: @D(@y{}@D) @cKi@W: @D(@y{}@D) @gSt@W: @D(@y{}@D)@n\r\n",
        add_commas(pl),
        add_commas(ki),
        add_commas(stam),
    )
    improve_skill(g, ch, SKILL_ABSORB, 0)
    char_set_wait(ch, PULSE_4SEC)
    char_mob_set(vict, mob_flag.husk, True)
    _die(g, vict, ch)


@ported("do_absorb")
def do_absorb(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not check_skill(g, ch, SKILL_ABSORB):
        return
    if char_is_android(ch) and not limb_ok(g, ch, 0):
        return
    if not char_is_npc(ch) and char_is_bio(ch) and not char_plr_flagged(ch, player_flag.tail):
        send_to_char(g, ch, "You have no tail!\r\n")
        return
    if not char_is_android(ch) and not char_is_bio(ch):
        send_to_char(g, ch, "You shouldn't have this skill, you are incapable of absorbing.\r\n")
        send_to_imm(g, str_format("ERROR: Absorb skill on {} when they are not a bio or android.", char_get_name(ch)))
        return
    refusal = ""
    if char_get_fighting(g, ch) and not char_is_android(ch):
        refusal = "You are too busy fighting!\r\n"
    elif char_get_grappled(g, ch):
        refusal = "You are currently being grappled with! Try 'escape'!\r\n"
    elif char_get_grappling(g, ch):
        refusal = "You are currently grappling with someone!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    drained = char_get_absorbing(g, ch)
    if drained is not None:
        act_triple(
            g,
            act_msgs(
                "@WYou stop absorbing from @c$N@W!@n",
                "$n stops absorbing from you!",
                "$n stops absorbing from $N!",
                True,
            ),
            ch,
            None,
            drained,
        )
        if char_is_npc(drained) and not char_get_fighting(g, drained):
            _set_fighting(g, drained, ch)
        char_set_absorbby(drained, None)
        char_set_absorbing(ch, None)

    # an android names whom to absorb from; a bio-android how, then whom
    android = char_is_android(ch)
    if not arg:
        send_to_char(
            g, ch, "Who do you want to absorb?\r\n" if android else "Syntax: absorb (swallow | extract) (target)\r\n"
        )
        return
    vict = find_char(
        g,
        ch,
        search_target(arg if android else arg2),
        find_flag.char_room,
        "Absorb from who?\r\n" if android else "Syntax: absorb (swallow | extract) (target)\r\n",
    )
    if reject(vict, g, ch):
        return
    if char_aff_flagged(vict, aff_flag.sanctuary):
        send_to_char(g, ch, "You can't absorb them, they have a barrier!\r\n")
        return
    if android:
        _android_absorb(g, ch, vict)
    elif arg == "swallow":
        _bio_swallow(g, ch, vict)
    elif arg == "extract":
        _bio_extract(g, ch, vict)
    else:
        send_to_char(g, ch, "Syntax: absorb (extract | swallow) (target)\r\n")


# How regeneration's healing looks, by how much it was: the first it's less than (in tenths of full)
_REGENERATIONS = (
    (
        10,
        "You concentrate your ki and regenerate your body a little.",
        "$n concentrates and regenerates $s body a little.",
    ),
    (5, "You concentrate your ki and regenerate your body some.", "$n concentrates and regenerates $s body some."),
    (
        2,
        "You concentrate your ki and regenerate your body a great deal.",
        "$n concentrates and regenerates $s body a great deal.",
    ),
)

# The limbs regeneration regrows or mends, in its order; quirk: some are set before they're told of, some after
# (limb, name, whether a regrown one is set before the messages, whether a mended one is)
_REGROWN = (
    (0, "right arm", False, False),
    (1, "left arm", True, False),
    (3, "left leg", True, False),
    (2, "right leg", True, True),
)


def _regrow_limbs(g: GameWorld, ch: char_data) -> None:
    for limb, name, regrown_first, mended_first in _REGROWN:
        condition = char_get_limb_condition(ch, limb)
        regrown, mended = condition <= 0, 0 < condition < 50
        if not regrown and not mended:
            continue
        set_first = regrown_first if regrown else mended_first
        if set_first:
            char_set_limb_condition(ch, limb, 100)
        if regrown:
            act(g, str_format("You regrow your {}!", name), True, ch, None, None, act_target(act_to.actor))
            act(g, str_format("$n regrows $s {}!", name), True, ch, None, None, act_target(act_to.room))
        else:
            act(g, str_format("Your broken {} mends itself!", name), True, ch, None, None, act_target(act_to.actor))
            act(g, str_format("$n regenerates $s broken {}!", name), True, ch, None, None, act_target(act_to.room))
        if not set_first:
            char_set_limb_condition(ch, limb, 100)


@ported("do_regenerate")
def do_regenerate(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    skill = init_skill(g, ch, SKILL_REGENERATE)
    if skill < 1:
        send_to_char(g, ch, "You are incapable of regenerating.\r\n")
        return
    suppression = char_get_suppression(ch)
    if suppression > 0:
        skill = suppression
    if not arg:
        send_to_char(
            g,
            ch,
            "Regenerate how much PL?\r\nMax percent you can regen: {:d}\r\nSyntax: regenerate (1 - 100)\r\n",
            skill,
        )
        return
    if getCurPL(g, ch) >= getEffMaxPL(g, ch) or (
        suppression > 0 and getCurPL(g, ch) >= cdiv(getEffMaxPL(g, ch), 100) * suppression
    ):
        send_to_char(g, ch, "You do not need to regenerate, you are at full health.\r\n")
        return
    num = parse_int(arg)
    if num <= 0:
        send_to_char(g, ch, "What is the point of that?\r\nSyntax: regenerate (1 - 100)\r\n")
        return
    if num > 100 or num > skill or (suppression > 0 and num > suppression):
        send_to_char(g, ch, "You can't regenerate that much!\r\nMax you can regen: {:d}\r\n", skill)
        return

    amt = int((getEffMaxPL(g, ch) * 0.01) * num)
    if amt > 1:
        amt = cdiv(amt, 2)
    if char_is_bio(ch):
        amt = int(amt * 0.9)
    life, energy = int(getCurLF(g, ch) - amt * 0.8), int(getCurKI(g, ch) - amt * 0.2)
    if (life <= 0 or energy <= 0) and not char_is_npc(ch):
        send_to_char(g, ch, "Your life force or ki are too low to regenerate that much.\r\n")
        send_to_char(
            g,
            ch,
            "@YLF Needed@D: @C{}@w, @YKi Needed@D: @C{}@w.@n\r\n",
            add_commas(int(amt * 0.8)),
            add_commas(int(amt * 0.2)),
        )
        return
    if char_is_npc(ch) and energy <= 0:
        return

    incCurHealth(g, ch, amt * 2, True)
    if not char_is_npc(ch):
        decCurLF(g, ch, int(amt * 0.8), 0)
    decCurKI(g, ch, int(amt * 0.2), 0)
    reveal_hiding(g, ch, 0)
    if getCurPL(g, ch) >= getEffMaxPL(g, ch):
        act(
            g,
            "You concentrate your ki and regenerate your body completely.",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "$n concentrates and regenerates $s body completely.", True, ch, None, None, act_target(act_to.room))
    else:
        r = next((each for each in _REGENERATIONS if amt < cdiv(getEffMaxPL(g, ch), each[0])), None)
        if r is not None:
            act(g, r[1], True, ch, None, None, act_target(act_to.actor))
            act(g, r[2], True, ch, None, None, act_target(act_to.room))
        else:
            act(
                g,
                "You concentrate your ki and regenerate you nearly completely.",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "$n concentrates and regenerates $s body nearly completely.",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
    improve_skill(g, ch, SKILL_REGENERATE, 0)
    if char_aff_flagged(ch, aff_flag.burned):
        send_to_char(g, ch, "Your burns are healed now.\r\n")
        act(g, "$n@w's burns are now healed.@n", True, ch, None, None, act_target(act_to.room))
        null_affect(g, ch, aff_flag.burned)
    if char_is_npc(ch):
        return
    _regrow_limbs(g, ch)
    if not char_plr_flagged(ch, player_flag.tail) and char_is_bio(ch):
        char_plr_set(ch, player_flag.tail, True)
        act(g, "You regrow your tail!", True, ch, None, None, act_target(act_to.actor))
        act(g, "$n regrows $s tail!", True, ch, None, None, act_target(act_to.room))
    improve_skill(g, ch, SKILL_REGENERATE, 0)  # quirk: a second time, for players


# The health each level of kaioken needs
_KAIOKEN_LEVELS = (
    0,
    0,
    0,
    5000,
    10000,
    15000,
    25000,
    35000,
    50000,
    75000,
    100000,
    150000,
    200000,
    250000,
    300000,
    400000,
    500000,
    600000,
    700000,
    800000,
    1000000,
)


@ported("do_kaioken")
def do_kaioken(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    axion_dice(g, 0)  # quirk: rolled before anything, and unused
    arg, _ = take_arg(argument)

    if not check_skill(g, ch, SKILL_KAIOKEN):
        return
    refusal = ""
    if char_get_alignment(ch) <= -50:
        refusal = "Your heart is too corrupt to use that technique!\r\n"
    elif not char_is_npc(ch) and char_plr_flagged(ch, player_flag.healt):
        refusal = "You are inside a healing tank!\r\n"
    elif not arg:
        refusal = "What level of kaioken do you want to try and achieve?\r\nSyntax: kaioken 1-20\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    x = parse_int(arg)
    if x < 0 or x > 20:
        send_to_char(g, ch, "That level of kaioken dosn't exist...\r\nSyntax: kaioken 0-20\r\n")
        return
    if x == 0:
        if char_get_kaioken(ch) > 0:
            remove_kaioken(g, ch, 1)
        else:
            send_to_char(g, ch, "You are not in kaioken!\r\n")
        return
    if x == char_get_kaioken(ch):
        send_to_char(g, ch, "You are already at that kaioken level! To release, try kaioken 0\r\n")
        return
    if (
        not char_is_npc(ch)
        and (char_is_transformed(ch) or (char_is_hoshijin(ch) and char_get_starphase(ch) > 0))
        and x > 5
    ):
        send_to_char(g, ch, "You can not manage a kaioken level higher than 5 when transformed.\r\n")
        return
    # it costs nothing to reduce your kaioken level
    cost_unit = cdiv(getMaxKI(g, ch), 50)
    cost = 0 if x < char_get_kaioken(ch) else cost_unit * x - cost_unit * char_get_kaioken(ch)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to focus into your body for that level.\r\n")
        return

    roll = rand_number(g, 1, x * 5 + 1)
    reveal_hiding(g, ch, 0)
    decCurKI(g, ch, cost, 0)
    improve_skill(g, ch, SKILL_KAIOKEN, 1)
    if init_skill(g, ch, SKILL_KAIOKEN) < roll:
        send_to_char(g, ch, "You try to focus your ki into your body but mess up somehow.\r\n")
        act(g, "$n tries to use kaioken but messes up somehow.", True, ch, None, None, act_target(act_to.room))
        char_set_wait(ch, PULSE_1SEC)
        return
    if getMaxHealth(g, ch) < _KAIOKEN_LEVELS[x]:
        act(
            g,
            "@rA blazing red aura bursts up around your body, flashing intensely before your body gives out and you release the kaioken because of the pressure!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@rA blazing red aura bursts up around @R$n's @rbody, flashing intensely before $s body gives out and $e releases the kaioken because of the pressure!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        return
    apply_kaioken(g, ch, x, True)
    char_set_wait(ch, PULSE_1SEC)


@ported("do_zanzoken")
def do_zanzoken(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not know_skill(g, ch, SKILL_ZANZOKEN) and not char_is_npc(ch):
        return
    if char_aff_flagged(ch, aff_flag.zanzoken):
        char_aff_set(ch, aff_flag.zanzoken, False)
        send_to_char(g, ch, "You release the ki you had prepared for a zanzoken.\r\n")
        return
    if char_get_grappling(g, ch) or char_get_grappled(g, ch):
        send_to_char(g, ch, "You are busy in a grapple!\r\n")
        return
    prob = rand_number(g, 80, 90) if char_is_npc(ch) else char_get_skill(ch, SKILL_ZANZOKEN)
    perc = axion_dice(g, 0)
    # the less skilled, the more it costs
    cost = cdiv(getMaxKI(g, ch), 50) * (2 if prob > 75 else 4 if prob > 50 else 8 if prob >= 25 else 10)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki.\r\n")
        return
    if prob < perc:
        send_to_char(g, ch, "You focus your ki in preparation of a zanzoken but mess up and waste your ki!\r\n")
        improve_skill(g, ch, SKILL_ZANZOKEN, 2)
        decCurKI(g, ch, cost, 0)
    else:
        act(
            g,
            "@wYou focus your ki, preparing to move at super speeds if necessary.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        decCurKI(g, ch, cost, 0)
        char_aff_set(ch, aff_flag.zanzoken, True)
        improve_skill(g, ch, SKILL_ZANZOKEN, 2)
    char_set_wait(ch, PULSE_2SEC)


@ported("do_eyec")
def do_eyec(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    closed = char_plr_flagged(ch, player_flag.eyec)
    char_plr_set(ch, player_flag.eyec, not closed)
    act(
        g,
        "@wYou open your eyes.@n" if closed else "@wYou close your eyes.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@C$n@w opens $s eyes.@n" if closed else "@C$n@w closes $s eyes.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    char_set_wait(ch, PULSE_1SEC)


@ported("do_solar")
def do_solar(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not know_skill(g, ch, SKILL_SOLARF) or not limb_ok(g, ch, 0):
        return
    prob, perc = char_get_skill(ch, SKILL_SOLARF), rand_number(g, 0, 101)
    cost = int32(cdiv(getMaxKI(g, ch), 50 if prob >= 75 else 25 if prob >= 50 else 20 if prob >= 25 else 15))
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki.\r\n")
        return
    prob += cdiv(char_get_aff_abils_intel(ch), 3)
    if prob < perc:
        act(
            g,
            "@WYou raise both your hands to either side of your face, while closing your eyes, and shout '@YSolar Flare@W' but nothing happens!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W raises both $s hands to either side of $s face, while closing $s eyes, and shouts '@YSolar Flare@W' but nothing happens!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        decCurKI(g, ch, cost, 0)
        char_set_wait(ch, PULSE_3SEC)
        improve_skill(g, ch, SKILL_SOLARF, 0)
        return
    act(
        g,
        "@WYou raise both your hands to either side of your face, while closing your eyes, and shout '@YSolar Flare@W' as a blinding light fills the area!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@C$n@W raises both $s hands to either side of $s face, while closing $s eyes, and shouts '@YSolar Flare@W' as a blinding light fills the area!@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    # everyone else who can see it is blinded
    for vict in room_people(g, char_get_in_room(ch)):
        if (
            vict is ch
            or char_plr_flagged(vict, player_flag.eyec)
            or char_aff_flagged(vict, aff_flag.blind)
            or char_get_position(vict) == POS_SLEEPING
        ):
            continue
        assign_affect(g, vict, aff_flag.blind, SKILL_SOLARF, 1, 0, 0, 0, 0, 0, 0)
        act_triple(
            g,
            act_msgs("@W$N@W is @YBLINDED@W!@n", "@RYou are @YBLINDED@R!@n", "@W$N@W is @YBLINDED@W!@n", True),
            ch,
            None,
            vict,
        )
    improve_skill(g, ch, SKILL_SOLARF, 0)
    decCurKI(g, ch, cost, 0)
    char_set_wait(ch, PULSE_3SEC)


# What healing costs, of the healer's max ki, and heals, of the patient's max powerlevel: the first row skill reaches
_HEALING = ((100, 20, 5), (90, 16, 10), (75, 14, 12), (50, 12, 15), (25, 10, 20), (-(2**31), 6, 20))


def _mend(g: GameWorld, ch: char_data, vict: char_data, heal: int) -> None:
    """A healing's mending beyond powerlevel, by ch of vict"""
    self = vict is ch
    # nail's students restore stamina too
    if char_is_nail(ch):
        skill = char_get_skill(ch, SKILL_HEAL)
        share = 0.4 if skill >= 100 else 0.2 if skill >= 60 else 0.1 if skill >= 40 else 0
        if share > 0:
            incCurST(g, vict, int(heal * share), True)
            send_to_char(g, vict, "@GYou feel some of your stamina return as well!@n\r\n")
    null_affect(g, vict, aff_flag.poison)
    null_affect(g, vict, aff_flag.blind)
    if not self:  # quirk: healing yourself leaves these
        if char_aff_flagged(vict, aff_flag.burned):
            send_to_char(g, vict, "Your burns are healed now.\r\n")
            act(g, "$n@w's burns are now healed.@n", True, vict, None, None, act_target(act_to.room))
            char_aff_set(vict, aff_flag.burned, False)
        if is_affected(vict, aff_flag.hydrozap):
            send_to_char(g, vict, "You no longer feel a great thirst.\r\n")
            act(
                g,
                "$n@w no longer looks as if they could drink an ocean.@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.room),
            )
            remove_affect(g, vict, aff_flag.hydrozap)
    for limb in range(4):
        char_set_limb_condition(vict, limb, 100)
    if (
        not char_plr_flagged(vict, player_flag.tail)
        and (char_is_bio(vict) or char_is_icer(vict))
        and not char_is_npc(vict)
    ):
        char_plr_set(vict, player_flag.tail, True)
    if (
        not char_plr_flagged(vict, player_flag.stail)
        and (char_is_saiyan(vict) or char_is_halfbreed(vict))
        and not char_is_npc(vict)
    ):
        char_plr_set(vict, player_flag.stail, True)
    if not self and getCurLF(g, vict) <= getMaxLF(g, vict) * 0.5 and not char_is_android(vict):
        incCurLF(g, vict, int(getMaxLF(g, vict) * 0.35), True)
        send_to_char(g, vict, "You feel that your lifeforce has recovered some!\r\n")


@ported("do_heal")
def do_heal(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not check_skill(g, ch, SKILL_HEAL) or not limb_ok(g, ch, 0):
        return
    if not arg:
        send_to_char(g, ch, "You want to heal WHO?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "You do not see the target here.\r\n")
    if reject(vict, g, ch):
        return
    self = vict is ch

    prob, perc = init_skill(g, ch, SKILL_HEAL), rand_number(g, 0, 110)
    _, cost_divisor, heal_divisor = next(h for h in _HEALING if prob >= h[0])
    cost, heal = cdiv(getMaxKI(g, ch), cost_divisor), cdiv(getEffMaxPL(g, vict), heal_divisor)
    if char_get_bonuses(ch, BONUS_HEALER) > 0:
        heal = int(heal + heal * 0.1)
    if heal < getEffMaxPL(g, vict):
        heal += cdiv(heal, 100) * cdiv(char_get_aff_abils_wis(ch), 4)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki.\r\n")
        return
    if getCurPL(g, vict) >= getEffMaxPL(g, vict):
        send_to_char(g, ch, "You are already at full health.\r\n" if self else "They are already at full health.\r\n")
        return
    if char_get_suppression(vict) > 0 and getCurPL(g, vict) >= cdiv(getEffMaxPL(g, vict), 100) * char_get_suppression(
        vict
    ):
        send_to_char(g, ch, "They are already at full health.\r\n")  # quirk: even of yourself
        return
    prob += cdiv(char_get_aff_abils_intel(ch), 2) + cdiv(char_get_aff_abils_wis(ch), 3)
    if prob < perc:
        if self:
            act_triple(
                g,
                act_msgs(
                    "@WYou place your hands on your body, but fail to concentrate to heal yourself!@n",
                    "",
                    "@C$n@W places $s hands on $s body, but nothing happens.",
                    True,
                ),
                ch,
                None,
                vict,
            )
        else:
            act_triple(
                g,
                act_msgs(
                    "@WYou place your hands near @c$N@W, but fail to concentrate enough to heal them!@n",
                    "@C$n@W places $s hands near you, but nothing happens!@n",
                    "@C$n@W places $s hands near @c$N@W, but nothing happens.",
                    True,
                ),
                ch,
                None,
                vict,
            )
        decCurKI(g, ch, cost, 0)
        improve_skill(g, ch, SKILL_HEAL, 0)
        char_set_wait(ch, PULSE_2SEC)
        return

    if char_get_bonuses(ch, BONUS_HEALER) > 0:
        heal = int(heal + heal * 0.25)
    if self:
        act_triple(
            g,
            act_msgs(
                "@WYou place your hands on your body and an orange glow surrounds you!@n",
                "",
                "@C$n@W places $s hands on $s body and an orange glow surrounds $m.",
                True,
            ),
            ch,
            None,
            vict,
        )
    else:
        act_triple(
            g,
            act_msgs(
                "@WYou place your hands near @c$N@W and an orange glow surrounds $M!@n",
                "@C$n@W places $s hands near you and an orange glow surrounds you!@n",
                "@C$n@W places $s hands near @c$N@W and an orange glow surrounds $M.",
                True,
            ),
            ch,
            None,
            vict,
        )
    decCurKI(g, ch, cost, 0)
    incCurHealth(g, vict, heal, True)
    _mend(g, ch, vict, heal)
    improve_skill(g, ch, SKILL_HEAL, 0)
    # a namekian of nail's teaching learns a little from healing a companion who needed it
    if (not self and (char_get_master(g, vict) is ch or char_get_master(g, ch) is vict or char_get_master(g, ch) is char_get_master(g, vict))
            and char_is_nail(ch) and char_is_namek(ch) and level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) > 0
            and getCurPL(g, vict) <= getEffMaxPL(g, vict) * 0.85 and rand_number(g, 1, 3) == 3):  # fmt: skip
        char_set_exp(ch, int(char_get_exp(ch) + level_exp(ch, char_get_level(ch) + 1) * 0.005))
    char_set_wait(ch, PULSE_2SEC)


@ported("do_barrier")
def do_barrier(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not know_skill(g, ch, SKILL_BARRIER) and not char_get_skill(ch, SKILL_AQUA_BARRIER):
        return
    if not arg:
        send_to_char(g, ch, "[Syntax] barrier < 1-75 | release >\r\n")
        return
    shielded = char_aff_flagged(ch, aff_flag.sanctuary)
    if str_eq_nocase("release", arg):
        if not shielded:
            send_to_char(g, ch, "You don't have a barrier.\r\n")
            return
        act(g, "@BYou dispel your barrier, releasing its energy.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@B$n@B dispels $s barrier, releasing its energy.@n", True, ch, None, None, act_target(act_to.room))
        char_set_barrier(ch, 0)
        char_aff_set(ch, aff_flag.sanctuary, False)
        return
    if shielded:
        send_to_char(g, ch, "You already have a barrier, try releasing it.\r\n")
        return
    if char_get_con_cooldown(ch) > 0:
        send_to_char(g, ch, "You must wait a short period before concentrating again.\r\n")
        return

    # a ki barrier, or a namekian's of water
    ki_barrier = bool(char_get_skill(ch, SKILL_BARRIER))
    skill = SKILL_BARRIER if ki_barrier else SKILL_AQUA_BARRIER
    size = parse_int(arg)
    prob = init_skill(g, ch, SKILL_BARRIER) if ki_barrier else char_get_skill(ch, SKILL_AQUA_BARRIER)
    perc = axion_dice(g, 0)
    cost = int((getMaxKI(g, ch) * 0.01) * (size * 0.5))
    refusal = ""
    if size > prob:
        refusal = "You can not create a barrier that is stronger than your skill in barrier.\r\n"
    elif size < 1:
        refusal = "You have to put at least some ki into the barrier!\r\n"
    elif size > 75:
        refusal = "You can't control a barrier with more than 75 percent!\r\n"
    elif char_get_charge(ch) < cost:
        refusal = "You do not have enough ki charged up!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    if prob < perc:
        act(
            g,
            "@BYou shout as you form a barrier of ki around your body, but you imbalance it and it explodes outward!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@B$n@B shouts as $e forms a barrier of ki around $s body, but it becomes imbalanced and explodes outward!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_set_charge(ch, char_get_charge(ch) - cost)
        improve_skill(g, ch, skill, 2)
        char_set_con_cooldown(ch, 30)
        return
    if ki_barrier:
        act(
            g,
            "@BYou shout as you form a barrier of ki around your body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@B$n@B shouts as $e forms a barrier of ki around $s body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        act(
            g,
            "@BYou shout as you form a barrier of ki and raging waters around your body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@B$n@B shouts as $e forms a barrier of ki and raging waters around $s body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    char_set_barrier(ch, cdiv(getMaxKI(g, ch), 100) * size)
    char_set_charge(ch, char_get_charge(ch) - cost)
    improve_skill(g, ch, skill, 2)
    char_aff_set(ch, aff_flag.sanctuary, True)
    char_set_con_cooldown(ch, 20)


# Where instant transmission can take you without a target
_PLANETS_BY_KI = (
    ("planet-earth", 300),
    ("planet-namek", 10222),
    ("planet-frigid", 4017),
    ("planet-vegeta", 2200),
    ("planet-konack", 8006),
    ("planet-aether", 12024),
)

_SELF_TRANSMISSION = (
    "Moving to yourself would be kinda impossible wouldn't it? If not that then it would at least be pointless.\r\n"
)


def _unreachable(g: GameWorld, ch: char_data, tar: char_data) -> str:
    """Why ch can't reach tar, if they can't"""
    if tar is ch:
        return _SELF_TRANSMISSION
    if char_get_grappling(g, ch) and char_get_grappling(g, ch) is tar:
        return "You are already in the same room with them and are grappling with them!\r\n"
    if not read_sense_memory(g, ch, tar):
        return "You've never sensed them up close so you do not have a good bearing on their ki signal.\r\n"
    if char_get_admlevel(tar) > 0 and char_get_admlevel(ch) < 1:
        return "That immortal prevents you from reaching them.\r\n"
    if char_is_android(tar) or getCurPL(g, tar) < getCurPL(g, ch) * 0.001 + 1:
        return "You can't sense them well enough.\r\n"
    if (
        not room_flagged(g, char_get_in_room(ch), room_flag.al) and room_flagged(g, char_get_in_room(tar), room_flag.al)
    ) or (
        not room_flagged(g, char_get_in_room(ch), room_flag.rhell)
        and room_flagged(g, char_get_in_room(tar), room_flag.rhell)
    ):
        return "They are dead and can't be reached.\r\n"
    if room_flagged(g, char_get_in_room(tar), room_flag.noinstant):
        return "You can not go there as it is a protected area!\r\n"
    return ""


def _cannot_transmit(g: GameWorld, ch: char_data) -> str:
    """Why ch can't use instant transmission at all just now, if they can't"""
    room = char_get_in_room(ch)
    if not char_get_skill(ch, SKILL_SENSE) and not char_plr_flagged(ch, player_flag.sensem):
        return "You can't sense them to go to there!\r\n"
    if char_plr_flagged(ch, player_flag.piloting):
        return "You are busy piloting a ship!\r\n"
    if char_plr_flagged(ch, player_flag.healt):
        return "You are inside a healing tank!\r\n"
    if opt_ge(room, room_vnum(19800)) and opt_le(room, room_vnum(19899)):
        return "@rYou are in a pocket dimension!@n\r\n"
    if (
        room_flagged(g, room, room_flag.rhell)
        or room_flagged(g, room, room_flag.al)
        or room_flagged(g, room, room_flag.hell)
    ):
        return "You can not leave where you are at!\r\n"
    return ""


@ported("do_instant")
def do_instant(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.arenawatch):
        char_prf_set(g, ch, pref_flag.arenawatch, False)
        char_set_arenawatch(ch, -1)
        send_to_char(g, ch, "You stop watching the arena action.\r\n")
    if not know_skill(g, ch, SKILL_INSTANTT):
        return
    why = _cannot_transmit(g, ch)
    if why:
        send_to_char(g, ch, why)
        return
    syntax = "Who or where do you want to instant transmission to? [target | planet-(planet name)]\r\nExample: instant goku\nExample 2: instant planet-earth\r\n"
    if not arg:
        send_to_char(g, ch, syntax)
        return
    skill = char_get_skill(ch, SKILL_INSTANTT)
    # quirk: at exactly 25 it costs nothing
    max_ki = getMaxKI(g, ch)
    cost = (
        cdiv(max_ki, 40)
        if skill > 75
        else cdiv(max_ki, 20)
        if skill > 50
        else cdiv(max_ki, 15)
        if skill > 25
        else cdiv(max_ki, 10)
        if skill < 25
        else 0
    )
    if getCurKI(g, ch) - cost < 0:
        send_to_char(g, ch, "You do not have enough ki to instantaneously move.\r\n")
        return
    perc = axion_dice(g, 0)

    location = room_vnum(0)
    tar: char_data | None = None
    planet = next((room for name, room in _PLANETS_BY_KI if str_eq_nocase(arg, name)), None)
    if planet is not None:
        location = room_vnum(planet)
    else:
        tar = get_char_vis(g, ch, search_target(arg), find_flag.char_world)
        if tar is None:
            send_to_char(g, ch, "@RThat target was not found.@n\r\n{}", syntax)
            return

    if skill < perc or (char_get_fighting(g, ch) and rand_number(g, 1, 2) <= 1):
        if tar is ch:
            send_to_char(g, ch, _SELF_TRANSMISSION)
            return
        send_to_char(g, ch, "You prepare to move instantly but mess up the process and waste some of your ki!\r\n")
        decCurKI(g, ch, cost, 0)
        improve_skill(g, ch, SKILL_INSTANTT, 2)
        char_set_wait(ch, PULSE_2SEC)
        return

    reveal_hiding(g, ch, 0)
    char_set_wait(ch, PULSE_2SEC)
    if tar is None:
        decCurKI(g, ch, cost, 0)
        act(
            g,
            "@wPlacing two fingers on your forehead you close your eyes and concentrate. Accelerating to such a speed that you move faster than light and arrive almost instantly at your destination. Having located the planet by its collective population's ki.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@w$n@w places two fingers on $s forehead and disappears in an instant!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.notvict),
        )
        handle_teleport(g, ch, None, location)
        improve_skill(g, ch, SKILL_INSTANTT, 2)
        return
    why = _unreachable(g, ch, tar)
    if why:
        send_to_char(g, ch, why)
        return
    decCurKI(g, ch, cost, 0)
    act_triple(
        g,
        act_msgs(
            "@wPlacing two fingers on your forehead you close your eyes and concentrate. Accelerating to such a speed that you move through the molecules of the universe faster than the speed of light. You stop as you arrive at $N@w!@n",
            "@w$n@w appears in an instant out of nowhere right next to you!@n",
            "@w$n@w places two fingers on $s forehead and disappears in an instant!@n",
            True,
        ),
        ch,
        None,
        tar,
    )
    char_plr_set(ch, player_flag.transmission, True)
    handle_teleport(g, ch, tar, room_vnum(0))
    improve_skill(g, ch, SKILL_INSTANTT, 2)


@ported("do_transform")
def do_transform(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not race_can_transform(char_get_race(ch)):
        send_to_char(g, ch, "You do not have a transformation.\r\n")
        return
    npc = char_is_npc(ch)
    # R: Hidden transformation stuff following this
    if not npc and getBasePL(ch) < 50000:
        send_to_char(g, ch, "@RYou are too weak to comprehend transforming!@n\r\n")
        return
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    # Called with no argument - display transformation information
    if not arg:
        race_display_forms(g, ch)
        if trans_req(ch, 1) > 0:
            race_display_trans_req(g, ch)
        return
    cur_form = race_current_form(g, ch)
    can_revert = race_can_revert(char_get_race(ch))
    # If we are in kaioken or something weird like that, prevent transforming.
    if not race_check_can_transform(g, ch):
        return

    if str_eq_nocase("revert", arg):
        if not can_revert:
            send_to_char(g, ch, "That would be unthinkable.\r\n")
            return
        if cur_form.flag is None:
            send_to_char(g, ch, "You are not transformed.\r\n")
            return
        if char_get_charge(ch) > 0:
            acmd("do_charge")(g, ch, "release", 0, 0)
        race_echo_revert(g, ch, race_flag_to_tier(cur_form.flag))
        char_plr_set(ch, cur_form.flag, False)
        if arg2:  # revert and transform anew
            do_transform(g, ch, arg2, 0, 0)
        return

    trans = race_find_form(ch, arg)
    if trans is None:
        send_to_char(g, ch, "You don't have that form.\r\n")
        return
    to_tier = race_flag_to_tier(trans.flag)
    # quirk: reads player_flag.killer (flag 0), meant the form's flag, for a form without one
    trans_flag = trans.flag if trans.flag is not None else player_flag.killer
    if char_plr_flagged(ch, trans_flag):
        send_to_char(g, ch, "You are already in that form! Try 'revert'.\r\n")
        return
    if not npc and getBasePL(ch) < trans_req(ch, to_tier):
        send_to_char(g, ch, "You are not strong enough to handle that transformation!\r\n")
        return
    if not npc and getCurST(g, ch) <= getMaxST(g, ch) * trans.drain:
        send_to_char(g, ch, "You do not have enough stamina!")
        return
    # Pay the price to unlock form if necessary.
    if not npc and not race_check_trans_unlock(g, ch, to_tier):
        return

    if cur_form.flag is not None:
        char_plr_set(ch, cur_form.flag, False)
    # The stats are applied automatically just by having the flag.
    char_plr_set(ch, trans_flag, True)
    race_echo_transform(g, ch, to_tier)
    reveal_hiding(g, ch, 0)  # No way is this a stealthy process...
    if race_has_noisy_transformations(char_get_race(ch)):
        zone = find_zone_by_thing(g, char_get_in_room(ch))
        if zone is not None:
            send_to_zone(g, "An explosion of power ripples through the surrounding area!\r\n", zone)
    send_to_sense(g, 0, "You sense a nearby power grow unbelievably!", ch)
    send_to_scouter(
        g, str_format("@D[@GBlip@D]@r Transformed Powerlevel@D: [@Y{}@D]", add_commas(getCurPL(g, ch))), ch, 1, 0
    )


@dataclass(frozen=True, slots=True)
class _medical_product:
    """What a TCX-Medical Equipment Construction Kit can make, by aid's word for it"""

    word: str
    vnum: int
    skill: int  # the first aid it takes
    difficulty: int  # added to the roll against it
    failed: str
    made: str
    made_seen: str


_MEDICAL_PRODUCTS = (
    _medical_product("adrenex", 381, 65, 15,
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. As you begin to construct an Andrenex Adreneline Injector you screw up and end up breaking the water tight seal. The adreneline leaks out and is wasted.@n",
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. Your knowledge in basic medical devices and treatments helps you as you successfully construct an Adrenex Adreneline Injector@n",
                     "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A moment later $e holds up a completed Adrenex Adreneline Injector!@n"),
    _medical_product("antitoxin", 383, 40, 5,
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. As you complete the Antitoxin Injector you notice that you didn't seal the syringe properly and it all leaks out.@n",
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. Your knowledge in basic medical devices and treatments helps you as you successfully assemble the Antitoxin Injector.@n",
                     "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A moment later $e holds up a completed Antitoxin Injector!@n"),
    _medical_product("salve", 382, 50, 10,
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. As you go to put the salve ingredients into the kit's salve compartment and set the temperature you accidentally set it too high. The salve is burned and ruined. Yes you managed to burn a burn salve.@n",
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. Your knowledge in basic medical devices and treatments helps you as you successfully boil a burn salve to perfection and it is automatically placed in a jar.@n",
                     "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A moment later $e holds up a jar of burn salve!@n"),
    _medical_product("formula-82", 385, 40, 15,
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. As you complete a vial of Formula 82 you notice that you read the mixture measurements wrong. You dispose of the vile vial immediately.@n",
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. Your knowledge in basic medical devices and treatments helps you as you successfully assemble a vial of Formula 82.@n",
                     "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A moment later $e holds up a completed Vial of Formula 82!@n"),
)  # fmt: skip


def _construct_aid(g: GameWorld, ch: char_data, p: _medical_product, kit: obj_data) -> None:
    """aid (product): one made with a construction kit, which is used up either way"""
    if char_get_skill(ch, SKILL_FIRST_AID) < p.skill:
        send_to_char(g, ch, "You need at least a skill level of {:d} in First Aid.\r\n", p.skill)
        return
    if char_get_skill(ch, SKILL_FIRST_AID) < axion_dice(g, p.difficulty):
        act(g, p.failed, True, ch, None, None, act_target(act_to.actor))
        act(
            g,
            "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A frown forms on $s face as it appears that $e has failed.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        extract_obj(g, kit)
    else:
        act(g, p.made, True, ch, None, None, act_target(act_to.actor))
        act(g, p.made_seen, True, ch, None, None, act_target(act_to.room))
        product = nn(read_object(g, obj_vnum(p.vnum)))
        add_unique_id(g, product)
        obj_to_char(g, product, ch)
        extract_obj(g, kit)
        improve_skill(g, ch, SKILL_FIRST_AID, 1)
    char_set_wait(ch, PULSE_3SEC)


def _bandage(g: GameWorld, ch: char_data, target: str, bandages: obj_data) -> None:
    """aid (anything else) (target): bandaging their wounds"""
    vict = find_char(g, ch, search_target(target), find_flag.char_room, "Apply first aid to who?\r\n")
    if reject(vict, g, ch):
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "What ever for?\r\n")
        return
    if char_is_android(vict):
        send_to_char(g, ch, "They are an android!\r\n")
        return
    if char_plr_flagged(vict, player_flag.bandaged) or char_aff_flagged(vict, aff_flag.spirit):
        send_to_char(
            g,
            ch,
            "They are already bandaged!\r\n"
            if char_plr_flagged(vict, player_flag.bandaged)
            else "The dead don't need first aid.\r\n",
        )
        char_set_wait(ch, PULSE_3SEC)
        return
    if vict is not ch:
        send_to_char(g, ch, "You attempt to lend first aid to {}.\r\n", char_get_name(vict))
    act(g, "$n attempts to bandage $N's wounds.", True, ch, None, vict, act_target(act_to.room))
    if char_get_skill(ch, SKILL_FIRST_AID) + 1 > axion_dice(g, 0):
        send_to_char(g, ch, "You bandage {}'s wounds.\r\n", char_get_name(vict))
        roll = int(cdiv(getEffMaxPL(g, vict), 100) * cdiv(char_get_aff_abils_wis(ch), 4) + getEffMaxPL(g, vict) * 0.25)
        if char_get_bonuses(ch, BONUS_HEALER) > 0:
            roll = int(roll + roll * 0.1)
        incCurHealth(g, vict, roll, True)
        send_to_char(g, vict, "Your wounds are bandaged by {}!\r\n", char_get_name(ch))
        act(g, "$n's wounds are stablized by $N!", True, vict, None, ch, act_target(act_to.notvict))
        char_plr_set(vict, player_flag.bandaged, True)
    elif vict is not ch:
        send_to_char(g, ch, "You fail to bandage their wounds properly, wasting the set of bandages...\r\n")
        act(
            g,
            "$N fails to bandage $n's wounds properly, wasting an entire set of bandages...",
            True,
            vict,
            None,
            ch,
            act_target(act_to.notvict),
        )
        act(
            g,
            "$N fails to bandage your wounds properly, wasting an entire set of bandages...",
            True,
            vict,
            None,
            ch,
            act_target(act_to.actor),
        )
    else:
        act(
            g,
            "$N fails to bandage $s wounds properly, wasting an entire set of bandages...",
            True,
            vict,
            None,
            ch,
            act_target(act_to.notvict),
        )
        act(
            g,
            "You fail to bandage your wounds properly, wasting an entire set of bandages...",
            True,
            vict,
            None,
            ch,
            act_target(act_to.vict),
        )
    extract_obj(g, bandages)
    improve_skill(g, ch, SKILL_FIRST_AID, 1)
    char_set_wait(ch, PULSE_3SEC)


@ported("do_aid")
def do_aid(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if char_is_npc(ch):
        return
    if not arg:
        send_to_char(
            g,
            ch,
            "Syntax: aid heal (target)\r\n        aid adrenex\r\n        aid antitoxin\r\n        aid salve\r\n        aid formula-82\r\n",
        )
        return
    # a product made with a construction kit (380), or else bandages (47)
    product = next((p for p in _MEDICAL_PRODUCTS if str_eq_nocase(arg, p.word)), None)
    constructing = product is not None
    supplies = _sound_kit(g, ch, 380 if constructing else 47)
    if supplies is None:
        send_to_char(
            g,
            ch,
            "You need a TCX-Medical Equipment Construction Kit.\r\n"
            if constructing
            else "You need bandages to be able to use first aid.\r\n",
        )
        return
    if product is not None:
        _construct_aid(g, ch, product, supplies)
    else:
        _bandage(g, ch, arg2, supplies)


@ported("do_aura")
def do_aura(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    refusal = ""
    if not arg:
        refusal = "Syntax: aura light\r\n"
    elif char_get_charge(ch):
        refusal = "You can't focus enough on this while charging."
    elif char_plr_flagged(ch, player_flag.powerup):
        refusal = "You are busy powering up!\r\n"
    elif not str_eq_nocase(arg, "light"):
        return
    elif char_get_skill(ch, SKILL_FOCUS) < 75 or char_get_skill(ch, SKILL_CONCENTRATION) < 75:
        refusal = "You need at least a skill level of 75 in Focus and Concentration to use this.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    if char_plr_flagged(ch, player_flag.auralight):
        send_to_char(g, ch, "Your aura fades as you stop shining light.\r\n")
        act(g, "$n's aura fades as they stop shining light on the area.", True, ch, None, None, act_target(act_to.room))
        char_plr_set(ch, player_flag.auralight, False)
        room_set_light(g, char_get_in_room(ch), room_get_light(g, char_get_in_room(ch)) - 1)
        return
    if getCurKI(g, ch) <= getMaxKI(g, ch) * 0.12:
        send_to_char(g, ch, "You don't have enough KI to do that.\r\n")
        return
    if char_get_in_room(ch) is not None:
        room_set_light(g, char_get_in_room(ch), room_get_light(g, char_get_in_room(ch)) + 1)
    reveal_hiding(g, ch, 0)
    decCurKIPercent(g, ch, 0.12, 0)
    send_to_char(
        g,
        ch,
        "A bright {} aura begins to burn around you as you provide light to the surrounding area!\r\n",
        aura_types[char_get_aura(ch)],
    )
    act(
        g,
        str_format(
            "@wA {} aura flashes up brightly around $n@w as they provide light to the area.@n",
            aura_types[char_get_aura(ch)],
        ),
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    char_plr_set(ch, player_flag.auralight, True)
