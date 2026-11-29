"""Limits and gains, as libs/dbat/src/systems/local_limits.cpp: so far set_title() and run_autowiz(), which making a
player uses."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable

from dbat.commands.command import acmd
from dbat.commands.other.rp import hint_system
from dbat.consts import (
    ADMLVL_GOD,
    ADMLVL_IMMORT,
    BONUS_DESTROYER,
    BONUS_HEALTHY,
    BONUS_LATE,
    CON_DISCONNECT,
    DRUNK,
    HUNGER,
    IMMLIST_FILE,
    ITEM_HATCH,
    ITEM_LIGHT,
    ITEM_PORTAL,
    LOG_BRF,
    LOG_CMP,
    NUM_WEARS,
    POS_FIGHTING,
    POS_INCAP,
    POS_MORTALLYW,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    POS_STUNNED,
    PREFERENCE_KI,
    SECT_WATER_NOSWIM,
    SKILL_AQUA_BARRIER,
    SKILL_BARRIER,
    SKILL_CONCENTRATION,
    SKILL_FIRESHIELD,
    SKILL_KAIOKEN,
    SKILL_POSE,
    SKILL_TELEPATHY,
    SKY_RAINING,
    THIRST,
    VAL_HATCH_DEST,
    VAL_LIGHT_HOURS,
    VAL_LIGHT_TIME,
    WEAR_SH,
    WIZLIST_FILE,
    act_to,
    aff_flag,
    dirs,
    extra_flag,
    mob_flag,
    obj_trig,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.db.players.aliases import write_aliases
from dbat.db.players.pfile import save_char
from dbat.db.text.textfiles import reboot_wizlists
from dbat.dg.dg_triggers import timer_otrigger
from dbat.entities.accessors import (
    char_get_absorbs,
    char_get_admlevel,
    char_get_aff_abils_con,
    char_get_barrier,
    char_get_bonuses,
    char_get_carry_weight,
    char_get_charge,
    char_get_class_level,
    char_get_conditions,
    char_get_equipment,
    char_get_exp,
    char_get_fighting,
    char_get_foodr,
    char_get_genome,
    char_get_in_room,
    char_get_inventory,
    char_get_invis_level,
    char_get_kaioken,
    char_get_limb_condition,
    char_get_linker,
    char_get_load_room,
    char_get_mindlink,
    char_get_poisonby,
    char_get_position,
    char_get_preference,
    char_get_real_abils_cha,
    char_get_real_abils_con,
    char_get_real_abils_dex,
    char_get_real_abils_intel,
    char_get_real_abils_str,
    char_get_real_abils_wis,
    char_get_regen,
    char_get_relax_count,
    char_get_sits,
    char_get_sleeptime,
    char_get_starphase,
    char_get_suppression,
    char_get_tail_growth,
    char_get_timer,
    char_get_was_in_room,
    char_set_absorbs,
    char_set_aggtimer,
    char_set_barrier,
    char_set_carry_weight,
    char_set_charge,
    char_set_class_level,
    char_set_conditions,
    char_set_exp,
    char_set_foodr,
    char_set_limb_condition,
    char_set_load_room,
    char_set_position,
    char_set_real_abils_cha,
    char_set_real_abils_con,
    char_set_real_abils_dex,
    char_set_real_abils_intel,
    char_set_real_abils_str,
    char_set_real_abils_wis,
    char_set_relax_count,
    char_set_sits,
    char_set_sleeptime,
    char_set_tail_growth,
    char_set_timer,
    char_set_was_in_room,
    obj_by_id,
    obj_get_carried_by,
    obj_get_contains,
    obj_get_cost,
    obj_get_healcharge,
    obj_get_in_obj,
    obj_get_in_room,
    obj_get_lload,
    obj_get_name,
    obj_get_short_description,
    obj_get_sitting,
    obj_get_timer,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
    obj_get_worn_by,
    obj_set_healcharge,
    obj_set_sitting,
    obj_set_timer,
    obj_set_value,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    calcGravCost,
    char_aff_flagged,
    char_aff_set,
    char_gain_tail,
    char_get_carried_by,
    char_get_class,
    char_get_level,
    char_get_name,
    char_get_racial_pref,
    char_get_skill,
    char_in_arena,
    char_is_affected,
    char_is_android,
    char_is_andsix,
    char_is_arlian,
    char_is_bardock,
    char_is_bio,
    char_is_dabura,
    char_is_demon,
    char_is_female,
    char_is_frieza,
    char_is_ginyu,
    char_is_halfbreed,
    char_is_hoshijin,
    char_is_human,
    char_is_humanoid,
    char_is_icer,
    char_is_kabito,
    char_is_kanassan,
    char_is_konatsu,
    char_is_krane,
    char_is_mutant,
    char_is_nail,
    char_is_namek,
    char_is_npc,
    char_is_outside,
    char_is_piccolo,
    char_is_roshi,
    char_is_saiyan,
    char_is_tapion,
    char_mob_flagged,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    cureStatusKnockedOut,
    decCurHealth,
    decCurHealthPercent,
    decCurKI,
    decCurST,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    getCurCarriedWeight,
    getCurKI,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxKI,
    getMaxST,
    getPercentOfMaxHealth,
    getPercentOfMaxKI,
    improve_skill,
    incCurHealth,
    incCurKI,
    incCurLFPercent,
    incCurST,
    is_affected,
    isFullLF,
    isFullVitals,
    null_affect,
    remove_affect,
    remove_kaioken,
    restoreLF,
    send_to_char,
)
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_char, each_obj, first_char, obj_contents, room_people
from dbat.entities.object_utils import obj_extra_flagged, obj_is_corpse
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import (
    char_from_room,
    char_to_room,
    find_vehicle_by_vnum,
    obj_from_obj,
    obj_to_obj,
    obj_to_room,
)
from dbat.entities.room_utils import (
    cook_element,
    room_flagged,
    room_get_dmg,
    room_get_geffect,
    room_get_light,
    room_get_timed,
    room_of,
    room_sect,
    room_set_geffect,
    room_set_light,
    room_set_timed,
    room_sunken,
)
from dbat.net.messages import act, act_target, send_to_room
from dbat.structs import GameWorld, char_data, flag_set, id_list, obj_data, obj_vnum, room_vnum
from dbat.systems.class_ import advance_level, level_exp
from dbat.systems.fight import death_cry, die, group_gain, mutant_limb_regen, solo_gain, stop_fighting, update_pos
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, int32, int64, nn
from dbat.util.formatting import str_format
from dbat.util.log import log_death_trap, mud_log, mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import opt_le, raw_or_none
lazy from dbat.commands.act_item import auction_obj
lazy from dbat.commands.act_movement import has_o2
lazy from dbat.commands.other.dragonballs import dball_count
lazy from dbat.db.objsave import Crash_rentsave
lazy from dbat.entities.extract import extract_char, extract_obj

__all__ = [
    "gain_condition",
    "gain_exp",
    "gain_exp_regardless",
    "gain_level",
    "point_update",
    "run_autowiz",
    "set_title",
    "timed_dt",
]


def set_title(g: GameWorld, ch: char_data | None, title: str) -> None:
    """quirk: titles are disabled, and setting one only says so."""
    if ch is not None:
        send_to_char(
            g, ch, "Title is disabled for the time being while Iovan works on a brand new and fancier title system.\r\n"
        )


def run_autowiz(g: GameWorld) -> None:
    """Rewrites the wizlist and immlist with the autowiz program, if the config says to."""
    if g.config_info.autowiz.use_autowiz:
        cmd = str_format("nice ../bin/autowiz {:d} {} {:d} {} {:d} &", g.config_info.autowiz.min_wizlist_lev, WIZLIST_FILE,
                         ADMLVL_IMMORT, IMMLIST_FILE, os.getpid())  # fmt: skip
        mudlog(g, LOG_CMP, ADMLVL_IMMORT, False, "Initiating autowiz.")
        subprocess.run(cmd, shell=True, check=False)  # the C++'s system(): a program of the game's own
        reboot_wizlists(g)


def timed_dt(g: GameWorld, ch: char_data | None) -> None:
    """With no ch, every room's death-trap timer counted down and each player in a timed death trap checked (BY
    -WELCOR); with ch, ch's room's timer started, or its people killed if it has run out."""
    from dbat.entities.extract import extract_char  # extract reaches the limits

    if ch is None:
        for rrnum in g.rooms.vnums():
            room_set_timed(g, rrnum, room_get_timed(g, rrnum) - (room_get_timed(g, rrnum) != -1))
        for vict in each_char(g):
            if char_is_npc(vict) or vict.in_room is None or not room_flagged(g, vict.in_room, room_flag.timed_dt):
                continue
            timed_dt(g, vict)
        return

    if room_get_timed(g, ch.in_room) < 0:
        room_set_timed(g, ch.in_room, rand_number(g, 2, 5))
        return

    if room_get_timed(g, ch.in_room) == 0:
        for vict in room_people(g, ch.in_room):
            if char_is_npc(vict) or char_get_admlevel(vict) >= ADMLVL_IMMORT:
                continue
            if char_plr_flagged(vict, player_flag.notdeadyet):  # the dead already: extract_char() just sets it
                continue
            log_death_trap(g, vict)
            death_cry(g, vict)
            extract_char(g, vict)


def _mind_read(g: GameWorld, ch: char_data, gain: int, wide: bool) -> tuple[int, int]:
    """Some of ch's gain taken by whoever reads ch's mind, if their levels are near enough: the gain left, and the
    amount read (0 for none). The read is held to an int at under level 100, as the C++ holds it."""
    from dbat.net.messages import act, act_target

    reader = nn(char_get_mindlink(g, ch))
    if char_get_level(ch) + 20 < char_get_level(reader) or char_get_level(ch) - 20 > char_get_level(reader):
        send_to_char(g, reader, "The level difference between the two of you is too great to gain from mind read.\r\n")
        return gain, 0
    act(g, "@GYou've absorbed some new experiences from @W$n@G!@n", False, ch, None, reader, act_target(act_to.vict))
    read = int(gain * 0.12) if wide else int32(int(gain * 0.12))
    gain -= read
    given = read if read != 0 else 1
    gain_exp(g, reader, given)
    act(
        g,
        "@RYou sense that @W$N@R has stolen some of your experiences with $S mind!@n",
        False,
        ch,
        None,
        reader,
        act_target(act_to.actor),
    )
    return gain, read


def gain_exp(g: GameWorld, ch: char_data, gain: int) -> None:
    """Experience gained (or lost): capped, shared with a mind reader, and at level 100 turned into PL, ki and
    stamina instead."""
    gain = min(gain, 20000000)

    if char_in_arena(g, ch):
        send_to_char(g, ch, "EXP CANCEL: You can not gain experience from the arena.\r\n")
        return

    if char_aff_flagged(ch, aff_flag.wunjo):
        gain = int(gain + gain * 0.15)
    if char_plr_flagged(ch, player_flag.immortal):
        gain = int(gain * 0.95)

    diff = int(gain * 0.15)

    if not char_is_npc(ch) and char_get_level(ch) < 1:
        return

    if char_is_npc(ch):
        # A kill pays at least 1, which can be more than the mob had.
        char_set_exp(ch, max(0, char_get_exp(ch) + gain))
        return

    if gain > 0:
        gain = min(g.config_info.play.max_exp_gain, gain)  # put a cap on the max gain per kill
        obj = char_get_equipment(ch, WEAR_SH)
        if obj is not None and obj_get_vnum(g, obj) == obj_vnum(1127):
            spar = gain
            gain = int(gain + gain * 2.5)
            spar = gain - spar
            send_to_char(g, ch, "@D[@BBooster EXP@W: @G+{}@D]\r\n", add_commas(spar))
        if char_get_level(ch) < 100:
            if char_get_mindlink(g, ch) is not None and gain > 0 and not char_get_linker(ch):
                gain, _ = _mind_read(g, ch, gain, False)
            difff = level_exp(ch, char_get_level(ch) + 1) * 5
            if (
                char_get_level(ch) <= 90
                and (
                    level_exp(ch, char_get_level(ch) + 1) - (char_get_exp(ch) + gain)
                    <= (level_exp(ch, char_get_level(ch) + 1) - difff)
                )
            ) or (char_get_level(ch) >= 91 and level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) <= -1):
                send_to_char(g, ch, "@WYou -@RNEED@W- to @ylevel@W you can't hold any more experience.@n\r\n")
            else:
                char_set_exp(ch, char_get_exp(ch) + gain)
        if char_get_level(ch) < 100 and char_get_exp(ch) >= level_exp(ch, char_get_level(ch) + 1):
            send_to_char(g, ch, "@rYou have earned enough experience to gain a @ylevel@r.@n\r\n")

        if char_get_level(ch) == 100 and char_get_admlevel(ch) < 1:
            if char_is_kanassan(ch) or char_is_demon(ch):
                diff = int(diff * 1.3)
            if char_is_android(ch):
                diff = int(diff * 1.2)
            if char_get_mindlink(g, ch) is not None and gain > 0 and not char_get_linker(ch):
                gain, read = _mind_read(g, ch, gain, True)
                diff = int(diff - read * 0.15)
            if rand_number(g, 1, 5) >= 2:
                gainBasePL(ch, int(diff * 0.8) if char_is_human(ch) else diff, False)
                send_to_char(g, ch, "@D[@G+@Y{} @RPL@D]@n ", add_commas(diff))
            if rand_number(g, 1, 5) >= 2:
                gainBaseST(ch, int(diff * 0.85) if char_is_halfbreed(ch) else diff, False)
                send_to_char(g, ch, "@D[@G+@Y{} @gSTA@D]@n ", add_commas(diff))
            if rand_number(g, 1, 5) >= 2:
                gainBaseKI(ch, diff, False)
                send_to_char(g, ch, "@D[@G+@Y{} @CKi@D]@n", add_commas(diff))
    elif gain < 0:
        gain = max(-g.config_info.play.max_exp_loss, gain)  # Cap max exp lost per death
        char_set_exp(ch, char_get_exp(ch) + gain)
        if char_get_exp(ch) < 0:
            char_set_exp(ch, 0)


_HUNGRY = {1: "You are extremely hungry!\r\n", 9: "You are hungry!\r\n", 19: "You could use something to eat.\r\n"}
_THIRSTY = {
    1: "You are extremely thirsty!\r\n",
    9: "Your throat is pretty dry!\r\n",
    19: "You could use something to drink.\r\n",
}


def gain_condition(g: GameWorld, ch: char_data, condition: int, value: int) -> None:
    """A player's hunger, thirst or drunkenness changed by value (held to 0 to 48), and what they feel of it."""
    if char_is_npc(ch) or char_is_android(ch):
        return
    if char_get_conditions(g, ch, condition) < 0:
        return
    if opt_le(ch.in_room, room_vnum(1)):
        return
    if char_plr_flagged(ch, player_flag.writing):
        return

    intoxicated = char_get_conditions(g, ch, DRUNK) > 0
    now = char_get_conditions(g, ch, condition)
    if now >= 0:
        if value > 0:
            char_set_conditions(g, ch, condition, 48 if now + value > 48 else now + value)
        else:
            char_set_conditions(g, ch, condition, 0 if now + value < 0 else now + value)

    now = char_get_conditions(g, ch, condition)
    if condition == HUNGER:
        said = next((says for first, says in _HUNGRY.items() if first <= now <= first + 2), None)
        if said is not None:
            send_to_char(g, ch, said)
    elif condition == THIRST:
        said = next((says for first, says in _THIRSTY.items() if first <= now <= first + 2), None)
        if said is not None:
            send_to_char(g, ch, said)
    elif condition == DRUNK and intoxicated and char_get_conditions(g, ch, DRUNK) <= 0:
        send_to_char(g, ch, "You are now sober.\r\n")


def gain_level(g: GameWorld, ch: char_data, whichclass: int) -> None:
    """ch a level up, if their experience is enough."""
    if whichclass < 0:
        whichclass = char_get_class(ch)
    if char_get_level(ch) < 100 and char_get_exp(ch) >= level_exp(ch, char_get_level(ch) + 1):
        char_set_class_level(ch, char_get_class_level(ch) + 1)
        advance_level(g, ch, whichclass)
        mudlog(g, LOG_BRF, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True, "{} advanced level to level {:d}.",
               char_get_name(ch), char_get_level(ch))  # fmt: skip
        send_to_char(g, ch, "You rise a level!\r\n")
        char_set_exp(ch, char_get_exp(ch) - level_exp(ch, char_get_level(ch)))
        write_aliases(g, ch)
        save_char(g, ch)


def gain_exp_regardless(g: GameWorld, ch: char_data, gain: int) -> None:
    """Experience gained (or lost) past any cap: a player rising as many levels as it makes."""
    is_altered = False
    num_levels = 0

    gain = int(gain * float(g.config_info.play.exp_multiplier))
    char_set_exp(ch, char_get_exp(ch) + gain)
    if char_get_exp(ch) < 0:
        char_set_exp(ch, 0)

    if not char_is_npc(ch):
        while char_get_level(ch) < g.config_info.play.level_cap - 1 and char_get_exp(ch) >= level_exp(
            ch, char_get_level(ch) + 1
        ):
            char_set_class_level(ch, char_get_class_level(ch) + 1)
            num_levels += 1
            advance_level(g, ch, char_get_class(ch))
            is_altered = True

        if is_altered:
            mudlog(g, LOG_BRF, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True,
                   "{} advanced {:d} level{} to level {:d}.", char_get_name(ch), num_levels,
                   "" if num_levels == 1 else "s", char_get_level(ch))  # fmt: skip
            if num_levels == 1:
                send_to_char(g, ch, "You rise a level!\r\n")
            else:
                send_to_char(g, ch, "You rise {:d} levels!\r\n", num_levels)


# ---- point_update(): the game hour's regeneration and timers (a third of an hour, in fact) ----

sick_fail = 2


def _plus(gain: int, x: float) -> int:
    """gain += x, with x a double: worked out in doubles, then truncated back into the int64."""
    return int64(int(gain + x))


def _times(gain: int, x: float) -> int:
    """gain = gain * x, with x a double."""
    return int64(int(gain * x))


def _barrier_shed(g: GameWorld, ch: char_data) -> None:
    if not char_aff_flagged(ch, aff_flag.sanctuary):
        return
    if char_get_skill(ch, SKILL_AQUA_BARRIER) > 0:
        return
    chance = axion_dice(g, 0)
    barrier = char_get_skill(ch, SKILL_BARRIER)
    concentrate = char_get_skill(ch, SKILL_CONCENTRATION)
    rate = next((r for least, r in _BARRIER_RATES if barrier >= least), 0.3)
    loss = int64(int(long_double_times(char_get_barrier(ch), rate)))
    recharge = 0
    if concentrate >= chance:
        recharge = _times(loss, 0.5)
    char_set_barrier(ch, char_get_barrier(ch) - loss)
    if char_get_barrier(ch) <= 0:
        char_set_barrier(ch, 0)
        act(g, "@cYour barrier disappears.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@c$n@c's barrier disappears.@n", True, ch, None, None, act_target(act_to.room))
    else:
        act(g, "@cYour barrier loses some energy.@n", True, ch, None, None, act_target(act_to.actor))
        send_to_char(g, ch, "@D[@C{}@D]@n\r\n", add_commas(loss))
        act(g, "@c$n@c's barrier sends some sparks into the air as it seems to get a bit weaker.@n", True, ch, None, None,
            act_target(act_to.room))  # fmt: skip
    if recharge > 0 and getCurKI(g, ch) < getMaxKI(g, ch):
        incCurKI(g, ch, recharge, True)
        send_to_char(g, ch, "@CYou reabsorb some of the energy lost into your body!@n\r\n")


# The barrier's loss each update, by the barrier skill: (at least, rate), 0.3 below 20
_BARRIER_RATES = ((100, 0.01), (95, 0.02), (90, 0.04), (80, 0.08), (70, 0.10), (60, 0.15), (50, 0.20), (40, 0.25),
                  (30, 0.27), (20, 0.29))  # fmt: skip


def _healthy_check(g: GameWorld, ch: char_data) -> None:
    """If they have the Healthy trait then they have a chance to lose each of these"""
    if not char_get_bonuses(ch, BONUS_HEALTHY) or char_get_position(ch) != POS_SLEEPING:
        return
    roll = rand_number(g, 1, 100)
    lucky = roll >= 70
    change = False
    if char_aff_flagged(ch, aff_flag.shocked) and lucky:
        char_aff_set(ch, aff_flag.shocked, False)
        change = True
    if char_aff_flagged(ch, aff_flag.mbreak) and lucky:
        char_aff_set(ch, aff_flag.mbreak, False)
        change = True
    if is_affected(ch, aff_flag.wither) and lucky:
        remove_affect(g, ch, aff_flag.wither)
        save_char(g, ch)
        change = True
    if char_aff_flagged(ch, aff_flag.curse) and lucky:
        char_aff_set(ch, aff_flag.curse, False)
        change = True
    if char_aff_flagged(ch, aff_flag.poison) and lucky:
        null_affect(g, ch, aff_flag.poison)
        change = True
    if char_is_affected(ch, aff_flag.paralyze) and lucky:
        null_affect(g, ch, aff_flag.paralyze)
        change = True
    if char_is_affected(ch, aff_flag.para) and lucky:
        null_affect(g, ch, aff_flag.para)
        change = True
    if char_aff_flagged(ch, aff_flag.blind) and lucky:
        null_affect(g, ch, aff_flag.blind)
        change = True
    if is_affected(ch, aff_flag.hydrozap) and lucky:
        remove_affect(g, ch, aff_flag.hydrozap)
        save_char(g, ch)
        change = True
    if char_aff_flagged(ch, aff_flag.knocked) and lucky:
        char_aff_set(ch, aff_flag.knocked, False)
        char_set_position(ch, POS_SITTING)
        change = True
    if change:
        send_to_char(g, ch, "@CYou feel your body recover from all its ailments!@n\r\n")


def _wearing_stardust(g: GameWorld, ch: char_data) -> bool:
    """quirk: 26 pieces of stardust armour, with only NUM_WEARS - 1 places to wear them: never"""
    count = 0
    for i in range(1, NUM_WEARS):
        obj = char_get_equipment(ch, i)
        if obj is not None and raw_or_none(obj_get_vnum(g, obj)) in range(1110, 1120):
            count += 1
    return count == 26


def _in_regen_room(g: GameWorld, ch: char_data) -> bool:
    """A regen room, or a badly damaged one for a Destroyer."""
    where = char_get_in_room(ch)
    return room_flagged(g, where, room_flag.regen) or (
        char_get_bonuses(ch, BONUS_DESTROYER) > 0 and room_get_dmg(g, where) >= 75
    )


def _sits_on(g: GameWorld, ch: char_data, vnum: int) -> bool:
    chair = char_get_sits(g, ch)
    return chair is not None and obj_get_vnum(g, chair) == obj_vnum(vnum)


def _standing_hoshijin_bonus(ch: char_data) -> bool:
    """Only a Hoshijin in a star phase gains more standing; everyone else, a quarter."""
    return char_is_hoshijin(ch) and char_get_starphase(ch) > 0


def _weather_and_place(g: GameWorld, ch: char_data, gain: int, arlian_mult: int) -> int:
    """A female Arlian outdoors gains more."""
    if char_is_arlian(ch) and char_is_female(ch) and char_is_outside(g, ch):
        gain *= arlian_mult
    return gain


def _kanassan_hoshijin_tank(g: GameWorld, ch: char_data, gain: int) -> int:
    """Kanassans in rain and underwater, Hoshijin in a star phase, and the healing tank gain more."""
    if char_is_kanassan(ch) and g.weather_info.sky == SKY_RAINING and char_is_outside(g, ch):
        gain = _plus(gain, gain * 0.1)
    if char_is_kanassan(ch) and room_sunken(g, char_get_in_room(ch)):
        gain *= 16
    if char_is_hoshijin(ch) and char_get_starphase(ch) > 0:
        gain *= 2
    if char_plr_flagged(ch, player_flag.healt) and char_get_sits(g, ch) is not None:
        gain *= 20
    return gain


def _mana_gain(g: GameWorld, ch: char_data) -> int:
    """manapoint gain pr. game hour"""
    gain = 0
    if char_is_npc(ch):
        gain = cdiv(getMaxKI(g, ch), 70)  # Neat and fast
    else:
        if _in_regen_room(g, ch):
            if char_is_konatsu(ch):
                gain = cdiv(getMaxKI(g, ch), 12)
            if char_is_mutant(ch):
                gain = cdiv(getMaxKI(g, ch), 11)
            if char_is_arlian(ch):
                gain = cdiv(getMaxKI(g, ch), 30)
            if not char_is_konatsu(ch) and not char_is_mutant(ch):
                gain = cdiv(getMaxKI(g, ch), 10)
        elif not room_flagged(g, char_get_in_room(ch), room_flag.regen):
            if char_is_konatsu(ch):
                gain = cdiv(getMaxKI(g, ch), 15)
            if char_is_mutant(ch):
                gain = cdiv(getMaxKI(g, ch), 13)
            if not char_is_konatsu(ch) and not char_is_mutant(ch):
                gain = cdiv(getMaxKI(g, ch), 12)
            if room_flagged(g, char_get_in_room(ch), room_flag.bedroom):
                gain = _plus(gain, gain * 0.25)
            if char_is_arlian(ch):
                gain = cdiv(getMaxKI(g, ch), 40)
        # Position calculations
        pos = char_get_position(ch)
        sits = char_get_sits(g, ch)
        if pos == POS_STANDING:
            gain = gain + cdiv(gain, 2) if _standing_hoshijin_bonus(ch) else cdiv(gain, 4)
        elif pos == POS_FIGHTING:
            gain = cdiv(gain, 4)
        elif pos == POS_SLEEPING:
            if sits is None:
                gain *= 2
            elif _sits_on(g, ch, 19090):
                gain *= 3
                gain = _plus(gain, gain * 0.1)
            elif _sits_on(g, ch, 19092):
                gain *= 3
                gain = _plus(gain, gain * 0.3)
            else:
                gain *= 3
        elif pos == POS_RESTING:
            if sits is None:
                gain += cdiv(gain, 2)
            elif _sits_on(g, ch, 19090) and not char_is_arlian(ch):
                gain *= 2
                gain = _plus(gain, gain * 0.1)
            elif _sits_on(g, ch, 19092) and not char_is_arlian(ch):
                gain *= 2
                gain = _plus(gain, gain * 0.3)
            else:
                gain *= 2
        elif pos == POS_SITTING:
            if sits is None:
                gain += cdiv(gain, 4)
            elif _sits_on(g, ch, 19090):
                gain = _plus(gain, gain * 0.6)
            elif _sits_on(g, ch, 19092):
                gain = _plus(gain, gain * 0.8)
            else:
                gain = _plus(gain, gain * 0.5)

    if char_get_in_room(ch) is not None and cook_element(g, char_get_in_room(ch)) == 1:
        gain = _plus(gain, gain * 0.2)
    gain = _weather_and_place(g, ch, gain, 4)
    gain = _kanassan_hoshijin_tank(g, ch, gain)
    if is_affected(ch, aff_flag.special_pose) and axion_dice(g, 0) > char_get_skill(ch, SKILL_POSE):
        remove_affect(g, ch, aff_flag.special_pose)
        send_to_char(g, ch, "You feel slightly less confident now.\r\n")
        save_char(g, ch)
    if is_affected(ch, aff_flag.hydrozap) and rand_number(g, 1, 4) >= 4:
        remove_affect(g, ch, aff_flag.hydrozap)
        save_char(g, ch)

    concentration = char_get_skill(ch, SKILL_CONCENTRATION)
    if concentration >= 100:
        gain += cdiv(gain, 2)
    elif concentration >= 75:
        gain += cdiv(gain, 4)
    elif concentration >= 50:
        gain += cdiv(gain, 6)
    elif concentration >= 25:
        gain += cdiv(gain, 8)
    elif 0 < concentration < 25:
        gain += cdiv(gain, 10)

    if char_aff_flagged(ch, aff_flag.bless):
        gain *= 2
    if char_aff_flagged(ch, aff_flag.curse):
        gain = cdiv(gain, 5)
    if char_get_foodr(ch) > 0 and rand_number(g, 1, 2) == 2:
        char_set_foodr(ch, char_get_foodr(ch) - 1)
    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.hints) and rand_number(g, 1, 5) == 5:
        hint_system(g, ch, 0)
    if char_aff_flagged(ch, aff_flag.poison):
        gain = cdiv(gain, 4)
    if cook_element(g, char_get_in_room(ch)) == 1:
        gain *= 2
    return gain


def _hit_gain(g: GameWorld, ch: char_data) -> int:
    """Hitpoint gain pr. game hour"""
    gain = 0
    if char_is_npc(ch):
        gain = cdiv(getEffMaxPL(g, ch), 70)  # Neat and fast
    else:
        if _in_regen_room(g, ch):
            if char_is_human(ch):
                gain = cdiv(getEffMaxPL(g, ch), 20)
            if char_is_arlian(ch):
                gain = cdiv(getEffMaxPL(g, ch), 30)
            if char_is_namek(ch):
                gain = cdiv(getEffMaxPL(g, ch), 2)
            if char_is_mutant(ch):
                gain = cdiv(getEffMaxPL(g, ch), 11)
            if not char_is_human(ch) and not char_is_namek(ch) and not char_is_mutant(ch):
                gain = cdiv(getEffMaxPL(g, ch), 10)
        elif not room_flagged(g, char_get_in_room(ch), room_flag.regen):
            if char_is_human(ch):
                gain = cdiv(getEffMaxPL(g, ch), 30)
            if char_is_namek(ch):
                gain = cdiv(getEffMaxPL(g, ch), 4)
            if char_is_mutant(ch):
                gain = cdiv(getEffMaxPL(g, ch), 16)
            if char_is_arlian(ch):
                gain = cdiv(getEffMaxPL(g, ch), 40)
            if not char_is_human(ch) and not char_is_namek(ch) and not char_is_mutant(ch):
                gain = cdiv(getEffMaxPL(g, ch), 15)
            if room_flagged(g, char_get_in_room(ch), room_flag.bedroom):
                gain = _plus(gain, gain * 0.25)
        # Position calculations
        pos = char_get_position(ch)
        sits = char_get_sits(g, ch)
        absorber = char_is_android(ch) and char_plr_flagged(ch, player_flag.absorb)
        if pos == POS_STANDING:
            if not _standing_hoshijin_bonus(ch):
                gain = cdiv(gain, 4)
            elif absorber:
                gain = cdiv(gain, 3)
            else:
                gain += cdiv(gain, 2)
        elif pos == POS_FIGHTING:
            gain = cdiv(gain, 4)
        elif pos == POS_SLEEPING:
            if char_is_arlian(ch):
                gain *= 3
            elif sits is None:
                gain *= 2
            elif _sits_on(g, ch, 19090):
                gain *= 3
                gain = _plus(gain, gain * 0.1)
            else:
                gain *= 3
        elif pos == POS_RESTING:
            if sits is None:
                gain += cdiv(gain, 2)
            elif absorber:
                gain = _times(gain, 1.5)
            elif _sits_on(g, ch, 19090) and not char_is_arlian(ch):
                gain = _plus(gain, gain * 1.1)
            else:
                gain *= 2
        elif pos == POS_SITTING:
            if sits is None:
                gain += cdiv(gain, 4)
            elif absorber:
                gain = _times(gain, 0.5)
            elif _sits_on(g, ch, 19090) and not char_is_arlian(ch):
                gain = _plus(gain, gain * 0.6)
            else:
                gain = _plus(gain, gain * 0.5)
    _healthy_check(g, ch)

    gain = _weather_and_place(g, ch, gain, 4)
    gain = _kanassan_hoshijin_tank(g, ch, gain)
    if char_aff_flagged(ch, aff_flag.bless):
        gain *= 2
    if char_aff_flagged(ch, aff_flag.curse):
        gain = cdiv(gain, 5)
    # Fury Mode Loss for halfbreeds
    if char_plr_flagged(ch, player_flag.fury):
        send_to_char(
            g, ch, "Your fury subsides for now. Next time try to take advantage of it before you calm down.\r\n"
        )
        char_plr_set(ch, player_flag.fury, False)
    if char_aff_flagged(ch, aff_flag.poison):
        gain = cdiv(gain, 4)
    if cook_element(g, char_get_in_room(ch)) == 1:
        gain *= 2
    if not char_is_npc(ch) and char_plr_flagged(ch, player_flag.absorb):
        gain = cdiv(gain, 8)
    if char_get_regen(ch) > 0:
        gain = _plus(gain, (gain * 0.01) * char_get_regen(ch))
    return gain


def _move_gain(g: GameWorld, ch: char_data) -> int:
    """move gain pr. game hour"""
    gain = 0
    if char_is_npc(ch):
        gain = cdiv(getMaxST(g, ch), 70)  # Neat and fast
    else:
        if _in_regen_room(g, ch):
            if char_is_mutant(ch):
                gain = cdiv(getMaxST(g, ch), 7)
            if char_is_arlian(ch):
                gain = cdiv(getMaxST(g, ch), 4)
            if not char_is_mutant(ch):
                gain = cdiv(getMaxST(g, ch), 6)
        elif not room_flagged(g, char_get_in_room(ch), room_flag.regen):
            if char_is_mutant(ch):
                gain = cdiv(getMaxST(g, ch), 9)
            if not char_is_mutant(ch):
                gain = cdiv(getMaxST(g, ch), 8)
            if room_flagged(g, char_get_in_room(ch), room_flag.bedroom):
                gain = _plus(gain, gain * 0.25)
        # Position calculations
        pos = char_get_position(ch)
        sits = char_get_sits(g, ch)
        arlian = char_is_arlian(ch)
        if pos == POS_STANDING:
            gain = gain + cdiv(gain, 2) if _standing_hoshijin_bonus(ch) else cdiv(gain, 4)
        elif pos == POS_FIGHTING:
            gain = cdiv(gain, 4)
        elif pos == POS_SLEEPING:
            if sits is None:
                gain *= 2
            elif _sits_on(g, ch, 19090) and not arlian:
                gain *= 3
                gain = _plus(gain, gain * 0.1)
            elif _sits_on(g, ch, 19091) and not arlian:
                gain *= 3
                gain = _plus(gain, gain * 0.3)
            else:
                gain *= 3
        elif pos == POS_RESTING:
            if sits is None:
                gain += cdiv(gain, 2)
            elif _sits_on(g, ch, 19090) and not arlian:
                gain = _plus(gain, gain * 1.1)
            elif _sits_on(g, ch, 19091) and not arlian:
                gain = _plus(gain, gain * 1.3)
            else:
                gain += gain
        elif pos == POS_SITTING:
            if sits is None:
                gain += cdiv(gain, 4)
            elif _sits_on(g, ch, 19090) and not arlian:
                gain = _plus(gain, gain * 0.6)
            elif _sits_on(g, ch, 19091) and not arlian:
                gain = _plus(gain, gain * 0.8)
            else:
                gain += cdiv(gain, 2)

    gain = _weather_and_place(g, ch, gain, 2)
    if char_is_namek(ch):
        gain = _times(gain, 0.5)
    gain = _kanassan_hoshijin_tank(g, ch, gain)
    if char_aff_flagged(ch, aff_flag.bless):
        gain *= 2
    if char_aff_flagged(ch, aff_flag.curse):
        gain = cdiv(gain, 5)
    if char_aff_flagged(ch, aff_flag.poison):
        gain = cdiv(gain, 4)
    if not calcGravCost(g, ch, 0):
        send_to_char(g, ch, "This gravity is wearing you out!\r\n")
        gain = cdiv(gain, 4)
    if room_flagged(g, char_get_in_room(ch), room_flag.aura):
        gain = getMaxST(g, ch) - getCurST(g, ch)
    if cook_element(g, char_get_in_room(ch)) == 1:
        gain *= 2
    if char_get_regen(ch) > 0:
        gain = _plus(gain, (gain * 0.01) * char_get_regen(ch))
    return gain


def _grow_tail(g: GameWorld, ch: char_data) -> None:
    char_set_tail_growth(ch, char_get_tail_growth(ch) + 1)


def _tail_grown(g: GameWorld, ch: char_data) -> None:
    if char_get_tail_growth(ch) >= 10:
        send_to_char(g, ch, "@wYour tail grows back.@n\r\n")
        act(g, "$n@w's tail grows back.@n", True, ch, None, None, act_target(act_to.room))
        char_gain_tail(g, ch, True)
        char_set_tail_growth(ch, 0)


def _lose_int_wis(g: GameWorld, ch: char_data) -> None:
    char_set_real_abils_intel(ch, char_get_real_abils_intel(ch) - 1)
    char_set_real_abils_wis(ch, char_get_real_abils_wis(ch) - 1)
    send_to_char(g, ch, "@RDue to the stress you've lost 1 Intelligence and Wisdom!@n\r\n")
    if char_get_real_abils_wis(ch) < 4:
        char_set_real_abils_wis(ch, 4)
    if char_get_real_abils_intel(ch) < 4:
        char_set_real_abils_intel(ch, 4)


def _update_flags(g: GameWorld, ch: char_data) -> None:
    if char_get_bonuses(ch, BONUS_LATE) and char_get_position(ch) == POS_SLEEPING and rand_number(g, 1, 3) == 3:
        if (
            getCurPL(g, ch) >= getEffMaxPL(g, ch)
            and getCurST(g, ch) >= getMaxST(g, ch)
            and getCurKI(g, ch) >= getMaxKI(g, ch)
        ):
            send_to_char(g, ch, "You FINALLY wake up.\r\n")
            act(g, "$n wakes up.", True, ch, None, None, act_target(act_to.room))
            char_set_position(ch, POS_SITTING)

    if char_aff_flagged(ch, aff_flag.knocked) and char_get_fighting(g, ch) is None:
        cureStatusKnockedOut(g, ch, True)

    _barrier_shed(g, ch)

    if (
        char_aff_flagged(ch, aff_flag.fireshield)
        and char_get_fighting(g, ch) is None
        and rand_number(g, 1, 101) > char_get_skill(ch, SKILL_FIRESHIELD)
    ):
        send_to_char(g, ch, "Your fireshield disappears.\r\n")
        char_aff_set(ch, aff_flag.fireshield, False)
    if char_aff_flagged(ch, aff_flag.zanzoken) and char_get_fighting(g, ch) is None and rand_number(g, 1, 3) == 2:
        send_to_char(g, ch, "You lose concentration and no longer are ready to zanzoken.\r\n")
        char_aff_set(ch, aff_flag.zanzoken, False)
    if char_aff_flagged(ch, aff_flag.ensnared) and rand_number(g, 1, 3) == 2:
        send_to_char(g, ch, "The silk ensnaring your arms disolves enough for you to break it!\r\n")
        char_aff_set(ch, aff_flag.ensnared, False)

    saiyan_blood = char_is_saiyan(ch) or char_is_halfbreed(ch)
    if saiyan_blood and char_plr_flagged(ch, player_flag.trans1) and not char_plr_flagged(ch, player_flag.fpssj):
        char_set_absorbs(ch, char_get_absorbs(ch) + 1)
        if char_get_absorbs(ch) >= 300:
            send_to_char(
                g,
                ch,
                "You have mastered the base Super Saiyan transformation and achieved Full Power Super Saiyan! Super Saiyan First can now be maintained effortlessly.\r\n",
            )
            char_plr_set(ch, player_flag.fpssj, True)
            char_set_absorbs(ch, 0)

    if (
        not char_is_npc(ch)
        and not char_plr_flagged(ch, player_flag.stail)
        and not char_plr_flagged(ch, player_flag.nogrow)
        and saiyan_blood
    ):
        if (
            (char_get_racial_pref(ch) == 1 and rand_number(g, 1, 50) >= 40)
            or char_get_racial_pref(ch) != 1
            or char_is_saiyan(ch)
        ):
            _grow_tail(g, ch)
        _tail_grown(g, ch)
    if not char_is_npc(ch) and not char_plr_flagged(ch, player_flag.tail) and (char_is_icer(ch) or char_is_bio(ch)):
        _grow_tail(g, ch)
        _tail_grown(g, ch)
    if char_aff_flagged(ch, aff_flag.mbreak) and rand_number(g, 1, 3 + sick_fail) == 2:
        send_to_char(g, ch, "@wYour mind is no longer in turmoil, you can charge ki again.@n\r\n")
        char_aff_set(ch, aff_flag.mbreak, False)
        if (char_get_skill(ch, SKILL_TELEPATHY) <= 0 and rand_number(g, 1, 2) == 2) or (
            char_get_skill(ch, SKILL_TELEPATHY) <= 0 and rand_number(g, 1, 20) == 1
        ):
            _lose_int_wis(g, ch)
    if char_aff_flagged(ch, aff_flag.shocked) and rand_number(g, 1, 4) == 4:
        send_to_char(g, ch, "@wYour mind is no longer shocked.@n\r\n")
        if char_get_skill(ch, SKILL_TELEPATHY) > 0:
            skill = char_get_skill(ch, SKILL_TELEPATHY)
            improve_skill(g, ch, SKILL_TELEPATHY, 0)
            while rand_number(g, 1, 8) != 5:
                improve_skill(g, ch, SKILL_TELEPATHY, 0)
            if skill < char_get_skill(ch, SKILL_TELEPATHY):
                send_to_char(g, ch, "Your mental damage and recovery has taught you things about your own mind.\r\n")
        char_aff_set(ch, aff_flag.shocked, False)
    if char_aff_flagged(ch, aff_flag.frozen) and rand_number(g, 1, 2) == 2:
        send_to_char(g, ch, "@wYou realize you have thawed enough and break out of the ice holding you prisoner!\r\n")
        act(g, "$n@W breaks out of the ice holding $m prisoner!", True, ch, None, None, act_target(act_to.room))
        char_aff_set(ch, aff_flag.frozen, False)
    if is_affected(ch, aff_flag.wither) and rand_number(g, 1, 6 + sick_fail) == 2:
        send_to_char(g, ch, "@wYour body returns to normal and you beat the withering that plagued you.\r\n")
        act(g, "$n@W's looks more fit now.", True, ch, None, None, act_target(act_to.room))
        remove_affect(g, ch, aff_flag.wither)
        save_char(g, ch)
    if _wearing_stardust(g, ch):
        char_aff_set(ch, aff_flag.zanzoken, True)
        send_to_char(g, ch, "The stardust armor blesses you with a free zanzoken when you next need it.\r\n")


# Senseis' rooms, for those idled out in the newbie area past level 1
_SENSEI_ROOMS: tuple[tuple[Callable[[char_data], bool], int], ...] = (
    (char_is_roshi, 1130), (char_is_kabito, 12098), (char_is_nail, 11683), (char_is_bardock, 2268),
    (char_is_krane, 13009), (char_is_tapion, 8231), (char_is_piccolo, 1659), (char_is_andsix, 1713),
    (char_is_dabura, 6486), (char_is_frieza, 4282), (char_is_ginyu, 4289),
)  # fmt: skip


def _void_load_room(g: GameWorld, ch: char_data) -> None:
    """Where an idler pulled into the void comes back to."""
    here = nn(char_get_in_room(ch))
    if here in (room_vnum(0), room_vnum(1)):
        char_set_load_room(g, ch, char_get_load_room(g, ch))
    if not room_flagged(g, here, room_flag.past) and (here < room_vnum(19800) or here > room_vnum(19899)):
        char_set_load_room(g, ch, here)
    if room_flagged(g, here, room_flag.past):
        char_set_load_room(g, ch, room_vnum(1561))
    if room_vnum(2002) <= here <= room_vnum(2011):
        char_set_load_room(g, ch, room_vnum(1960))
    if here == room_vnum(2069):
        char_set_load_room(g, ch, room_vnum(2017))
    if here == room_vnum(2070):
        char_set_load_room(g, ch, room_vnum(2046))
    if room_vnum(101) <= here <= room_vnum(139):
        if char_get_level(ch) == 1:
            char_set_load_room(g, ch, room_vnum(100))
            char_set_exp(ch, 0)
        else:
            for is_sensei, room in _SENSEI_ROOMS:
                if is_sensei(ch):
                    char_set_load_room(g, ch, room_vnum(room))


def _check_idling(g: GameWorld, ch: char_data) -> None:
    if dball_count(g, ch):
        return
    char_set_timer(ch, char_get_timer(ch) + 1)
    if char_get_timer(ch) <= g.config_info.play.idle_void:
        return
    if char_get_was_in_room(ch) is None and char_get_in_room(ch) is not None:
        char_set_was_in_room(ch, char_get_in_room(ch))
        fighting = char_get_fighting(g, ch)
        if fighting is not None:
            stop_fighting(g, fighting)
            stop_fighting(g, ch)
        _void_load_room(g, ch)
        act(g, "$n disappears into the void.", True, ch, None, None, act_target(act_to.room))
        send_to_char(g, ch, "You have been idle, and are pulled into a void.\r\n")
        save_char(g, ch)
        char_from_room(g, ch)
        char_to_room(g, ch, room_vnum(1))
    elif char_get_timer(ch) > g.config_info.play.idle_rent_time:
        if char_get_in_room(ch) is not None:
            char_from_room(g, ch)
            char_to_room(g, ch, room_vnum(3))
        d = ch.desc
        if d is not None:
            send_to_char(g, ch, "You are idle and are extracted safely from the game.\r\n")
            d.connected = CON_DISCONNECT
            # For the 'if (d->character)' test in close(). -gg 3/1/98 (Happy anniversary.)
            d.character = None
            ch.desc = None
        Crash_rentsave(g, ch, 0)
        mudlog(g, LOG_CMP, ADMLVL_GOD, True, "{} force-rented and extracted (idle).", char_get_name(ch))
        extract_char(g, ch)


# The limbs, by limb_condition's index: (name, whose condition the broken limb's "feels better" shows (quirk: the
# right arm's, for all but the right arm), what fully recovering says (quirk: "as" for the left leg))
_LIMBS = (("right arm", 0, "Your right arm has fully recovered.\r\n"), ("left arm", 0, "Your left arm has fully recovered.\r\n"),
          ("right leg", 0, "Your right leg has fully recovered.\r\n"), ("left leg", 0, "Your left leg as fully recovered.\r\n"))  # fmt: skip


def _heal_limb(g: GameWorld, ch: char_data) -> None:
    healrate = 0
    recovered = False
    if char_plr_flagged(ch, player_flag.bandaged):
        healrate += 10
    pos = char_get_position(ch)
    if pos == POS_SITTING:
        healrate += 1
    elif pos == POS_RESTING:
        healrate += 3
    elif pos == POS_SLEEPING:
        healrate += 5

    if healrate > 0:
        for i, (name, shown, full) in enumerate(_LIMBS):
            cond = char_get_limb_condition(ch, i)
            if 0 < cond < 50:
                if cond + healrate >= 50:
                    act(
                        g,
                        f"You realize your {name} is no longer broken.",
                        True,
                        ch,
                        None,
                        None,
                        act_target(act_to.actor),
                    )
                    act(
                        g,
                        f"$n starts moving $s {name} gingerly for a moment.",
                        True,
                        ch,
                        None,
                        None,
                        act_target(act_to.room),
                    )
                    char_set_limb_condition(ch, i, cond + healrate)
                    recovered = True
                else:
                    char_set_limb_condition(ch, i, cond + healrate)
                    send_to_char(g, ch, "Your {} feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", name,
                                 char_get_limb_condition(ch, shown), "%", "%")  # fmt: skip
            elif cond + healrate < 100:
                char_set_limb_condition(ch, i, cond + healrate)
                send_to_char(g, ch, "Your {} feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", name,
                             char_get_limb_condition(ch, i), "%", "%")  # fmt: skip
            elif cond < 100 and cond + healrate >= 100:
                char_set_limb_condition(ch, i, 100)
                send_to_char(g, ch, full)

        if (
            not char_plr_flagged(ch, player_flag.bandaged)
            and recovered
            and axion_dice(g, -10) > char_get_aff_abils_con(ch)
        ):
            char_set_real_abils_str(ch, char_get_real_abils_str(ch) - 1)
            char_set_real_abils_dex(ch, char_get_real_abils_dex(ch) - 1)
            char_set_real_abils_cha(ch, char_get_real_abils_cha(ch) - 1)
            send_to_char(g, ch, "@RYou lose 1 Strength, Agility, and Speed!\r\n")
            if char_get_real_abils_str(ch) < 4:
                char_set_real_abils_str(ch, 4)
            if char_get_real_abils_con(ch) < 4:
                char_set_real_abils_con(ch, 4)
            if char_get_real_abils_dex(ch) < 4:
                char_set_real_abils_dex(ch, 4)
            if char_get_real_abils_cha(ch) < 4:
                char_set_real_abils_cha(ch, 4)
            save_char(g, ch)

    if char_plr_flagged(ch, player_flag.bandaged) and recovered:
        char_plr_set(ch, player_flag.bandaged, False)
        send_to_char(g, ch, "You remove your bandages.\r\n")


def _has_timer_trigger(obj: obj_data) -> bool:
    sc = obj.script
    return sc is not None and bool(sc.types & flag_set(obj_trig, [obj_trig.timer]).word(0))


def _update_object(g: GameWorld, obj: obj_data, use: int) -> None:
    """(handler.cpp) Runs down the timers of obj and what it contains"""
    # dont update objects with a timer trigger
    if not _has_timer_trigger(obj) and obj_get_timer(obj) > 0:
        obj_set_timer(obj, obj_get_timer(obj) - use)
    _update_objects(g, obj_get_contains(obj), use)


def _update_objects(g: GameWorld, contents: id_list, use: int) -> None:
    for id_ in contents.ids():
        obj = obj_by_id(g, id_)
        if obj is not None:
            _update_object(g, obj, use)


def _update_char_objects(g: GameWorld, ch: char_data) -> None:
    """(handler.cpp) Lights burning down, and the timers of everything ch wears and carries."""
    for i in range(NUM_WEARS):
        eq = char_get_equipment(ch, i)
        if eq is None:
            continue
        if (
            obj_get_type_flag(eq) == ITEM_LIGHT
            and obj_get_value(eq, VAL_LIGHT_HOURS) > 0
            and obj_get_value(eq, VAL_LIGHT_TIME) <= 0
        ):
            obj_set_value(eq, VAL_LIGHT_HOURS, obj_get_value(eq, VAL_LIGHT_HOURS) - 1)
            j = obj_get_value(eq, VAL_LIGHT_HOURS)
            obj_set_value(eq, VAL_LIGHT_TIME, 3)
            if j == 1:
                send_to_char(g, ch, "Your light begins to flicker and fade.\r\n")
                act(g, "$n's light begins to flicker and fade.", False, ch, None, None, act_target(act_to.room))
            elif j == 0:
                send_to_char(g, ch, "Your light sputters out and dies.\r\n")
                act(g, "$n's light sputters out and dies.", False, ch, None, None, act_target(act_to.room))
                room_set_light(g, char_get_in_room(ch), room_get_light(g, char_get_in_room(ch)) - 1)
        elif obj_get_type_flag(eq) == ITEM_LIGHT and obj_get_value(eq, VAL_LIGHT_HOURS) > 0:
            obj_set_value(eq, VAL_LIGHT_TIME, obj_get_value(eq, VAL_LIGHT_TIME) - 1)
        _update_object(g, eq, 2)
    if char_get_inventory(ch):
        _update_objects(g, char_get_inventory(ch), 1)


def _relax(g: GameWorld, i: char_data) -> None:
    """A player relaxes in a house, and unrelaxes elsewhere."""
    if room_flagged(g, char_get_in_room(i), room_flag.house):
        char_set_relax_count(i, char_get_relax_count(i) + 1)
    elif char_get_relax_count(i) >= 464:
        char_set_relax_count(i, char_get_relax_count(i) - 4)
    elif char_get_relax_count(i) >= 232:
        char_set_relax_count(i, char_get_relax_count(i) - 3)
    elif char_get_relax_count(i) > 0 and rand_number(g, 1, 3) == 3:
        char_set_relax_count(i, char_get_relax_count(i) - 2)
    else:
        char_set_relax_count(i, char_get_relax_count(i) - 1)
    if char_get_relax_count(i) < 0:
        char_set_relax_count(i, 0)


def _aura_light(g: GameWorld, i: char_data) -> None:
    if (getCurKI(g, i)) > (_mana_gain(g, i) + getPercentOfMaxKI(g, i, 0.05)):
        send_to_char(g, i, "You send more energy into your aura to keep the light active.\r\n")
        decCurKI(g, i, _mana_gain(g, i) + getPercentOfMaxKI(g, i, 0.05), 0)
    else:
        send_to_char(g, i, "You don't have enough energy to keep the aura active.\r\n")
        act(g, "$n's aura slowly stops shining and fades.\r\n", True, i, None, None, act_target(act_to.room))
        char_plr_set(i, player_flag.auralight, False)
        room_set_light(g, char_get_in_room(i), room_get_light(g, char_get_in_room(i)) - 1)


def _sleep_and_kaioken(g: GameWorld, i: char_data) -> None:
    x = char_get_kaioken(i) * 5 + 5
    if char_get_sleeptime(i) > 0 and char_get_position(i) != POS_SLEEPING:
        char_set_sleeptime(i, char_get_sleeptime(i) - 1)
    if char_get_sleeptime(i) < 8 and char_get_position(i) == POS_SLEEPING:
        char_set_sleeptime(i, char_get_sleeptime(i) + rand_number(g, 2, 4))
        if char_get_sleeptime(i) > 8:
            char_set_sleeptime(i, 8)
    if char_get_kaioken(i) > 0:
        improve_skill(g, i, SKILL_KAIOKEN, -1)
        if char_get_skill(i, SKILL_KAIOKEN) < rand_number(g, 1, x) or getCurST(g, i) <= cdiv(getMaxST(g, i), 10):
            remove_kaioken(g, i, 2)


def _swim(g: GameWorld, i: char_data) -> None:
    """Treading deep water, by stamina against what's carried, or drowning."""
    weight = getCurCarriedWeight(i)
    if getCurST(g, i) >= weight:
        act(g, "@bYou swim in place.@n", True, i, None, None, act_target(act_to.actor))
        act(g, "@C$n@b swims in place.@n", True, i, None, None, act_target(act_to.room))
        decCurST(g, i, weight, 0)
        return
    decCurST(g, i, weight, 0)
    act(g, "@RYou are drowning!@n", True, i, None, None, act_target(act_to.actor))
    act(
        g,
        "@C$n@b gulps water as $e struggles to stay above the water line.@n",
        True,
        i,
        None,
        None,
        act_target(act_to.room),
    )
    if getCurPL(g, i) - cdiv(getEffMaxPL(g, i), 3) <= 0:
        act(g, "@rYou drown!@n", True, i, None, None, act_target(act_to.actor))
        act(g, "@R$n@r drowns!@n", True, i, None, None, act_target(act_to.room))
        die(g, i, None)
    else:
        decCurHealth(g, i, cdiv(getEffMaxPL(g, i), 3), 0)


def _breathe(g: GameWorld, i: char_data, space: bool) -> None:
    """No air, underwater or in space: ki holds an atmosphere, or the breath is held, or they drown."""
    if space:
        ki_holds = float(getCurKI(g, i) - _mana_gain(g, i)) > getMaxKI(g, i) * 0.005
    else:
        ki_holds = getCurKI(g, i) - _mana_gain(g, i) > cdiv(getMaxKI(g, i), 200)
    if ki_holds:
        send_to_char(g, i, "Your ki holds an atmosphere around you.\r\n")
        decCurKI(g, i, _mana_gain(g, i) + getPercentOfMaxKI(g, i, 0.005), 0)
    elif float(getCurPL(g, i) - _hit_gain(g, i)) > getEffMaxPL(g, i) * 0.05:
        send_to_char(g, i, "You struggle trying to hold your breath!\r\n")
        decCurHealth(g, i, _hit_gain(g, i) + getPercentOfMaxHealth(g, i, 0.05), 0)
    elif getCurPL(g, i) <= cdiv(getEffMaxPL(g, i), 20):
        send_to_char(g, i, "You have drowned!\r\n")
        if space:
            decCurHealthPercent(g, i, 1, 1)
        act(g, "@W$n@W drowns right in front of you.@n", False, i, None, None, act_target(act_to.room))
        die(g, i, None)


def _lava_burns(g: GameWorld, i: char_data) -> None:
    act(g, "@rYour legs are burned by the lava!@n", True, i, None, None, act_target(act_to.actor))
    act(g, "@R$n@r's legs are burned by the lava!@n", True, i, None, None, act_target(act_to.room))
    if char_is_npc(i) and char_is_humanoid(i) and rand_number(g, 1, 2) == 2:
        acmd("do_fly")(g, i, "", 0, 0)
    decCurHealthPercent(g, i, 0.05, 0)
    if getCurPL(g, i) < 0:
        act(g, "@rYou have burned to death!@n", True, i, None, None, act_target(act_to.actor))
        act(g, "@R$n@r has burned to death!@n", True, i, None, None, act_target(act_to.room))
        die(g, i, None)


def _leave_tank(g: GameWorld, i: char_data, chair: obj_data) -> None:
    act(g, "You step out of the now empty healing tank.", True, i, None, None, act_target(act_to.actor))
    act(g, "@C$n@w steps out of the now empty healing tank.@n", True, i, None, None, act_target(act_to.room))
    char_plr_set(i, player_flag.healt, False)
    obj_set_sitting(chair, None)
    char_set_sits(i, None)


def _feel_better(g: GameWorld, i: char_data) -> None:
    """A player not at full vitals, and not poisoned, says how the rest went."""
    chair = char_get_sits(g, i)
    if char_plr_flagged(i, player_flag.healt) and chair is not None:
        send_to_char(g, i, "@wThe healing tank works wonders on your injuries.@n\r\n")
        obj_set_healcharge(chair, obj_get_healcharge(chair) - rand_number(g, 1, 2))
        if obj_get_healcharge(chair) == 0:
            send_to_char(g, i, "@wThe healing tank is now too low on energy to heal you.\r\n")
            _leave_tank(g, i, chair)
        elif isFullVitals(i):
            send_to_char(g, i, "@wYou are fully recovered now.\r\n")
            _leave_tank(g, i, chair)
    elif char_plr_flagged(i, player_flag.healt) and chair is None:
        char_plr_set(i, player_flag.healt, False)
    elif char_get_position(i) == POS_SLEEPING:
        send_to_char(g, i, "@wYour sleep does you some good.@n\r\n")
        if not char_is_android(i) and char_get_fighting(g, i) is None:
            restoreLF(i, False)
    elif char_get_position(i) == POS_RESTING:
        send_to_char(g, i, "@wYou feel relaxed and better.@n\r\n")
        if (
            not isFullLF(i)
            and not char_is_android(i)
            and char_get_fighting(g, i) is None
            and char_get_suppression(i) <= 0
            and getCurPL(g, i) != getEffMaxPL(g, i)
        ):
            incCurLFPercent(g, i, 0.15, True)
            send_to_char(g, i, "@CYou feel more lively.@n\r\n")
    elif char_get_position(i) == POS_SITTING:
        send_to_char(g, i, "@wYou feel rested and better.@n\r\n")
    else:
        send_to_char(g, i, "You feel slightly better.\r\n")


# Poison's cost each update, by constitution: (at least, share of max PL), 0.06 below 20
_POISON_COSTS = ((100, 0.01), (80, 0.02), (50, 0.03), (30, 0.04), (20, 0.05))


def _poison(g: GameWorld, i: char_data) -> None:
    con = char_get_aff_abils_con(i)
    cost = next((c for least, c in _POISON_COSTS if con >= least), 0.06)
    if getCurPL(g, i) - getEffMaxPL(g, i) * cost > 0:
        send_to_char(g, i, "You puke as the poison burns through your blood.\r\n")
        act(g, "$n shivers and then pukes.", True, i, None, None, act_target(act_to.room))
        decCurHealth(g, i, int64(int(getEffMaxPL(g, i) * cost)), 0)
        return
    send_to_char(g, i, "The poison claims your life!\r\n")
    act(g, "$n pukes up blood and falls down dead!", True, i, None, None, act_target(act_to.room))
    poisoner = char_get_poisonby(g, i)
    if poisoner is not None:
        if char_aff_flagged(poisoner, aff_flag.group):
            group_gain(g, poisoner, i)
        else:
            solo_gain(g, poisoner, i)
        die(g, i, poisoner)
    else:
        die(g, i, None)


def _awake_update(g: GameWorld, i: char_data) -> None:
    """A character at stunned or better: flags, regeneration, and the room's hazards."""
    _update_flags(g, i)
    change = not char_is_npc(i) and not isFullVitals(i)
    if char_plr_flagged(i, player_flag.auralight):
        _aura_light(g, i)
    if char_is_mutant(i) and (char_get_genome(i, 0) == 6 or char_get_genome(i, 1) == 6):
        mutant_limb_regen(g, i)
    _sleep_and_kaioken(g, i)
    if char_aff_flagged(i, aff_flag.burned) and rand_number(g, 1, 5) >= 4:
        send_to_char(g, i, "Your burns are healed now.\r\n")
        act(g, "$n@w's burns are now healed.@n", True, i, None, None, act_target(act_to.room))
        char_aff_set(i, aff_flag.burned, False)

    incCurHealth(g, i, _hit_gain(g, i), True)
    incCurST(g, i, _move_gain(g, i), True)
    incCurKI(g, i, _mana_gain(g, i), True)
    if not char_is_npc(i):
        _heal_limb(g, i)

    if (
        room_sect(g, char_get_in_room(i)) == SECT_WATER_NOSWIM
        and char_get_carried_by(g, i) is None
        and not char_is_kanassan(i)
    ):
        _swim(g, i)
    if (
        not has_o2(i)
        and room_sunken(g, char_get_in_room(i))
        and not room_flagged(g, char_get_in_room(i), room_flag.space)
    ):
        _breathe(g, i, False)
    if not has_o2(i) and room_flagged(g, char_get_in_room(i), room_flag.space):
        _breathe(g, i, True)
    if (not char_aff_flagged(i, aff_flag.flying) and room_get_geffect(g, char_get_in_room(i)) == 6
            and not char_mob_flagged(i, mob_flag.nokill) and not char_is_demon(i)):  # fmt: skip
        _lava_burns(g, i)
    if change and not char_aff_flagged(i, aff_flag.poison):
        _feel_better(g, i)
    if char_aff_flagged(i, aff_flag.poison):
        _poison(g, i)
    if char_get_position(i) <= POS_STUNNED:
        update_pos(g, i)


def _point_update_characters(g: GameWorld) -> None:
    for i in each_char(g):
        if not char_is_npc(i) and char_get_in_room(i) is not None:
            _relax(g, i)
        if rand_number(g, 1, 2) == 2:
            gain_condition(g, i, HUNGER, -1)
        if rand_number(g, 1, 2) == 2:
            gain_condition(g, i, THIRST, -1)
        if rand_number(g, 1, 2) == 2:
            gain_condition(g, i, DRUNK, -1)
        if char_is_npc(i):
            char_set_aggtimer(i, 0)

        if char_get_position(i) >= POS_STUNNED:
            _awake_update(g, i)
        elif char_get_position(i) in (POS_INCAP, POS_MORTALLYW):
            continue
        max_ki = getMaxKI(g, i)
        if (float(getCurKI(g, i)) >= max_ki * 0.5 and float(char_get_charge(i)) < max_ki * 0.1
                and char_get_preference(i) == PREFERENCE_KI and not char_plr_flagged(i, player_flag.auralight)):  # fmt: skip
            char_set_charge(i, int64(int(max_ki * 0.1)))
        if not char_is_npc(i):
            _update_char_objects(g, i)
            if char_get_admlevel(i) < g.config_info.play.idle_max_level:
                _check_idling(g, i)
            else:
                char_set_timer(i, char_get_timer(i) + 1)


def _people(g: GameWorld, where: room_vnum) -> id_list:
    return nn(room_of(g, where)).people


def _flies(g: GameWorld, j: obj_data, text: str) -> None:
    """A rotting corpse's message to the first in its room, and the room. A room with nobody hears nothing."""
    where = obj_get_in_room(j)
    if where is None or not _people(g, where):
        return
    first = first_char(g, _people(g, where))
    act(g, text, True, first, j, None, act_target(act_to.actor))
    act(g, text, True, first, j, None, act_target(act_to.room))


_DECAY = {5: "@DFlies start to gather around $p@D.@n", 3: "@DA cloud of flies has formed over $p@D.@n",
          2: "@DMaggots can be seen crawling all over $p@D.@n", 1: "@DMaggots have nearly stripped $p of all its flesh@D.@n"}  # fmt: skip


def _corpse(g: GameWorld, j: obj_data) -> bool:
    """A corpse rots; True if it's gone, its contents left where it was."""
    if obj_get_timer(j) > 0:
        obj_set_timer(j, obj_get_timer(j) - 1)
    name = obj_get_name(j)
    if "android" not in name and "Android" not in name and not obj_extra_flagged(j, extra_flag.buried):
        text = _DECAY.get(obj_get_timer(j))
        if text is not None:
            _flies(g, j, text)
    if obj_get_timer(j):
        return False
    carrier = obj_get_carried_by(j)
    if carrier is not None:
        act(g, "$p decays in your hands.", False, carrier, j, None, act_target(act_to.actor))
        where = obj_get_in_room(j)
        if where is not None and _people(g, where):
            first = first_char(g, _people(g, where))
            text = (
                "A quivering horde of maggots consumes $p."
                if "android" not in name
                else "$p breaks down completely into a pile of junk."
            )
            act(g, text, True, first, j, None, act_target(act_to.room))
            act(g, text, True, first, j, None, act_target(act_to.actor))
    for jj in obj_contents(g, j):
        obj_from_obj(g, jj)
        if obj_get_in_obj(j) is not None:
            obj_to_obj(g, jj, obj_get_in_obj(j))
        elif obj_get_carried_by(j) is not None:
            obj_to_room(g, jj, char_get_in_room(nn(obj_get_carried_by(j))))
        elif obj_get_in_room(j) is not None:
            obj_to_room(g, jj, obj_get_in_room(j))
        else:
            mud_log("SYSERR: Assertion failed at point_update_objects()!")  # the C++'s core_dump()
    extract_obj(g, j)
    return True


def _melt(weight: int, share: float) -> float:
    """What's left of an ice block's weight after melting, in doubles."""
    return weight - (5 + weight * share)


def _glacial_wall(g: GameWorld, j: obj_data) -> bool:
    """The glacial wall melts in lava, or a little anyway; True if it's gone."""
    where = obj_get_in_room(j)
    if 1 <= room_get_geffect(g, where) <= 5:
        send_to_room(
            g,
            where,
            "The heat from the lava melts a great deal of the glacial wall and the lava cools a bit in turn.\r\n",
        )
        room_set_geffect(g, where, room_get_geffect(g, where) - 1)
        if _melt(obj_get_weight(j), 0.025) > 0:
            obj_set_weight(j, int64(int(_melt(obj_get_weight(j), 0.025))))
            return False
    elif _melt(obj_get_weight(j), 0.025) > 0:
        obj_set_weight(j, int64(int(_melt(obj_get_weight(j), 0.025))))
        send_to_room(
            g,
            where,
            str_format("The glacial wall blocking off the {} direction melts some what.\r\n", dirs[obj_get_cost(j)]),
        )
        return False
    send_to_room(
        g,
        where,
        str_format("The glacial wall blocking off the {} direction melts completely away.\r\n", dirs[obj_get_cost(j)]),
    )
    extract_obj(g, j)
    return True


def _ice(g: GameWorld, j: obj_data) -> bool:
    """Ice melts; True if it's gone."""
    if obj_get_vnum(g, j) == obj_vnum(79):
        if obj_get_in_room(j) is not None and rand_number(g, 1, 2) == 2:
            return _glacial_wall(g, j)
        return False
    carrier = obj_get_carried_by(j)
    if carrier is not None and obj_get_in_obj(j) is None:
        melt = int32(int(5 + obj_get_weight(j) * 0.02))
        if _melt(obj_get_weight(j), 0.02) > 0:
            obj_set_weight(j, obj_get_weight(j) - melt)
            send_to_char(g, carrier, "{} @wmelts a little.\r\n", obj_get_short_description(j))
            char_set_carry_weight(carrier, char_get_carry_weight(carrier) - melt)
            return False
        send_to_char(g, carrier, "{} @wmelts completely away.\r\n", obj_get_short_description(j))
        extract_obj(g, j)
        return True
    if obj_get_in_room(j) is not None:
        if _melt(obj_get_weight(j), 0.02) > 0:
            obj_set_weight(j, int64(int(_melt(obj_get_weight(j), 0.02))))
            send_to_room(g, obj_get_in_room(j), str_format("{} @wmelts a little.\r\n", obj_get_short_description(j)))
            return False
        send_to_room(g, obj_get_in_room(j), str_format("{} @wmelts completely away.\r\n", obj_get_short_description(j)))
        extract_obj(g, j)
        return True
    return False


def _burns_out(g: GameWorld, j: obj_data, to_room: str, to_first: str) -> bool:
    """A portal or a flare counts down; True if it's gone."""
    if obj_get_timer(j) > 0:
        obj_set_timer(j, obj_get_timer(j) - 1)
    if obj_get_timer(j) != 0:
        return False
    where = obj_get_in_room(j)
    if where is not None:
        first = first_char(g, _people(g, where))
        act(g, to_room, True, first, j, None, act_target(act_to.room))
        act(g, to_first, True, first, j, None, act_target(act_to.actor))
    extract_obj(g, j)
    return True


def _point_update_objects(g: GameWorld) -> None:
    for j in each_obj(g):
        # Let's get rid of dropped norent items.
        if (obj_extra_flagged(j, extra_flag.norent) and obj_get_worn_by(j) is None and obj_get_carried_by(j) is None
                and auction_obj(g) is not j and obj_get_vnum(g, j) != obj_vnum(7200)):  # fmt: skip
            diff = game_now(g) - obj_get_lload(j)
            if diff > 240 and obj_get_lload(j) > 0:
                mud_log(
                    "No rent object ({}) extracted from room ({:d})",
                    obj_get_short_description(j),
                    raw_or_none(obj_get_in_room(j)),
                )
                extract_obj(g, j)
                continue

        if obj_get_type_flag(j) == ITEM_HATCH:
            vehicle = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(j, VAL_HATCH_DEST)))
            if vehicle is not None:
                obj_set_value(j, 3, raw_or_none(obj_get_in_room(vehicle)))

        if obj_is_corpse(j) and _corpse(g, j):
            continue

        if obj_get_vnum(g, j) == obj_vnum(65) and obj_get_healcharge(j) < 20 and obj_get_sitting(g, j) is None:
            obj_set_healcharge(j, obj_get_healcharge(j) + rand_number(g, 0, 1))
        if obj_get_type_flag(j) == ITEM_PORTAL:
            if _burns_out(g, j, "A glowing portal fades from existence.", "A glowing portal fades from existence."):
                continue
        elif obj_get_vnum(g, j) == obj_vnum(1306):
            if _burns_out(
                g, j, "The $p@n settles to the ground and goes out.", "A $p@n settles to the ground and goes out."
            ):
                continue
        elif obj_extra_flagged(j, extra_flag.ice):
            if _ice(g, j):
                continue
        # If the timer is set, count it down and at 0, try the trigger
        elif obj_get_timer(j) > 0:
            obj_set_timer(j, obj_get_timer(j) - 1)
            if not obj_get_timer(j):
                timer_otrigger(g, j)  # it can purge anything: the loop passes over whatever goes


def point_update(g: GameWorld) -> None:
    _point_update_characters(g)
    _point_update_objects(g)
