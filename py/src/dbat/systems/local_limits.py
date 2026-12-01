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
    SKY_RAINING,
    THIRST,
    VAL_HATCH_DEST,
    VAL_LIGHT_HOURS,
    VAL_LIGHT_TIME,
    WEAR_SH,
    WIZLIST_FILE,
    AffFlag,
    ExtraFlag,
    MobFlag,
    ObjTrig,
    PlayerFlag,
    PrefFlag,
    RoomFlag,
    act_to,
    dirs,
)
from dbat.db.players.aliases import write_aliases
from dbat.db.players.pfile import save_char
from dbat.db.text.textfiles import reboot_wizlists
from dbat.dg.dg_triggers import timer_otrigger
from dbat.entities import Character, Object
from dbat.entities.accessors import (
    char_get_conditions,
    char_get_linker,
    char_set_conditions,
    obj_by_id,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.iterate import first_char, room_people
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import (
    char_to_room,
    find_vehicle_by_vnum,
    obj_to_room,
)
from dbat.entities.room_utils import (
    cook_element,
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
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, id_list, obj_vnum, room_vnum
from dbat.systems.class_ import advance_level, level_exp
from dbat.systems.fight import death_cry, die, group_gain, mutant_limb_regen, solo_gain, stop_fighting, update_pos
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import log_death_trap, mud_log, mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import opt_le, raw_or_none
lazy from dbat.commands.act_item import auction_obj
lazy from dbat.commands.act_movement import has_o2
lazy from dbat.commands.other.dragonballs import dball_count
lazy from dbat.db.objsave import Crash_rentsave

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


def set_title(g: GameWorld, ch: Character | None, title: str) -> None:
    """quirk: titles are disabled, and setting one only says so."""
    if ch is not None:
        ch.send("Title is disabled for the time being while Iovan works on a brand new and fancier title system.\r\n")


def run_autowiz(g: GameWorld) -> None:
    """Rewrites the wizlist and immlist with the autowiz program, if the config says to."""
    if g.config_info.autowiz.use_autowiz:
        cmd = str_format("nice ../bin/autowiz {:d} {} {:d} {} {:d} &", g.config_info.autowiz.min_wizlist_lev, WIZLIST_FILE,
                         ADMLVL_IMMORT, IMMLIST_FILE, os.getpid())  # fmt: skip
        mudlog(g, LOG_CMP, ADMLVL_IMMORT, False, "Initiating autowiz.")
        subprocess.run(cmd, shell=True, check=False)  # the C++'s system(): a program of the game's own
        reboot_wizlists(g)


def timed_dt(g: GameWorld, ch: Character | None) -> None:
    """With no ch, every room's death-trap timer counted down and each player in a timed death trap checked (BY
    -WELCOR); with ch, ch's room's timer started, or its people killed if it has run out."""

    if ch is None:
        for rrnum in g.rooms.vnums():
            room_set_timed(g, rrnum, room_get_timed(g, rrnum) - (room_get_timed(g, rrnum) != -1))
        for vict in g.each_character():
            if vict.is_npc() or vict.in_room is None or not has_flag(room_of(g, vict.in_room), RoomFlag.TIMED_DT):
                continue
            timed_dt(g, vict)
        return

    if room_get_timed(g, ch.in_room) < 0:
        room_set_timed(g, ch.in_room, rand_number(g, 2, 5))
        return

    if room_get_timed(g, ch.in_room) == 0:
        for vict in room_people(g, ch.in_room):
            if vict.is_npc() or vict.admlevel >= ADMLVL_IMMORT:
                continue
            if has_flag(vict, PlayerFlag.NOTDEADYET):  # the dead already: extract_char() just sets it
                continue
            log_death_trap(g, vict)
            death_cry(g, vict)
            vict.extract()


def _mind_read(g: GameWorld, ch: Character, gain: int) -> tuple[int, int]:
    """Some of ch's gain taken by whoever reads ch's mind, if their levels are near enough: the gain left, and the
    amount read (0 for none)."""
    from dbat.net.messages import act, act_target

    reader = nn(ch.mindlink)
    if ch.total_level() + 20 < reader.total_level() or ch.total_level() - 20 > reader.total_level():
        reader.send("The level difference between the two of you is too great to gain from mind read.\r\n")
        return gain, 0
    act(g, "@GYou've absorbed some new experiences from @W$n@G!@n", False, ch, None, reader, act_target(act_to.vict))
    read = int(gain * 0.12)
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


def gain_exp(g: GameWorld, ch: Character, gain: int) -> None:
    """Experience gained (or lost): capped, shared with a mind reader, and at level 100 turned into PL, ki and
    stamina instead."""
    gain = min(gain, 20000000)

    if ch.in_arena():
        ch.send("EXP CANCEL: You can not gain experience from the arena.\r\n")
        return

    if has_flag(ch, AffFlag.WUNJO):
        gain = int(gain + gain * 0.15)
    if has_flag(ch, PlayerFlag.IMMORTAL):
        gain = int(gain * 0.95)

    diff = int(gain * 0.15)

    if not ch.is_npc() and ch.total_level() < 1:
        return

    if ch.is_npc():
        # A kill pays at least 1, which can be more than the mob had.
        ch.exp = max(0, ch.exp + gain)
        return

    if gain > 0:
        gain = min(g.config_info.play.max_exp_gain, gain)  # put a cap on the max gain per kill
        obj = ch.worn[WEAR_SH]
        if obj is not None and obj_get_vnum(g, obj) == obj_vnum(1127):
            spar = gain
            gain = int(gain + gain * 2.5)
            spar = gain - spar
            ch.send("@D[@BBooster EXP@W: @G+{}@D]\r\n", add_commas(spar))
        if ch.total_level() < 100:
            if ch.mindlink is not None and gain > 0 and not char_get_linker(ch):
                gain, _ = _mind_read(g, ch, gain)
            difff = level_exp(ch, ch.total_level() + 1) * 5
            if (
                ch.total_level() <= 90
                and (
                    level_exp(ch, ch.total_level() + 1) - (ch.exp + gain)
                    <= (level_exp(ch, ch.total_level() + 1) - difff)
                )
            ) or (ch.total_level() >= 91 and level_exp(ch, ch.total_level() + 1) - ch.exp <= -1):
                ch.send("@WYou -@RNEED@W- to @ylevel@W you can't hold any more experience.@n\r\n")
            else:
                ch.exp = ch.exp + gain
        if ch.total_level() < 100 and ch.exp >= level_exp(ch, ch.total_level() + 1):
            ch.send("@rYou have earned enough experience to gain a @ylevel@r.@n\r\n")

        if ch.total_level() == 100 and ch.admlevel < 1:
            if ch.race is Race.KANASSAN or ch.race is Race.DEMON:
                diff = int(diff * 1.3)
            if ch.race is Race.ANDROID:
                diff = int(diff * 1.2)
            if ch.mindlink is not None and gain > 0 and not char_get_linker(ch):
                gain, read = _mind_read(g, ch, gain)
                diff = int(diff - read * 0.15)
            if rand_number(g, 1, 5) >= 2:
                ch.gain_base_power_level(int(diff * 0.8) if ch.race is Race.HUMAN else diff, False)
                ch.send("@D[@G+@Y{} @RPL@D]@n ", add_commas(diff))
            if rand_number(g, 1, 5) >= 2:
                ch.gain_base_stamina(int(diff * 0.85) if ch.race is Race.HALFBREED else diff, False)
                ch.send("@D[@G+@Y{} @gSTA@D]@n ", add_commas(diff))
            if rand_number(g, 1, 5) >= 2:
                ch.gain_base_ki(diff, False)
                ch.send("@D[@G+@Y{} @CKi@D]@n", add_commas(diff))
    elif gain < 0:
        gain = max(-g.config_info.play.max_exp_loss, gain)  # Cap max exp lost per death
        ch.exp = ch.exp + gain
        if ch.exp < 0:
            ch.exp = 0


_HUNGRY = {1: "You are extremely hungry!\r\n", 9: "You are hungry!\r\n", 19: "You could use something to eat.\r\n"}
_THIRSTY = {
    1: "You are extremely thirsty!\r\n",
    9: "Your throat is pretty dry!\r\n",
    19: "You could use something to drink.\r\n",
}


def gain_condition(g: GameWorld, ch: Character, condition: int, value: int) -> None:
    """A player's hunger, thirst or drunkenness changed by value (held to 0 to 48), and what they feel of it."""
    if ch.is_npc() or ch.race is Race.ANDROID:
        return
    if char_get_conditions(g, ch, condition) < 0:
        return
    if opt_le(ch.in_room, room_vnum(1)):
        return
    if has_flag(ch, PlayerFlag.WRITING):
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
            ch.send(said)
    elif condition == THIRST:
        said = next((says for first, says in _THIRSTY.items() if first <= now <= first + 2), None)
        if said is not None:
            ch.send(said)
    elif condition == DRUNK and intoxicated and char_get_conditions(g, ch, DRUNK) <= 0:
        ch.send("You are now sober.\r\n")


def gain_level(g: GameWorld, ch: Character, whichclass: Sensei | None) -> None:
    """ch a level up, if their experience is enough (in their own sensei's line, for None)."""
    if whichclass is None:
        whichclass = ch.sensei
    if ch.total_level() < 100 and ch.exp >= level_exp(ch, ch.total_level() + 1):
        ch.level = ch.level + 1
        advance_level(g, ch, whichclass)
        mudlog(g, LOG_BRF, max(ADMLVL_IMMORT, ch.invis_level), True, "{} advanced level to level {:d}.",
               ch.display_name(), ch.total_level())  # fmt: skip
        ch.send("You rise a level!\r\n")
        ch.exp = ch.exp - level_exp(ch, ch.total_level())
        write_aliases(g, ch)
        save_char(g, ch)


def gain_exp_regardless(g: GameWorld, ch: Character, gain: int) -> None:
    """Experience gained (or lost) past any cap: a player rising as many levels as it makes."""
    is_altered = False
    num_levels = 0

    gain = int(gain * float(g.config_info.play.exp_multiplier))
    ch.exp = ch.exp + gain
    if ch.exp < 0:
        ch.exp = 0

    if not ch.is_npc():
        while ch.total_level() < g.config_info.play.level_cap - 1 and ch.exp >= level_exp(ch, ch.total_level() + 1):
            ch.level = ch.level + 1
            num_levels += 1
            advance_level(g, ch, ch.sensei)
            is_altered = True

        if is_altered:
            mudlog(g, LOG_BRF, max(ADMLVL_IMMORT, ch.invis_level), True,
                   "{} advanced {:d} level{} to level {:d}.", ch.display_name(), num_levels,
                   "" if num_levels == 1 else "s", ch.total_level())  # fmt: skip
            if num_levels == 1:
                ch.send("You rise a level!\r\n")
            else:
                ch.send("You rise {:d} levels!\r\n", num_levels)


# ---- point_update(): the game hour's regeneration and timers (a third of an hour, in fact) ----

sick_fail = 2


def _plus(gain: int, x: float) -> int:
    """gain += x, with x a float: the sum truncated back to an int."""
    return int(gain + x)


def _times(gain: int, x: float) -> int:
    """gain = gain * x, with x a double."""
    return int(gain * x)


def _barrier_shed(g: GameWorld, ch: Character) -> None:
    if not has_flag(ch, AffFlag.SANCTUARY):
        return
    if ch.skill(Skill.AQUA_BARRIER) > 0:
        return
    chance = axion_dice(g, 0)
    barrier = ch.skill(Skill.BARRIER)
    concentrate = ch.skill(Skill.CONCENTRATION)
    rate = next((r for least, r in _BARRIER_RATES if barrier >= least), 0.3)
    loss = int(ch.barrier * rate)
    recharge = 0
    if concentrate >= chance:
        recharge = _times(loss, 0.5)
    ch.barrier = ch.barrier - loss
    if ch.barrier <= 0:
        ch.barrier = 0
        act(g, "@cYour barrier disappears.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@c$n@c's barrier disappears.@n", True, ch, None, None, act_target(act_to.room))
    else:
        act(g, "@cYour barrier loses some energy.@n", True, ch, None, None, act_target(act_to.actor))
        ch.send("@D[@C{}@D]@n\r\n", add_commas(loss))
        act(g, "@c$n@c's barrier sends some sparks into the air as it seems to get a bit weaker.@n", True, ch, None, None,
            act_target(act_to.room))  # fmt: skip
    if recharge > 0 and ch.current_ki() < ch.maximum_ki():
        ch.gain_ki(recharge, True)
        ch.send("@CYou reabsorb some of the energy lost into your body!@n\r\n")


# The barrier's loss each update, by the barrier skill: (at least, rate), 0.3 below 20
_BARRIER_RATES = ((100, 0.01), (95, 0.02), (90, 0.04), (80, 0.08), (70, 0.10), (60, 0.15), (50, 0.20), (40, 0.25),
                  (30, 0.27), (20, 0.29))  # fmt: skip


def _healthy_check(g: GameWorld, ch: Character) -> None:
    """If they have the Healthy trait then they have a chance to lose each of these"""
    if not ch.bonuses[BONUS_HEALTHY] or ch.position != POS_SLEEPING:
        return
    roll = rand_number(g, 1, 100)
    lucky = roll >= 70
    change = False
    if has_flag(ch, AffFlag.SHOCKED) and lucky:
        set_flag(ch, AffFlag.SHOCKED, False)
        change = True
    if has_flag(ch, AffFlag.MBREAK) and lucky:
        set_flag(ch, AffFlag.MBREAK, False)
        change = True
    if ch.has_affect_setting(AffFlag.WITHER) and lucky:
        ch.remove_affects_setting(AffFlag.WITHER)
        save_char(g, ch)
        change = True
    if has_flag(ch, AffFlag.CURSE) and lucky:
        set_flag(ch, AffFlag.CURSE, False)
        change = True
    if has_flag(ch, AffFlag.POISON) and lucky:
        ch.remove_empty_affects_setting(AffFlag.POISON)
        change = True
    if has_flag(ch, AffFlag.PARALYZE) and lucky:
        ch.remove_empty_affects_setting(AffFlag.PARALYZE)
        change = True
    if has_flag(ch, AffFlag.PARA) and lucky:
        ch.remove_empty_affects_setting(AffFlag.PARA)
        change = True
    if has_flag(ch, AffFlag.BLIND) and lucky:
        ch.remove_empty_affects_setting(AffFlag.BLIND)
        change = True
    if ch.has_affect_setting(AffFlag.HYDROZAP) and lucky:
        ch.remove_affects_setting(AffFlag.HYDROZAP)
        save_char(g, ch)
        change = True
    if has_flag(ch, AffFlag.KNOCKED) and lucky:
        set_flag(ch, AffFlag.KNOCKED, False)
        ch.position = POS_SITTING
        change = True
    if change:
        ch.send("@CYou feel your body recover from all its ailments!@n\r\n")


def _wearing_stardust(g: GameWorld, ch: Character) -> bool:
    """quirk: 26 pieces of stardust armour, with only NUM_WEARS - 1 places to wear them: never"""
    count = 0
    for i in range(1, NUM_WEARS):
        obj = ch.worn[i]
        if obj is not None and raw_or_none(obj_get_vnum(g, obj)) in range(1110, 1120):
            count += 1
    return count == 26


def _in_regen_room(g: GameWorld, ch: Character) -> bool:
    """A regen room, or a badly damaged one for a Destroyer."""
    where = ch.in_room
    return has_flag(room_of(g, where), RoomFlag.REGEN) or (
        ch.bonuses[BONUS_DESTROYER] > 0 and room_get_dmg(g, where) >= 75
    )


def _sits_on(g: GameWorld, ch: Character, vnum: int) -> bool:
    chair = ch.sits
    return chair is not None and obj_get_vnum(g, chair) == obj_vnum(vnum)


def _standing_hoshijin_bonus(ch: Character) -> bool:
    """Only a Hoshijin in a star phase gains more standing; everyone else, a quarter."""
    return ch.race is Race.HOSHIJIN and ch.starphase > 0


def _weather_and_place(g: GameWorld, ch: Character, gain: int, arlian_mult: int) -> int:
    """A female Arlian outdoors gains more."""
    if ch.race is Race.ARLIAN and ch.is_female() and ch.is_outside():
        gain *= arlian_mult
    return gain


def _kanassan_hoshijin_tank(g: GameWorld, ch: Character, gain: int) -> int:
    """Kanassans in rain and underwater, Hoshijin in a star phase, and the healing tank gain more."""
    if ch.race is Race.KANASSAN and g.weather_info.sky == SKY_RAINING and ch.is_outside():
        gain = _plus(gain, gain * 0.1)
    if ch.race is Race.KANASSAN and room_sunken(g, ch.in_room):
        gain *= 16
    if ch.race is Race.HOSHIJIN and ch.starphase > 0:
        gain *= 2
    if has_flag(ch, PlayerFlag.HEALT) and ch.sits is not None:
        gain *= 20
    return gain


def _mana_gain(g: GameWorld, ch: Character) -> int:
    """manapoint gain pr. game hour"""
    gain = 0
    if ch.is_npc():
        gain = ch.maximum_ki() // 70  # Neat and fast
    else:
        if _in_regen_room(g, ch):
            if ch.race is Race.KONATSU:
                gain = ch.maximum_ki() // 12
            if ch.race is Race.MUTANT:
                gain = ch.maximum_ki() // 11
            if ch.race is Race.ARLIAN:
                gain = ch.maximum_ki() // 30
            if ch.race is not Race.KONATSU and ch.race is not Race.MUTANT:
                gain = ch.maximum_ki() // 10
        elif not has_flag(room_of(g, ch.in_room), RoomFlag.REGEN):
            if ch.race is Race.KONATSU:
                gain = ch.maximum_ki() // 15
            if ch.race is Race.MUTANT:
                gain = ch.maximum_ki() // 13
            if ch.race is not Race.KONATSU and ch.race is not Race.MUTANT:
                gain = ch.maximum_ki() // 12
            if has_flag(room_of(g, ch.in_room), RoomFlag.BEDROOM):
                gain = _plus(gain, gain * 0.25)
            if ch.race is Race.ARLIAN:
                gain = ch.maximum_ki() // 40
        # Position calculations
        pos = ch.position
        sits = ch.sits
        if pos == POS_STANDING:
            gain = gain + gain // 2 if _standing_hoshijin_bonus(ch) else gain // 4
        elif pos == POS_FIGHTING:
            gain = gain // 4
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
                gain += gain // 2
            elif _sits_on(g, ch, 19090) and ch.race is not Race.ARLIAN:
                gain *= 2
                gain = _plus(gain, gain * 0.1)
            elif _sits_on(g, ch, 19092) and ch.race is not Race.ARLIAN:
                gain *= 2
                gain = _plus(gain, gain * 0.3)
            else:
                gain *= 2
        elif pos == POS_SITTING:
            if sits is None:
                gain += gain // 4
            elif _sits_on(g, ch, 19090):
                gain = _plus(gain, gain * 0.6)
            elif _sits_on(g, ch, 19092):
                gain = _plus(gain, gain * 0.8)
            else:
                gain = _plus(gain, gain * 0.5)

    if ch.in_room is not None and cook_element(g, ch.in_room) == 1:
        gain = _plus(gain, gain * 0.2)
    gain = _weather_and_place(g, ch, gain, 4)
    gain = _kanassan_hoshijin_tank(g, ch, gain)
    if ch.has_affect_setting(AffFlag.SPECIAL_POSE) and axion_dice(g, 0) > ch.skill(Skill.SPECIAL_POSE):
        ch.remove_affects_setting(AffFlag.SPECIAL_POSE)
        ch.send("You feel slightly less confident now.\r\n")
        save_char(g, ch)
    if ch.has_affect_setting(AffFlag.HYDROZAP) and rand_number(g, 1, 4) >= 4:
        ch.remove_affects_setting(AffFlag.HYDROZAP)
        save_char(g, ch)

    concentration = ch.skill(Skill.CONCENTRATION)
    if concentration >= 100:
        gain += gain // 2
    elif concentration >= 75:
        gain += gain // 4
    elif concentration >= 50:
        gain += gain // 6
    elif concentration >= 25:
        gain += gain // 8
    elif 0 < concentration < 25:
        gain += gain // 10

    if has_flag(ch, AffFlag.BLESS):
        gain *= 2
    if has_flag(ch, AffFlag.CURSE):
        gain = gain // 5
    if ch.foodr > 0 and rand_number(g, 1, 2) == 2:
        ch.foodr = ch.foodr - 1
    if not ch.is_npc() and has_flag(ch, PrefFlag.HINTS) and rand_number(g, 1, 5) == 5:
        hint_system(g, ch, 0)
    if has_flag(ch, AffFlag.POISON):
        gain = gain // 4
    if cook_element(g, ch.in_room) == 1:
        gain *= 2
    return gain


def _hit_gain(g: GameWorld, ch: Character) -> int:
    """Hitpoint gain pr. game hour"""
    gain = 0
    if ch.is_npc():
        gain = ch.effective_maximum_power_level() // 70  # Neat and fast
    else:
        if _in_regen_room(g, ch):
            if ch.race is Race.HUMAN:
                gain = ch.effective_maximum_power_level() // 20
            if ch.race is Race.ARLIAN:
                gain = ch.effective_maximum_power_level() // 30
            if ch.race is Race.NAMEK:
                gain = ch.effective_maximum_power_level() // 2
            if ch.race is Race.MUTANT:
                gain = ch.effective_maximum_power_level() // 11
            if ch.race is not Race.HUMAN and ch.race is not Race.NAMEK and ch.race is not Race.MUTANT:
                gain = ch.effective_maximum_power_level() // 10
        elif not has_flag(room_of(g, ch.in_room), RoomFlag.REGEN):
            if ch.race is Race.HUMAN:
                gain = ch.effective_maximum_power_level() // 30
            if ch.race is Race.NAMEK:
                gain = ch.effective_maximum_power_level() // 4
            if ch.race is Race.MUTANT:
                gain = ch.effective_maximum_power_level() // 16
            if ch.race is Race.ARLIAN:
                gain = ch.effective_maximum_power_level() // 40
            if ch.race is not Race.HUMAN and ch.race is not Race.NAMEK and ch.race is not Race.MUTANT:
                gain = ch.effective_maximum_power_level() // 15
            if has_flag(room_of(g, ch.in_room), RoomFlag.BEDROOM):
                gain = _plus(gain, gain * 0.25)
        # Position calculations
        pos = ch.position
        sits = ch.sits
        absorber = ch.race is Race.ANDROID and has_flag(ch, PlayerFlag.ABSORB)
        if pos == POS_STANDING:
            if not _standing_hoshijin_bonus(ch):
                gain = gain // 4
            elif absorber:
                gain = gain // 3
            else:
                gain += gain // 2
        elif pos == POS_FIGHTING:
            gain = gain // 4
        elif pos == POS_SLEEPING:
            if ch.race is Race.ARLIAN:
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
                gain += gain // 2
            elif absorber:
                gain = _times(gain, 1.5)
            elif _sits_on(g, ch, 19090) and ch.race is not Race.ARLIAN:
                gain = _plus(gain, gain * 1.1)
            else:
                gain *= 2
        elif pos == POS_SITTING:
            if sits is None:
                gain += gain // 4
            elif absorber:
                gain = _times(gain, 0.5)
            elif _sits_on(g, ch, 19090) and ch.race is not Race.ARLIAN:
                gain = _plus(gain, gain * 0.6)
            else:
                gain = _plus(gain, gain * 0.5)
    _healthy_check(g, ch)

    gain = _weather_and_place(g, ch, gain, 4)
    gain = _kanassan_hoshijin_tank(g, ch, gain)
    if has_flag(ch, AffFlag.BLESS):
        gain *= 2
    if has_flag(ch, AffFlag.CURSE):
        gain = gain // 5
    # Fury Mode Loss for halfbreeds
    if has_flag(ch, PlayerFlag.FURY):
        ch.send("Your fury subsides for now. Next time try to take advantage of it before you calm down.\r\n")
        set_flag(ch, PlayerFlag.FURY, False)
    if has_flag(ch, AffFlag.POISON):
        gain = gain // 4
    if cook_element(g, ch.in_room) == 1:
        gain *= 2
    if not ch.is_npc() and has_flag(ch, PlayerFlag.ABSORB):
        gain = gain // 8
    if ch.regen > 0:
        gain = _plus(gain, (gain * 0.01) * ch.regen)
    return gain


def _move_gain(g: GameWorld, ch: Character) -> int:
    """move gain pr. game hour"""
    gain = 0
    if ch.is_npc():
        gain = ch.maximum_stamina() // 70  # Neat and fast
    else:
        if _in_regen_room(g, ch):
            if ch.race is Race.MUTANT:
                gain = ch.maximum_stamina() // 7
            if ch.race is Race.ARLIAN:
                gain = ch.maximum_stamina() // 4
            if ch.race is not Race.MUTANT:
                gain = ch.maximum_stamina() // 6
        elif not has_flag(room_of(g, ch.in_room), RoomFlag.REGEN):
            if ch.race is Race.MUTANT:
                gain = ch.maximum_stamina() // 9
            if ch.race is not Race.MUTANT:
                gain = ch.maximum_stamina() // 8
            if has_flag(room_of(g, ch.in_room), RoomFlag.BEDROOM):
                gain = _plus(gain, gain * 0.25)
        # Position calculations
        pos = ch.position
        sits = ch.sits
        arlian = ch.race is Race.ARLIAN
        if pos == POS_STANDING:
            gain = gain + gain // 2 if _standing_hoshijin_bonus(ch) else gain // 4
        elif pos == POS_FIGHTING:
            gain = gain // 4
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
                gain += gain // 2
            elif _sits_on(g, ch, 19090) and not arlian:
                gain = _plus(gain, gain * 1.1)
            elif _sits_on(g, ch, 19091) and not arlian:
                gain = _plus(gain, gain * 1.3)
            else:
                gain += gain
        elif pos == POS_SITTING:
            if sits is None:
                gain += gain // 4
            elif _sits_on(g, ch, 19090) and not arlian:
                gain = _plus(gain, gain * 0.6)
            elif _sits_on(g, ch, 19091) and not arlian:
                gain = _plus(gain, gain * 0.8)
            else:
                gain += gain // 2

    gain = _weather_and_place(g, ch, gain, 2)
    if ch.race is Race.NAMEK:
        gain = _times(gain, 0.5)
    gain = _kanassan_hoshijin_tank(g, ch, gain)
    if has_flag(ch, AffFlag.BLESS):
        gain *= 2
    if has_flag(ch, AffFlag.CURSE):
        gain = gain // 5
    if has_flag(ch, AffFlag.POISON):
        gain = gain // 4
    if not ch.gravity_cost(0):
        ch.send("This gravity is wearing you out!\r\n")
        gain = gain // 4
    if has_flag(room_of(g, ch.in_room), RoomFlag.AURA):
        gain = ch.maximum_stamina() - ch.current_stamina()
    if cook_element(g, ch.in_room) == 1:
        gain *= 2
    if ch.regen > 0:
        gain = _plus(gain, (gain * 0.01) * ch.regen)
    return gain


def _grow_tail(g: GameWorld, ch: Character) -> None:
    ch.tail_growth = ch.tail_growth + 1


def _tail_grown(g: GameWorld, ch: Character) -> None:
    if ch.tail_growth >= 10:
        ch.send("@wYour tail grows back.@n\r\n")
        act(g, "$n@w's tail grows back.@n", True, ch, None, None, act_target(act_to.room))
        ch.gain_tail(True)
        ch.tail_growth = 0


def _lose_int_wis(g: GameWorld, ch: Character) -> None:
    ch.real_abils.intel = ch.real_abils.intel - 1
    ch.real_abils.wis = ch.real_abils.wis - 1
    ch.send("@RDue to the stress you've lost 1 Intelligence and Wisdom!@n\r\n")
    if ch.real_abils.wis < 4:
        ch.real_abils.wis = 4
    if ch.real_abils.intel < 4:
        ch.real_abils.intel = 4


def _update_flags(g: GameWorld, ch: Character) -> None:
    if ch.bonuses[BONUS_LATE] and ch.position == POS_SLEEPING and rand_number(g, 1, 3) == 3:
        if (
            ch.current_power_level() >= ch.effective_maximum_power_level()
            and ch.current_stamina() >= ch.maximum_stamina()
            and ch.current_ki() >= ch.maximum_ki()
        ):
            ch.send("You FINALLY wake up.\r\n")
            act(g, "$n wakes up.", True, ch, None, None, act_target(act_to.room))
            ch.position = POS_SITTING

    if has_flag(ch, AffFlag.KNOCKED) and ch.fighting is None:
        ch.cure_knockout(True)

    _barrier_shed(g, ch)

    if has_flag(ch, AffFlag.FIRESHIELD) and ch.fighting is None and rand_number(g, 1, 101) > ch.skill(Skill.FIRESHIELD):
        ch.send("Your fireshield disappears.\r\n")
        set_flag(ch, AffFlag.FIRESHIELD, False)
    if has_flag(ch, AffFlag.ZANZOKEN) and ch.fighting is None and rand_number(g, 1, 3) == 2:
        ch.send("You lose concentration and no longer are ready to zanzoken.\r\n")
        set_flag(ch, AffFlag.ZANZOKEN, False)
    if has_flag(ch, AffFlag.ENSNARED) and rand_number(g, 1, 3) == 2:
        ch.send("The silk ensnaring your arms disolves enough for you to break it!\r\n")
        set_flag(ch, AffFlag.ENSNARED, False)

    saiyan_blood = ch.race is Race.SAIYAN or ch.race is Race.HALFBREED
    if saiyan_blood and has_flag(ch, PlayerFlag.TRANS1) and not has_flag(ch, PlayerFlag.FPSSJ):
        ch.absorbs = ch.absorbs + 1
        if ch.absorbs >= 300:
            ch.send(
                "You have mastered the base Super Saiyan transformation and achieved Full Power Super Saiyan! Super Saiyan First can now be maintained effortlessly.\r\n"
            )
            set_flag(ch, PlayerFlag.FPSSJ, True)
            ch.absorbs = 0

    if not ch.is_npc() and not has_flag(ch, PlayerFlag.STAIL) and not has_flag(ch, PlayerFlag.NOGROW) and saiyan_blood:
        if (
            (ch.racial_preference() == 1 and rand_number(g, 1, 50) >= 40)
            or ch.racial_preference() != 1
            or ch.race is Race.SAIYAN
        ):
            _grow_tail(g, ch)
        _tail_grown(g, ch)
    if not ch.is_npc() and not has_flag(ch, PlayerFlag.TAIL) and (ch.race is Race.ICER or ch.race is Race.BIO):
        _grow_tail(g, ch)
        _tail_grown(g, ch)
    if has_flag(ch, AffFlag.MBREAK) and rand_number(g, 1, 3 + sick_fail) == 2:
        ch.send("@wYour mind is no longer in turmoil, you can charge ki again.@n\r\n")
        set_flag(ch, AffFlag.MBREAK, False)
        if (ch.skill(Skill.TELEPATHY) <= 0 and rand_number(g, 1, 2) == 2) or (
            ch.skill(Skill.TELEPATHY) <= 0 and rand_number(g, 1, 20) == 1
        ):
            _lose_int_wis(g, ch)
    if has_flag(ch, AffFlag.SHOCKED) and rand_number(g, 1, 4) == 4:
        ch.send("@wYour mind is no longer shocked.@n\r\n")
        if ch.skill(Skill.TELEPATHY) > 0:
            skill = ch.skill(Skill.TELEPATHY)
            ch.improve_skill(Skill.TELEPATHY, 0)
            while rand_number(g, 1, 8) != 5:
                ch.improve_skill(Skill.TELEPATHY, 0)
            if skill < ch.skill(Skill.TELEPATHY):
                ch.send("Your mental damage and recovery has taught you things about your own mind.\r\n")
        set_flag(ch, AffFlag.SHOCKED, False)
    if has_flag(ch, AffFlag.FROZEN) and rand_number(g, 1, 2) == 2:
        ch.send("@wYou realize you have thawed enough and break out of the ice holding you prisoner!\r\n")
        act(g, "$n@W breaks out of the ice holding $m prisoner!", True, ch, None, None, act_target(act_to.room))
        set_flag(ch, AffFlag.FROZEN, False)
    if ch.has_affect_setting(AffFlag.WITHER) and rand_number(g, 1, 6 + sick_fail) == 2:
        ch.send("@wYour body returns to normal and you beat the withering that plagued you.\r\n")
        act(g, "$n@W's looks more fit now.", True, ch, None, None, act_target(act_to.room))
        ch.remove_affects_setting(AffFlag.WITHER)
        save_char(g, ch)
    if _wearing_stardust(g, ch):
        set_flag(ch, AffFlag.ZANZOKEN, True)
        ch.send("The stardust armor blesses you with a free zanzoken when you next need it.\r\n")


# Senseis' rooms, for those idled out in the newbie area past level 1
_SENSEI_ROOMS: tuple[tuple[Callable[[Character], bool], int], ...] = (
    (Sensei.ROSHI.matches, 1130), (Sensei.KABITO.matches, 12098), (Sensei.NAIL.matches, 11683), (Sensei.BARDOCK.matches, 2268),
    (Sensei.KRANE.matches, 13009), (Sensei.TAPION.matches, 8231), (Sensei.PICCOLO.matches, 1659), (Sensei.ANDSIX.matches, 1713),
    (Sensei.DABURA.matches, 6486), (Sensei.FRIEZA.matches, 4282), (Sensei.GINYU.matches, 4289),
)  # fmt: skip


def _void_load_room(g: GameWorld, ch: Character) -> None:
    """Where an idler pulled into the void comes back to."""
    here = nn(ch.in_room)
    if here in (room_vnum(0), room_vnum(1)):
        ch.load_room = ch.load_room
    if not has_flag(room_of(g, here), RoomFlag.PAST) and (here < room_vnum(19800) or here > room_vnum(19899)):
        ch.load_room = here
    if has_flag(room_of(g, here), RoomFlag.PAST):
        ch.load_room = room_vnum(1561)
    if room_vnum(2002) <= here <= room_vnum(2011):
        ch.load_room = room_vnum(1960)
    if here == room_vnum(2069):
        ch.load_room = room_vnum(2017)
    if here == room_vnum(2070):
        ch.load_room = room_vnum(2046)
    if room_vnum(101) <= here <= room_vnum(139):
        if ch.total_level() == 1:
            ch.load_room = room_vnum(100)
            ch.exp = 0
        else:
            for is_sensei, room in _SENSEI_ROOMS:
                if is_sensei(ch):
                    ch.load_room = room_vnum(room)


def _check_idling(g: GameWorld, ch: Character) -> None:
    if dball_count(g, ch):
        return
    ch.timer = ch.timer + 1
    if ch.timer <= g.config_info.play.idle_void:
        return
    if ch.was_in_room is None and ch.in_room is not None:
        ch.was_in_room = ch.in_room
        fighting = ch.fighting
        if fighting is not None:
            stop_fighting(g, fighting)
            stop_fighting(g, ch)
        _void_load_room(g, ch)
        act(g, "$n disappears into the void.", True, ch, None, None, act_target(act_to.room))
        ch.send("You have been idle, and are pulled into a void.\r\n")
        save_char(g, ch)
        ch.leave()
        char_to_room(g, ch, room_vnum(1))
    elif ch.timer > g.config_info.play.idle_rent_time:
        if ch.in_room is not None:
            ch.leave()
            char_to_room(g, ch, room_vnum(3))
        d = ch.desc
        if d is not None:
            ch.send("You are idle and are extracted safely from the game.\r\n")
            d.connected = CON_DISCONNECT
            # For the 'if (d->character)' test in close(). -gg 3/1/98 (Happy anniversary.)
            d.character = None
            ch.desc = None
        Crash_rentsave(g, ch, 0)
        mudlog(g, LOG_CMP, ADMLVL_GOD, True, "{} force-rented and extracted (idle).", ch.display_name())
        ch.extract()


# The limbs, by limb_condition's index: (name, whose condition the broken limb's "feels better" shows (quirk: the
# right arm's, for all but the right arm), what fully recovering says (quirk: "as" for the left leg))
_LIMBS = (("right arm", 0, "Your right arm has fully recovered.\r\n"), ("left arm", 0, "Your left arm has fully recovered.\r\n"),
          ("right leg", 0, "Your right leg has fully recovered.\r\n"), ("left leg", 0, "Your left leg as fully recovered.\r\n"))  # fmt: skip


def _heal_limb(g: GameWorld, ch: Character) -> None:
    healrate = 0
    recovered = False
    if has_flag(ch, PlayerFlag.BANDAGED):
        healrate += 10
    pos = ch.position
    if pos == POS_SITTING:
        healrate += 1
    elif pos == POS_RESTING:
        healrate += 3
    elif pos == POS_SLEEPING:
        healrate += 5

    if healrate > 0:
        for i, (name, shown, full) in enumerate(_LIMBS):
            cond = ch.limb_condition[i]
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
                    ch.limb_condition[i] = cond + healrate
                    recovered = True
                else:
                    ch.limb_condition[i] = cond + healrate
                    ch.send("Your {} feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", name, ch.limb_condition[shown], "%", "%")  # fmt: skip
            elif cond + healrate < 100:
                ch.limb_condition[i] = cond + healrate
                ch.send("Your {} feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", name, ch.limb_condition[i], "%", "%")  # fmt: skip
            elif cond < 100 and cond + healrate >= 100:
                ch.limb_condition[i] = 100
                ch.send(full)

        if not has_flag(ch, PlayerFlag.BANDAGED) and recovered and axion_dice(g, -10) > ch.aff_abils.con:
            ch.real_abils.str = ch.real_abils.str - 1
            ch.real_abils.dex = ch.real_abils.dex - 1
            ch.real_abils.cha = ch.real_abils.cha - 1
            ch.send("@RYou lose 1 Strength, Agility, and Speed!\r\n")
            if ch.real_abils.str < 4:
                ch.real_abils.str = 4
            if ch.real_abils.con < 4:
                ch.real_abils.con = 4
            if ch.real_abils.dex < 4:
                ch.real_abils.dex = 4
            if ch.real_abils.cha < 4:
                ch.real_abils.cha = 4
            save_char(g, ch)

    if has_flag(ch, PlayerFlag.BANDAGED) and recovered:
        set_flag(ch, PlayerFlag.BANDAGED, False)
        ch.send("You remove your bandages.\r\n")


def _has_timer_trigger(obj: Object) -> bool:
    sc = obj.script
    return sc is not None and bool(sc.types & ObjTrig.TIMER.word(0))


def _update_object(g: GameWorld, obj: Object, use: int) -> None:
    """(handler.cpp) Runs down the timers of obj and what it contains"""
    # dont update objects with a timer trigger
    if not _has_timer_trigger(obj) and obj.timer > 0:
        obj.timer = obj.timer - use
    _update_objects(g, obj.contains, use)


def _update_objects(g: GameWorld, contents: id_list, use: int) -> None:
    for id_ in contents.ids():
        obj = obj_by_id(g, id_)
        if obj is not None:
            _update_object(g, obj, use)


def _update_char_objects(g: GameWorld, ch: Character) -> None:
    """(handler.cpp) Lights burning down, and the timers of everything ch wears and carries."""
    for i in range(NUM_WEARS):
        eq = ch.worn[i]
        if eq is None:
            continue
        if eq.type_flag == ITEM_LIGHT and eq.value[VAL_LIGHT_HOURS] > 0 and eq.value[VAL_LIGHT_TIME] <= 0:
            eq.value[VAL_LIGHT_HOURS] = eq.value[VAL_LIGHT_HOURS] - 1
            j = eq.value[VAL_LIGHT_HOURS]
            eq.value[VAL_LIGHT_TIME] = 3
            if j == 1:
                ch.send("Your light begins to flicker and fade.\r\n")
                act(g, "$n's light begins to flicker and fade.", False, ch, None, None, act_target(act_to.room))
            elif j == 0:
                ch.send("Your light sputters out and dies.\r\n")
                act(g, "$n's light sputters out and dies.", False, ch, None, None, act_target(act_to.room))
                room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)
        elif eq.type_flag == ITEM_LIGHT and eq.value[VAL_LIGHT_HOURS] > 0:
            eq.value[VAL_LIGHT_TIME] = eq.value[VAL_LIGHT_TIME] - 1
        _update_object(g, eq, 2)
    if ch.carrying:
        _update_objects(g, ch.carrying, 1)


def _relax(g: GameWorld, i: Character) -> None:
    """A player relaxes in a house, and unrelaxes elsewhere."""
    if has_flag(room_of(g, i.in_room), RoomFlag.HOUSE):
        i.relax_count = i.relax_count + 1
    elif i.relax_count >= 464:
        i.relax_count = i.relax_count - 4
    elif i.relax_count >= 232:
        i.relax_count = i.relax_count - 3
    elif i.relax_count > 0 and rand_number(g, 1, 3) == 3:
        i.relax_count = i.relax_count - 2
    else:
        i.relax_count = i.relax_count - 1
    if i.relax_count < 0:
        i.relax_count = 0


def _aura_light(g: GameWorld, i: Character) -> None:
    if (i.current_ki()) > (_mana_gain(g, i) + i.percent_of_maximum_ki(0.05)):
        i.send("You send more energy into your aura to keep the light active.\r\n")
        i.lose_ki(_mana_gain(g, i) + i.percent_of_maximum_ki(0.05), 0)
    else:
        i.send("You don't have enough energy to keep the aura active.\r\n")
        act(g, "$n's aura slowly stops shining and fades.\r\n", True, i, None, None, act_target(act_to.room))
        set_flag(i, PlayerFlag.AURALIGHT, False)
        room_set_light(g, i.in_room, room_get_light(g, i.in_room) - 1)


def _sleep_and_kaioken(g: GameWorld, i: Character) -> None:
    x = i.kaioken * 5 + 5
    if i.sleeptime > 0 and i.position != POS_SLEEPING:
        i.sleeptime = i.sleeptime - 1
    if i.sleeptime < 8 and i.position == POS_SLEEPING:
        i.sleeptime = i.sleeptime + rand_number(g, 2, 4)
        if i.sleeptime > 8:
            i.sleeptime = 8
    if i.kaioken > 0:
        i.improve_skill(Skill.KAIOKEN, -1)
        if i.skill(Skill.KAIOKEN) < rand_number(g, 1, x) or i.current_stamina() <= i.maximum_stamina() // 10:
            i.remove_kaioken(2)


def _swim(g: GameWorld, i: Character) -> None:
    """Treading deep water, by stamina against what's carried, or drowning."""
    weight = i.carried_weight()
    if i.current_stamina() >= weight:
        act(g, "@bYou swim in place.@n", True, i, None, None, act_target(act_to.actor))
        act(g, "@C$n@b swims in place.@n", True, i, None, None, act_target(act_to.room))
        i.lose_stamina(weight, 0)
        return
    i.lose_stamina(weight, 0)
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
    if i.current_power_level() - i.effective_maximum_power_level() // 3 <= 0:
        act(g, "@rYou drown!@n", True, i, None, None, act_target(act_to.actor))
        act(g, "@R$n@r drowns!@n", True, i, None, None, act_target(act_to.room))
        die(g, i, None)
    else:
        i.lose_health(i.effective_maximum_power_level() // 3, 0)


def _breathe(g: GameWorld, i: Character, space: bool) -> None:
    """No air, underwater or in space: ki holds an atmosphere, or the breath is held, or they drown."""
    if space:
        ki_holds = float(i.current_ki() - _mana_gain(g, i)) > i.maximum_ki() * 0.005
    else:
        ki_holds = i.current_ki() - _mana_gain(g, i) > i.maximum_ki() // 200
    if ki_holds:
        i.send("Your ki holds an atmosphere around you.\r\n")
        i.lose_ki(_mana_gain(g, i) + i.percent_of_maximum_ki(0.005), 0)
    elif float(i.current_power_level() - _hit_gain(g, i)) > i.effective_maximum_power_level() * 0.05:
        i.send("You struggle trying to hold your breath!\r\n")
        i.lose_health(_hit_gain(g, i) + i.percent_of_maximum_health(0.05), 0)
    elif i.current_power_level() <= i.effective_maximum_power_level() // 20:
        i.send("You have drowned!\r\n")
        if space:
            i.lose_health_percent(1, 1)
        act(g, "@W$n@W drowns right in front of you.@n", False, i, None, None, act_target(act_to.room))
        die(g, i, None)


def _lava_burns(g: GameWorld, i: Character) -> None:
    act(g, "@rYour legs are burned by the lava!@n", True, i, None, None, act_target(act_to.actor))
    act(g, "@R$n@r's legs are burned by the lava!@n", True, i, None, None, act_target(act_to.room))
    if i.is_npc() and i.is_humanoid() and rand_number(g, 1, 2) == 2:
        acmd("do_fly")(g, i, "", 0, 0)
    i.lose_health_percent(0.05, 0)
    if i.current_power_level() < 0:
        act(g, "@rYou have burned to death!@n", True, i, None, None, act_target(act_to.actor))
        act(g, "@R$n@r has burned to death!@n", True, i, None, None, act_target(act_to.room))
        die(g, i, None)


def _leave_tank(g: GameWorld, i: Character, chair: Object) -> None:
    act(g, "You step out of the now empty healing tank.", True, i, None, None, act_target(act_to.actor))
    act(g, "@C$n@w steps out of the now empty healing tank.@n", True, i, None, None, act_target(act_to.room))
    set_flag(i, PlayerFlag.HEALT, False)
    chair.sitting = None
    i.sits = None


def _feel_better(g: GameWorld, i: Character) -> None:
    """A player not at full vitals, and not poisoned, says how the rest went."""
    chair = i.sits
    if has_flag(i, PlayerFlag.HEALT) and chair is not None:
        i.send("@wThe healing tank works wonders on your injuries.@n\r\n")
        chair.healcharge = chair.healcharge - rand_number(g, 1, 2)
        if chair.healcharge == 0:
            i.send("@wThe healing tank is now too low on energy to heal you.\r\n")
            _leave_tank(g, i, chair)
        elif i.is_full_vitals():
            i.send("@wYou are fully recovered now.\r\n")
            _leave_tank(g, i, chair)
    elif has_flag(i, PlayerFlag.HEALT) and chair is None:
        set_flag(i, PlayerFlag.HEALT, False)
    elif i.position == POS_SLEEPING:
        i.send("@wYour sleep does you some good.@n\r\n")
        if i.race is not Race.ANDROID and i.fighting is None:
            i.restore_life_force(False)
    elif i.position == POS_RESTING:
        i.send("@wYou feel relaxed and better.@n\r\n")
        if (
            not i.is_full_life_force()
            and i.race is not Race.ANDROID
            and i.fighting is None
            and i.suppression <= 0
            and i.current_power_level() != i.effective_maximum_power_level()
        ):
            i.gain_life_force_percent(0.15, True)
            i.send("@CYou feel more lively.@n\r\n")
    elif i.position == POS_SITTING:
        i.send("@wYou feel rested and better.@n\r\n")
    else:
        i.send("You feel slightly better.\r\n")


# Poison's cost each update, by constitution: (at least, share of max PL), 0.06 below 20
_POISON_COSTS = ((100, 0.01), (80, 0.02), (50, 0.03), (30, 0.04), (20, 0.05))


def _poison(g: GameWorld, i: Character) -> None:
    con = i.aff_abils.con
    cost = next((c for least, c in _POISON_COSTS if con >= least), 0.06)
    if i.current_power_level() - i.effective_maximum_power_level() * cost > 0:
        i.send("You puke as the poison burns through your blood.\r\n")
        act(g, "$n shivers and then pukes.", True, i, None, None, act_target(act_to.room))
        i.lose_health(int(i.effective_maximum_power_level() * cost), 0)
        return
    i.send("The poison claims your life!\r\n")
    act(g, "$n pukes up blood and falls down dead!", True, i, None, None, act_target(act_to.room))
    poisoner = i.poisonby
    if poisoner is not None:
        if has_flag(poisoner, AffFlag.GROUP):
            group_gain(g, poisoner, i)
        else:
            solo_gain(g, poisoner, i)
        die(g, i, poisoner)
    else:
        die(g, i, None)


def _awake_update(g: GameWorld, i: Character) -> None:
    """A character at stunned or better: flags, regeneration, and the room's hazards."""
    _update_flags(g, i)
    change = not i.is_npc() and not i.is_full_vitals()
    if has_flag(i, PlayerFlag.AURALIGHT):
        _aura_light(g, i)
    if i.race is Race.MUTANT and (i.genome[(0)] == 6 or i.genome[(1)] == 6):
        mutant_limb_regen(g, i)
    _sleep_and_kaioken(g, i)
    if has_flag(i, AffFlag.BURNED) and rand_number(g, 1, 5) >= 4:
        i.send("Your burns are healed now.\r\n")
        act(g, "$n@w's burns are now healed.@n", True, i, None, None, act_target(act_to.room))
        set_flag(i, AffFlag.BURNED, False)

    i.gain_health(_hit_gain(g, i), True)
    i.gain_stamina(_move_gain(g, i), True)
    i.gain_ki(_mana_gain(g, i), True)
    if not i.is_npc():
        _heal_limb(g, i)

    if room_sect(g, i.in_room) == SECT_WATER_NOSWIM and i.carrier() is None and i.race is not Race.KANASSAN:
        _swim(g, i)
    if not has_o2(i) and room_sunken(g, i.in_room) and not has_flag(room_of(g, i.in_room), RoomFlag.SPACE):
        _breathe(g, i, False)
    if not has_o2(i) and has_flag(room_of(g, i.in_room), RoomFlag.SPACE):
        _breathe(g, i, True)
    if (not has_flag(i, AffFlag.FLYING) and room_get_geffect(g, i.in_room) == 6
            and not has_flag(i, MobFlag.NOKILL) and i.race is not Race.DEMON):  # fmt: skip
        _lava_burns(g, i)
    if change and not has_flag(i, AffFlag.POISON):
        _feel_better(g, i)
    if has_flag(i, AffFlag.POISON):
        _poison(g, i)
    if i.position <= POS_STUNNED:
        update_pos(g, i)


def _point_update_characters(g: GameWorld) -> None:
    for i in g.each_character():
        if not i.is_npc() and i.in_room is not None:
            _relax(g, i)
        if rand_number(g, 1, 2) == 2:
            gain_condition(g, i, HUNGER, -1)
        if rand_number(g, 1, 2) == 2:
            gain_condition(g, i, THIRST, -1)
        if rand_number(g, 1, 2) == 2:
            gain_condition(g, i, DRUNK, -1)
        if i.is_npc():
            i.aggtimer = 0

        if i.position >= POS_STUNNED:
            _awake_update(g, i)
        elif i.position in (POS_INCAP, POS_MORTALLYW):
            continue
        max_ki = i.maximum_ki()
        if (float(i.current_ki()) >= max_ki * 0.5 and float(i.charge) < max_ki * 0.1
                and i.preference == PREFERENCE_KI and not has_flag(i, PlayerFlag.AURALIGHT)):  # fmt: skip
            i.charge = int(max_ki * 0.1)
        if not i.is_npc():
            _update_char_objects(g, i)
            if i.admlevel < g.config_info.play.idle_max_level:
                _check_idling(g, i)
            else:
                i.timer = i.timer + 1


def _people(g: GameWorld, where: room_vnum) -> id_list:
    return nn(room_of(g, where)).people


def _flies(g: GameWorld, j: Object, text: str) -> None:
    """A rotting corpse's message to the first in its room, and the room. A room with nobody hears nothing."""
    where = j.in_room
    if where is None or not _people(g, where):
        return
    first = first_char(g, _people(g, where))
    act(g, text, True, first, j, None, act_target(act_to.actor))
    act(g, text, True, first, j, None, act_target(act_to.room))


_DECAY = {5: "@DFlies start to gather around $p@D.@n", 3: "@DA cloud of flies has formed over $p@D.@n",
          2: "@DMaggots can be seen crawling all over $p@D.@n", 1: "@DMaggots have nearly stripped $p of all its flesh@D.@n"}  # fmt: skip


def _corpse(g: GameWorld, j: Object) -> bool:
    """A corpse rots; True if it's gone, its contents left where it was."""
    if j.timer > 0:
        j.timer = j.timer - 1
    name = j.name
    if "android" not in name and "Android" not in name and not has_flag(j, ExtraFlag.BURIED):
        text = _DECAY.get(j.timer)
        if text is not None:
            _flies(g, j, text)
    if j.timer:
        return False
    carrier = j.carried_by
    if carrier is not None:
        act(g, "$p decays in your hands.", False, carrier, j, None, act_target(act_to.actor))
        where = j.in_room
        if where is not None and _people(g, where):
            first = first_char(g, _people(g, where))
            text = (
                "A quivering horde of maggots consumes $p."
                if "android" not in name
                else "$p breaks down completely into a pile of junk."
            )
            act(g, text, True, first, j, None, act_target(act_to.room))
            act(g, text, True, first, j, None, act_target(act_to.actor))
    for jj in j.inventory:
        jj.leave()
        if j.in_obj is not None:
            j.in_obj.inventory.add(jj)
        elif j.carried_by is not None:
            obj_to_room(g, jj, nn(j.carried_by).in_room)
        elif j.in_room is not None:
            obj_to_room(g, jj, j.in_room)
        else:
            mud_log("SYSERR: Assertion failed at point_update_objects()!")  # the C++'s core_dump()
    j.extract()
    return True


def _melt(weight: int, share: float) -> float:
    """What's left of an ice block's weight after melting, in doubles."""
    return weight - (5 + weight * share)


def _glacial_wall(g: GameWorld, j: Object) -> bool:
    """The glacial wall melts in lava, or a little anyway; True if it's gone."""
    where = j.in_room
    if 1 <= room_get_geffect(g, where) <= 5:
        send_to_room(
            g,
            where,
            "The heat from the lava melts a great deal of the glacial wall and the lava cools a bit in turn.\r\n",
        )
        room_set_geffect(g, where, room_get_geffect(g, where) - 1)
        if _melt(j.weight, 0.025) > 0:
            j.weight = int(_melt(j.weight, 0.025))
            return False
    elif _melt(j.weight, 0.025) > 0:
        j.weight = int(_melt(j.weight, 0.025))
        send_to_room(
            g,
            where,
            str_format("The glacial wall blocking off the {} direction melts some what.\r\n", dirs[j.cost]),
        )
        return False
    send_to_room(
        g,
        where,
        str_format("The glacial wall blocking off the {} direction melts completely away.\r\n", dirs[j.cost]),
    )
    j.extract()
    return True


def _ice(g: GameWorld, j: Object) -> bool:
    """Ice melts; True if it's gone."""
    if obj_get_vnum(g, j) == obj_vnum(79):
        if j.in_room is not None and rand_number(g, 1, 2) == 2:
            return _glacial_wall(g, j)
        return False
    carrier = j.carried_by
    if carrier is not None and j.in_obj is None:
        melt = int(5 + j.weight * 0.02)
        if _melt(j.weight, 0.02) > 0:
            j.weight = j.weight - melt
            carrier.send("{} @wmelts a little.\r\n", j.short_description)
            carrier.carry_weight = carrier.carry_weight - melt
            return False
        carrier.send("{} @wmelts completely away.\r\n", j.short_description)
        j.extract()
        return True
    if j.in_room is not None:
        if _melt(j.weight, 0.02) > 0:
            j.weight = int(_melt(j.weight, 0.02))
            send_to_room(g, j.in_room, str_format("{} @wmelts a little.\r\n", j.short_description))
            return False
        send_to_room(g, j.in_room, str_format("{} @wmelts completely away.\r\n", j.short_description))
        j.extract()
        return True
    return False


def _burns_out(g: GameWorld, j: Object, to_room: str, to_first: str) -> bool:
    """A portal or a flare counts down; True if it's gone."""
    if j.timer > 0:
        j.timer = j.timer - 1
    if j.timer != 0:
        return False
    where = j.in_room
    if where is not None:
        first = first_char(g, _people(g, where))
        act(g, to_room, True, first, j, None, act_target(act_to.room))
        act(g, to_first, True, first, j, None, act_target(act_to.actor))
    j.extract()
    return True


def _point_update_objects(g: GameWorld) -> None:
    for j in g.each_object():
        # Let's get rid of dropped norent items.
        if (has_flag(j, ExtraFlag.NORENT) and j.worn_by is None and j.carried_by is None
                and auction_obj(g) is not j and obj_get_vnum(g, j) != obj_vnum(7200)):  # fmt: skip
            diff = game_now(g) - j.lload
            if diff > 240 and j.lload > 0:
                mud_log(
                    "No rent object ({}) extracted from room ({:d})",
                    j.short_description,
                    raw_or_none(j.in_room),
                )
                j.extract()
                continue

        if j.type_flag == ITEM_HATCH:
            vehicle = find_vehicle_by_vnum(g, obj_vnum(j.value[VAL_HATCH_DEST]))
            if vehicle is not None:
                j.value[(3)] = raw_or_none(vehicle.in_room)

        if j.is_corpse() and _corpse(g, j):
            continue

        if obj_get_vnum(g, j) == obj_vnum(65) and j.healcharge < 20 and j.sitting is None:
            j.healcharge = j.healcharge + rand_number(g, 0, 1)
        if j.type_flag == ITEM_PORTAL:
            if _burns_out(g, j, "A glowing portal fades from existence.", "A glowing portal fades from existence."):
                continue
        elif obj_get_vnum(g, j) == obj_vnum(1306):
            if _burns_out(
                g, j, "The $p@n settles to the ground and goes out.", "A $p@n settles to the ground and goes out."
            ):
                continue
        elif has_flag(j, ExtraFlag.ICE):
            if _ice(g, j):
                continue
        # If the timer is set, count it down and at 0, try the trigger
        elif j.timer > 0:
            j.timer = j.timer - 1
            if not j.timer:
                timer_otrigger(g, j)  # it can purge anything: the loop passes over whatever goes


def point_update(g: GameWorld) -> None:
    _point_update_characters(g)
    _point_update_objects(g)
