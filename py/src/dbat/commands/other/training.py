"""Training, exercises and growth, as libs/dbat/src/commands/other/training.cpp (split from act.other.c): train,
potential, situp, pushup and meditate. (bring_to_cap is in dbat.systems.races; base_update, the heartbeat's player
upkeep, comes with the rest of the heartbeat, P6.)"""

# ruff: noqa: E501, SIM102 - made from the C++ one for one



from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.act_movement import carry_drop
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import acmd, ported
from dbat.commands.misc.techniques import ash_burn
from dbat.commands.other.scouter import check_eq
from dbat.consts import (
    ADMLVL_GOD,
    BONUS_AGILE,
    BONUS_BRAWNY,
    BONUS_CLUMSY,
    BONUS_DULL,
    BONUS_FOOLISH,
    BONUS_FRAIL,
    BONUS_GMEMORY,
    BONUS_HARDWORKER,
    BONUS_LONER,
    BONUS_QUICK,
    BONUS_SAGE,
    BONUS_SCHOLARLY,
    BONUS_SLACKER,
    BONUS_SLOW,
    BONUS_STURDY,
    BONUS_WIMP,
    LOG_NRM,
    POS_SITTING,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    PULSE_5SEC,
    PULSE_6SEC,
    PULSE_7SEC,
    SKILL_POTENTIAL,
    SKILL_SELFD,
    SKILL_TELEPATHY,
    act_to,
    aff_flag,
    find_flag,
    player_flag,
    room_flag,
)
from dbat.db.etc.time_file import save_mud_time
from dbat.db.etc.toplist import topWrite
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_admlevel,
    char_get_aff_abils_intel,
    char_get_backstabcool,
    char_get_bank_gold,
    char_get_blocks,
    char_get_bonuses,
    char_get_boosts,
    char_get_carry_weight,
    char_get_combo,
    char_get_con_cooldown,
    char_get_con_sdcooldown,
    char_get_defender,
    char_get_defending,
    char_get_drag,
    char_get_exp,
    char_get_fighting,
    char_get_gold,
    char_get_gooptime,
    char_get_in_room,
    char_get_linker,
    char_get_majinize,
    char_get_master,
    char_get_mindlink,
    char_get_overf,
    char_get_ping,
    char_get_position,
    char_get_practice_points,
    char_get_real_abils_cha,
    char_get_real_abils_con,
    char_get_real_abils_dex,
    char_get_real_abils_intel,
    char_get_real_abils_str,
    char_get_real_abils_wis,
    char_get_relax_count,
    char_get_sits,
    char_get_skill_slots,
    char_get_spam,
    char_get_weight,
    char_set_absorbby,
    char_set_absorbing,
    char_set_backstabcool,
    char_set_bank_gold,
    char_set_blocked,
    char_set_blocks,
    char_set_boosts,
    char_set_combhits,
    char_set_combo,
    char_set_con_cooldown,
    char_set_con_sdcooldown,
    char_set_defender,
    char_set_defending,
    char_set_exp,
    char_set_gold,
    char_set_gooptime,
    char_set_lastint,
    char_set_linker,
    char_set_mindlink,
    char_set_overf,
    char_set_ping,
    char_set_practice_points,
    char_set_real_abils_cha,
    char_set_real_abils_con,
    char_set_real_abils_dex,
    char_set_real_abils_intel,
    char_set_real_abils_str,
    char_set_real_abils_wis,
    char_set_sits,
    char_set_skill_slots,
    char_set_spam,
    char_set_wait,
    getBaseKI,
    getBasePL,
    getBaseST,
    obj_get_in_room,
    obj_get_sitting,
    obj_get_weight,
    obj_set_sitting,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_aff_set,
    char_get_bank_interest,
    char_get_carrying,
    char_get_class,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_in_arena,
    char_is_android,
    char_is_arlian,
    char_is_bardock,
    char_is_bio,
    char_is_demon,
    char_is_halfbreed,
    char_is_human,
    char_is_kanassan,
    char_is_majin,
    char_is_namek,
    char_is_npc,
    char_is_piccolo,
    char_is_saiyan,
    char_is_truffle,
    char_moon_ok,
    char_plr_flagged,
    char_plr_set,
    char_sensei_name,
    decCurKI,
    decCurLFPercent,
    decCurST,
    demon_refill_lf,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    getCurCarriedWeight,
    getCurKI,
    getCurKIPercent,
    getCurLF,
    getCurPL,
    getCurST,
    getCurSTPercent,
    getEffMaxPL,
    getMaxCarryWeight,
    getMaxKI,
    getMaxLF,
    getMaxPLTrans,
    getMaxST,
    improve_skill,
    incCurHealth,
    incCurKI,
    incCurLF,
    incCurST,
    is_soft_cap,
    isFullKI,
    isFullST,
    know_skill,
    limb_ok,
    restoreHealth,
    reveal_hiding,
    send_to_char,
    sensei_location_id,
    setCurHealthPercent,
    setCurKIPercent,
    setCurSTPercent,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import (
    room_contents_slot,
    room_flagged,
    room_get_geffect,
    room_get_gravity,
    room_set_geffect,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data, id_list, obj_vnum, player_special_data, room_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.fight import group_bonus, set_fighting
from dbat.systems.search import get_obj_in_list_vis, search_target
from dbat.systems.weather import oozaru_transform
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, int32, int64, nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, str_eq_nocase
from dbat.vnum import opt_ge, opt_le

__all__ = ["base_update", "do_meditate", "do_potential", "do_pushup", "do_situp", "do_train"]


@dataclass(frozen=True, slots=True)
class _trained_stat:
    """The stats one can train, in the order the status shows them"""

    word: str  # what's typed
    name: str
    label: str  # in the status
    get: Callable[[char_data], int]
    set: Callable[[char_data, int], None]
    progress: Callable[[player_special_data], int]
    set_progress: Callable[[player_special_data, int], None]
    bonus_trait: int
    nega_trait: int
    uses_ki: bool  # rather than stamina
    drills: tuple[tuple[str, str], tuple[str, str], tuple[str, str]]  # what one does, to themselves and to the room


def _set_trainstr(p: player_special_data, v: int) -> None:
    p.trainstr = int32(v)


def _set_trainspd(p: player_special_data, v: int) -> None:
    p.trainspd = int32(v)


def _set_traincon(p: player_special_data, v: int) -> None:
    p.traincon = int32(v)


def _set_trainint(p: player_special_data, v: int) -> None:
    p.trainint = int32(v)


def _set_trainwis(p: player_special_data, v: int) -> None:
    p.trainwis = int32(v)


def _set_trainagl(p: player_special_data, v: int) -> None:
    p.trainagl = int32(v)


_STATS = (
    _trained_stat("str", "strength", "Strength Progress    ", char_get_real_abils_str, char_set_real_abils_str, lambda p: p.trainstr, _set_trainstr, BONUS_BRAWNY, BONUS_WIMP, False,
                  (("@WYou throw a flurry of punches into the air at an invisible opponent.@n", "@W$n throws a flurry of punches into the air.@n"),
                   ("@WYou leap into the air and throw a wild kick at an invisible opponent@n", "@W$n leaps into the air and throws a wild kick at nothing.@n"),
                   ("@WYou leap high into the air and unleash a flurry of punches and kicks at an invisible opponent@n", "@W$n leaps high into the air and unleashes a flurry of punches and kicks at nothing.@n"))),
    _trained_stat("spd", "speed", "Speed Progress       ", char_get_real_abils_cha, char_set_real_abils_cha, lambda p: p.trainspd, _set_trainspd, BONUS_QUICK, BONUS_SLOW, False,
                  (("@WYou dash quickly around the surrounding area as fast as you can!@n", "@W$n dashes quickly around the surrounding area as fast as $e can!@n"),
                   ("@WYou dodge to the side as fast as you can!@n", "@W$n dodges to the side as fast as $e can!@n"),
                   ("@WYou dash backwards as fast as you can!@n", "@W$n dashes backwards as fast as $e can!@n"))),
    _trained_stat("con", "constitution", "Constitution Progress", char_get_real_abils_con, char_set_real_abils_con, lambda p: p.traincon, _set_traincon, BONUS_STURDY, BONUS_FRAIL, False,
                  (("@WYou leap into the air and then slam into the ground with your feet outstretched!@n", "@W$n leaps into the air and then slams into the ground with $s feet outstretched!?@n"),
                   ("@WYou leap into the air and then slam into the ground with your fists!@n", "@W$n leaps into the air and then slams into the ground with $s fists!?@n"),
                   ("@WYou leap into the air and then slam into the ground with your body!@n", "@W$n leaps into the air and then slams into the ground with $s body!?@n"))),
    _trained_stat("int", "intelligence", "Intelligence Progress", char_get_real_abils_intel, char_set_real_abils_intel, lambda p: p.trainint, _set_trainint, BONUS_SCHOLARLY, BONUS_DULL, True,
                  (("@WConcentrating you fly high into the air as fast as you can before settling slowly back to the ground.@n", "@W$n flies high into the air as fast as $e can before settling slowly back to the ground.@n"),
                   ("@WYou focus your ki at your outstretched hand and send a mild shockwave in that direction!@n", "@W$n focuses $s ki at $s outstretched hand and sends a mild shockwave in that direction!@n"),
                   ("@WYou concentrate on your ki and force torrents of it to rush out from your body randomly!@n", "@W$n seems to concentrate before torrents of ki randomly blasts out from $s body!@n"))),
    _trained_stat("wis", "wisdom", "Wisdom Progress      ", char_get_real_abils_wis, char_set_real_abils_wis, lambda p: p.trainwis, _set_trainwis, BONUS_SAGE, BONUS_FOOLISH, True,
                  (("@WYou close your eyes and wage a mental battle against an imaginary opponent.@n", "@W$n closes $s eyes for a moment and an expression of intensity forms on it.@n"),
                   ("@WYou look around and contemplate battle tactics for an imaginary scenario.@n", "@W$n looks around and appears to be imagining things that aren't there.@n"),
                   ("@WYou invent a battle plan for a battle that doesn't exist!@n", "@W$n seems to have thought of something.@n"))),
    _trained_stat("agl", "agility", "Agility Progress     ", char_get_real_abils_dex, char_set_real_abils_dex, lambda p: p.trainagl, _set_trainagl, BONUS_AGILE, BONUS_CLUMSY, False,
                  (("@WYou do a series of backflips through the air, landing gracefully on one foot a moment later.@n", "@W$n does a series of backflips through the air, landing gracefully on one foot a moment later.@n"),
                   ("@WYou flip forward and launch off your hands into the air. You land gracefully on one foot a moment later.@n", "@W$n flips forward and launches off $s hands into the air. Then $e lands gracefully on one foot a moment later.@n"),
                   ("@WYou flip to the side off one hand and then land on your feet.@n", "@W$n flips to the side off one hand and then lands on $s feet.@n"))),
)  # fmt: skip

# Some races need more (or less) training for some stats: shares of the usual, in _STATS' order
_RACE_SHARES: tuple[tuple[Callable[[char_data], bool], tuple[float, ...]], ...] = (
    (char_is_human, (1, 1, 1, 0.75, 0.75, 1)),
    (char_is_kanassan, (1, 1, 1, 0.4, 0.4, 0.4)),
    (char_is_halfbreed, (0.75, 1, 1, 0.75, 1, 1)),
    (char_is_truffle, (1.5, 1, 1.5, 1, 1, 1)),
)


def _training_needed(ch: char_data, stat: int) -> int:
    """The training a stat takes to go up by one"""
    needed = 5000 + 500 * _STATS[stat].get(ch)
    share = next((shares[stat] for is_race, shares in _RACE_SHARES if is_race(ch)), None)
    if share is not None:
        needed = int(needed * share)
    return needed


def _training_status(g: GameWorld, ch: char_data, weight: int) -> None:
    specials = nn(ch.player_specials)
    send_to_char(g, ch, "@D-------------[ @GTraining Status @D]-------------@n\r\n")
    for i, s in enumerate(_STATS):
        send_to_char(
            g,
            ch,
            "  @m{}@D: @R{:>6}/{:>6}@n\r\n",
            s.label,
            add_commas(s.progress(specials)),
            "@rCAPPED" if s.get(ch) >= 80 else add_commas(_training_needed(ch, i)),
        )
    send_to_char(g, ch, "@D  -----------------------------------------  @n\r\n")
    send_to_char(g, ch, "  @CCurrent Weight Held  @D: @c{}@n\r\n", add_commas(weight))
    send_to_char(g, ch, "@D---------------------------------------------@n\r\n")
    send_to_char(g, ch, "Syntax: train (str | spd | agl | wis | int | con)\r\n")


# How much more a sensei makes of training, by the student's level: the first row they reach
_SENSEI_MULTS = ((100, 15000), (80, 1500), (40, 600), (20, 300), (10, 150))

# How hard the training is (its weight against the trainee's power level), from the easiest that counts
_GAINS = (
    (5, "slight improvement.", PULSE_3SEC),
    (10, "some improvement.", PULSE_3SEC),
    (25, "good improvement.", PULSE_3SEC),
    (50, "great improvement!", PULSE_5SEC),
    (100, "awesome improvement!", PULSE_5SEC),
)


def _training_difficulty(g: GameWorld, ch: char_data, total: int) -> int:
    """0 for too easy to count, or 1 + the row of _GAINS"""
    pl = getEffMaxPL(g, ch)
    return sum(1 for t in (cdiv(pl, 8), cdiv(pl, 4), cdiv(pl, 2), pl, pl * 2) if total > t)


def _stat_cap(ch: char_data) -> int:
    """The stat cap for a level"""
    level = char_get_level(ch)
    return 80 if level >= 61 else 60 if level > 40 else 40 if level > 20 else 20


def _in_rooms(ch: char_data, lo: int, hi: int) -> bool:
    room = char_get_in_room(ch)
    return opt_ge(room, room_vnum(lo)) and opt_le(room, room_vnum(hi))


@ported("do_train")
def do_train(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    if char_get_carry_weight(ch) > getMaxCarryWeight(g, ch):
        send_to_char(g, ch, "You are weighted down too much!\r\n")
        return

    arg, _ = take_arg(argument)
    weight = getCurCarriedWeight(ch)

    if not arg:
        _training_status(g, ch, weight)
        return

    # Figure up the weight bonus
    gravity = room_get_gravity(g, char_get_in_room(ch))
    total = weight * (gravity + 1)
    total += (gravity + 1) ^ 2  # quirk: ^ is exclusive or, not a power
    if _in_rooms(ch, 6100, 6135):
        total = int(total + total * 0.15)

    sensei = char_get_in_room(ch) == sensei_location_id(char_get_class(ch))
    if sensei:
        if not (char_get_gold(ch) >= 8 and char_get_practice_points(g, ch) >= 1):
            send_to_char(g, ch, "It costs 8 Zenni and 1 PS to train with your sensei.\r\n")
            return
        total = int(total + total * 0.85)
        mult = next((m for least, m in _SENSEI_MULTS if char_get_level(ch) >= least), None)
        if mult is not None:
            total = int64(total * mult)
        send_to_char(g, ch, "@G{} begins to instruct you in training technique.@n\r\n", char_sensei_name(ch))

    bonus = _training_difficulty(g, ch, total)
    cost = cdiv(total, 25) + cdiv(getMaxST(g, ch), 60) if sensei else cdiv(total, 20) + cdiv(getMaxST(g, ch), 50)
    if char_get_bonuses(ch, BONUS_HARDWORKER):
        cost = int(cost - cost * 0.25)
    if char_get_relax_count(ch) >= 464:
        cost *= 10
    elif char_get_relax_count(ch) >= 232:
        cost *= 5
    elif char_get_relax_count(ch) >= 116:
        cost *= 2

    index = next((i for i, s in enumerate(_STATS) if str_eq_nocase(s.word, arg)), None)
    if index is None:
        send_to_char(g, ch, "Syntax: train (str | spd | agl | wis | int | con)\r\n")
        return
    stat = _STATS[index]

    if stat.get(ch) == 80:
        send_to_char(g, ch, "Your base {} is maxed!\r\n", stat.name)
        return
    if stat.get(ch) >= 70 and char_get_bonuses(ch, stat.nega_trait) > 0:
        send_to_char(g, ch, "You're not able to withstand increasing your {} beyond 70.\r\n", stat.name)
        return
    if stat.get(ch) >= _stat_cap(ch):
        send_to_char(g, ch, "You have reached the stat cap for your level.\r\n")
        return

    if stat.uses_ki:
        if getCurKI(g, ch) < cost:
            send_to_char(g, ch, "You do not have enough ki with the current weight worn and gravity!\r\n")
            return
        plus = int32(cdiv((cdiv(total, 20) + cdiv(getMaxKI(g, ch), 50)) * 100, getMaxKI(g, ch)))
        decCurKI(g, ch, cost, 0)
    else:
        if getCurST(g, ch) < cost:
            send_to_char(g, ch, "You do not have enough stamina with the current weight worn and gravity!\r\n")
            return
        plus = int32(cdiv((cdiv(total, 20) + cdiv(getMaxST(g, ch), 50)) * 100, getMaxST(g, ch)))
        decCurST(g, ch, cost, 0)

    reveal_hiding(g, ch, 0)
    to_char, to_room = stat.drills[rand_number(g, 1, 3) - 1]
    act(g, to_char, True, ch, None, None, act_target(act_to.actor))
    act(g, to_room, True, ch, None, None, act_target(act_to.room))

    plus = int32((plus + 75) * 2)
    if _in_rooms(ch, 19800, 19899):
        plus = int32(plus * 4)
    if room_flagged(g, char_get_in_room(ch), room_flag.hbtc):
        plus = int32(plus * 3)
    if char_get_bonuses(ch, BONUS_HARDWORKER):
        plus = int(plus + plus * 0.25)
    if char_get_bonuses(ch, stat.bonus_trait):
        plus = int(plus + plus * 0.75)
    if char_get_bonuses(ch, BONUS_LONER):
        plus = int(plus + plus * 0.05)
    if sensei:
        plus = int(plus + plus * 0.2)

    specials = nn(ch.player_specials)
    if bonus == 0:
        stat.set_progress(specials, stat.progress(specials) + 1)
        send_to_char(g, ch, "You barely feel any improvement. @D[@G+1@D]@n\r\n")
        char_set_wait(ch, PULSE_3SEC)
    else:
        gain, feel, wait = _GAINS[bonus - 1]
        stat.set_progress(specials, stat.progress(specials) + gain + plus)
        send_to_char(g, ch, "You feel {} @D[@G+{:d}@D]@n\r\n", feel, int32(plus + gain))
        char_set_wait(ch, wait)

    if sensei:
        char_set_gold(ch, char_get_gold(ch) - 8)
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) - 1)

    needed = _training_needed(ch, index)
    if stat.progress(specials) >= needed:
        stat.set_progress(specials, stat.progress(specials) - needed)
        send_to_char(g, ch, "You feel your {} improve!@n\r\n", stat.name)
        stat.set(ch, stat.get(ch) + 1)
        if char_is_piccolo(ch) and char_is_namek(ch) and level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) > 0:
            char_set_exp(ch, int(char_get_exp(ch) + (level_exp(ch, char_get_level(ch) + 1) * 0.25)))
            send_to_char(g, ch, "You gained quite a bit of experience from that!\r\n")
        save_char(g, ch)


@ported("do_potential")
def do_potential(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not know_skill(g, ch, SKILL_POTENTIAL):
        return
    if not arg:
        send_to_char(
            g, ch, "Who's potential do you want to release?\r\nPotential Releases: {:d}\r\n", char_get_boosts(ch)
        )
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "That target isn't here.\r\n")
    if reject(vict, g, ch):
        return
    refusal = ""
    if char_is_npc(vict):
        refusal = "Why would you waste your time releasing their potential?\r\n"
    elif vict is ch:
        refusal = "You can't release your own potential.\r\n"
    elif char_get_boosts(ch) == 0:
        refusal = "You have no potential releases to perform.\r\n"
    elif char_plr_flagged(vict, player_flag.pr):
        refusal = "Their potential has already been released\r\n"
    elif char_is_android(vict):
        refusal = "They are a machine and have no potential to release.\r\n"
    elif char_get_majinize(vict) > 0:
        refusal = "They are already majinized and have no potential to release.\r\n"
    elif char_is_majin(vict):
        refusal = "They have no potential to release...\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    boost = cdiv(char_get_skill(ch, SKILL_POTENTIAL), 2)
    char_plr_set(vict, player_flag.pr, True)
    gainBasePL(vict, cdiv(getBasePL(vict), 100) * boost, False)
    if char_is_halfbreed(vict):
        gainBaseKI(vict, cdiv(getBaseKI(vict), 100) * boost, False)
        gainBaseST(vict, cdiv(getBaseST(vict), 100) * boost, False)
    reveal_hiding(g, ch, 0)
    act_triple(
        g,
        act_msgs(
            "You place your hand on top of $N's head. After a moment of concentrating you release their hidden potential.",
            "$n places $s hand on top of your head. After a moment you feel a rush of power as your hidden potential is released!",
            "$n places $s hand on $N's head. After a moment a rush of power explodes off of $N's body!",
            True,
        ),
        ch,
        None,
        vict,
    )
    for _ in range(4):  # quirk: four times over
        improve_skill(g, ch, SKILL_POTENTIAL, 0)
    char_set_boosts(ch, char_get_boosts(ch) - 1)


# Situps, pushups and meditation: in gravity, each costs (stamina, or ki to meditate) and gains (stamina, power level
# or ki) more the stronger it is. Situps and pushups count in an int (int32), meditation in an int64_t.

# What the stronger gravities add to the cost
_HEAVY_GRAVITY = {300: 1000000, 400: 2000000, 500: 7500000, 1000: 15000000, 5000: 25000000, 10000: 50000000}


def _exercise_cost(ch: char_data, gravity: int, wrap: Callable[[int], int], weight: int = 0) -> int:
    """What exercising costs in this gravity, with this weight lifted (by the mind), kept to wrap's width."""
    cost = 1
    if not char_is_bardock(ch) or gravity != 10:
        cost = wrap(cost + gravity * ((gravity * 2) + char_get_level(ch)))
    else:
        cost = wrap(cost + gravity * char_get_level(ch))
    cost = wrap(cost + weight * cdiv(gravity + 1, 5))
    cost = wrap(cost + _HEAVY_GRAVITY.get(gravity, 0))
    if cost < weight:
        cost = wrap(weight)

    if cost in (1, 0):
        cost = 25
    if char_get_bonuses(ch, BONUS_HARDWORKER) > 0:
        cost = int(cost - cost * 0.25)
    elif char_get_bonuses(ch, BONUS_SLACKER) > 0:
        cost = int(cost + cost * 0.25)

    if char_get_relax_count(ch) >= 464:
        cost = wrap(cost * 50)
    elif char_get_relax_count(ch) >= 232:
        cost = wrap(cost * 15)
    elif char_get_relax_count(ch) >= 116:
        cost = wrap(cost * 4)
    return cost


@dataclass(frozen=True, slots=True)
class _gravity_tier:
    """The gravities one gains in, with what the body (situps and pushups) and the mind gain there, and how the body
    feels it. Any other gains nothing."""

    gravity: int
    body_lo: int
    body_hi: int
    mind_lo: int
    mind_hi: int
    to_char: str  # after "You do a situp"
    to_room: str  # and "$n does a situp"


_GRAVITIES = {
    t.gravity: t
    for t in (
        _gravity_tier(0, 1, 1, 1, 1, ".", "."),
        _gravity_tier(10, 3, 7, 2, 4, ", feeling the strain of gravity.", ", while sweating."),
        _gravity_tier(20, 8, 14, 5, 10, ", and feel gravity's pull.", ", while sweating."),
        _gravity_tier(30, 14, 20, 10, 15, ", and feel the burn.", ", while sweating."),
        _gravity_tier(40, 20, 35, 15, 20, ", and feel the burn.", ", while sweating."),
        _gravity_tier(50, 40, 60, 40, 60, ", and feel the burn.", ", while sweating."),
        _gravity_tier(100, 180, 250, 180, 250, ", and really strain against the gravity.", ", while sweating."),
        _gravity_tier(200, 400, 600, 400, 600, ", and really strain against the gravity.", ", while sweating."),
        _gravity_tier(300, 800, 1200, 800, 1200, ", and really strain against the gravity.", ", while sweating."),
        _gravity_tier(400, 2000, 3000, 2000, 3000, ", and really strain against the gravity.", ", while sweating."),
        _gravity_tier(500, 4000, 6000, 4000, 6000, ", and really strain against the gravity.", ", while sweating."),
        _gravity_tier(
            1000, 9000, 10000, 9000, 10000, ", and it was a really hard one to finish.", ", while sweating profusely."
        ),
        _gravity_tier(
            5000, 15000, 20000, 15000, 20000, ", and it was a really hard one to finish.", ", while sweating profusely."
        ),
        _gravity_tier(
            10000,
            25000,
            30000,
            25000,
            30000,
            ", and it was a really hard one to finish.",
            ", while sweating profusely.",
        ),
    )
}


def _roll(g: GameWorld, lo: int, hi: int) -> int:
    return lo if lo == hi else rand_number(g, lo, hi)


def _body_workout(g: GameWorld, ch: char_data, gravity: int, what: str) -> int:
    """A situp or a pushup (what), shown off: what it gains before the rest is reckoned"""
    tier = _GRAVITIES.get(gravity)
    if tier is None:
        return 0
    bonus = _roll(g, tier.body_lo, tier.body_hi)
    act(g, str_format("@gYou do a {}{}@n", what, tier.to_char), True, ch, None, None, act_target(act_to.actor))
    act(g, str_format("@g$n does a {}{}@n", what, tier.to_room), True, ch, None, None, act_target(act_to.room))
    return bonus


# How the cost measures up against the exerciser's most: the first row it fits, or else just right.
# (share of the most, at least it (or less than it), multiply by (or, if negative, divide), how, ellipsis)
_CHALLENGES = (
    (2, True, 10, "a great challenge for you!", False),
    (4, True, 8, "an awesome challenge for you!", False),
    (10, True, 6, "a good challenge for you!", False),
    (1000, False, -8, "so easy to you, you could do it in your sleep", True),
    (100, False, -5, "the opposite of a challenge for you", True),
    (50, False, -4, "definitely not a challenge for you", True),
    (30, False, -3, "barely a challenge for you", True),
    (20, False, -2, "hardly a challenge for you", True),
)


def _challenge(
    g: GameWorld, ch: char_data, bonus: int, cost: int, most: int, what: str, ellipsis: str, wrap: Callable[[int], int]
) -> int:
    """bonus, as the challenge makes it. what is "This gravity is" or the like; ellipsis ends the easy ones and the
    just right"""
    row = next((r for r in _CHALLENGES if (cost >= cdiv(most, r[0]) if r[1] else cost < cdiv(most, r[0]))), None)
    if row is None:
        send_to_char(g, ch, "This gravity is just perfect for you{}\r\n", ellipsis)  # quirk: meditating, too
        return wrap(bonus * 4)
    _, _, mult, how, has_ellipsis = row
    send_to_char(g, ch, "{} {}{}\r\n", what, how, ellipsis if has_ellipsis else "")
    return wrap(bonus * mult) if mult > 0 else cdiv(bonus, -mult)


def _place_bonus(g: GameWorld, ch: char_data, bonus: int, workout_least: int, wrap: Callable[[int], int]) -> int:
    """What the place adds: the time chamber, a workout room (better at 19100 to 19199) or 19800 to 19899's magic.
    The least one gains is 1, 15 in the time chamber, and in a workout room 12 or 6 when the bonus is no more than
    workout_least."""
    room = char_get_in_room(ch)
    if room_flagged(g, room, room_flag.hbtc):
        send_to_char(g, ch, "@rThis place feels like it operates on a different time frame, it feels great...@n\r\n")
        bonus = wrap(bonus * 10)
    elif room_flagged(g, room, room_flag.workout):
        bonus = wrap(bonus * (10 if _in_rooms(ch, 19100, 19199) else 5))
    elif _in_rooms(ch, 19800, 19899):
        send_to_char(g, ch, "@rThis place feels like... Magic.@n\r\n")
        bonus = wrap(bonus * 20)
    if bonus <= 0:
        bonus = 15 if room_flagged(g, room, room_flag.hbtc) else 1
    if bonus <= workout_least and room_flagged(g, room, room_flag.workout):
        bonus = 12 if _in_rooms(ch, 19100, 19199) else 6
    return bonus


# How long one exercise takes, by the gravity: the first row it's within, or none past them
_EXERCISE_WAITS = (
    (50, PULSE_2SEC),
    (200, PULSE_3SEC),
    (500, PULSE_4SEC),
    (1000, PULSE_5SEC),
    (5000, PULSE_6SEC),
    (10000, PULSE_7SEC),
)


def _exercise_wait(ch: char_data, gravity: int) -> None:
    wait = next((w for most, w in _EXERCISE_WAITS if gravity <= most), None)
    if wait is not None:
        char_set_wait(ch, wait)


def _gains_nothing(ch: char_data) -> bool:
    """The races that exercise for nothing"""
    return char_is_android(ch) or char_is_bio(ch) or char_is_majin(ch) or char_is_arlian(ch)


def _fit_to_exercise(g: GameWorld, ch: char_data, cost: int, limb: int, what: str) -> bool:
    """The checks between paying and exercising, for situps and pushups; False if one fails"""
    if _gains_nothing(ch):
        send_to_char(g, ch, "You will gain nothing from exercising!\r\n")
        return False
    if not limb_ok(g, ch, limb):
        return False
    if getCurST(g, ch) < cost:
        send_to_char(g, ch, "You are too tired!\r\n")
        return False
    if char_plr_flagged(ch, player_flag.spar):
        send_to_char(g, ch, "You shouldn't be sparring if you want to work out, it could be dangerous.\r\n")
        return False
    if char_get_fighting(g, ch):
        send_to_char(g, ch, "You are fighting you moron!\r\n")
        return False
    if char_aff_flagged(ch, aff_flag.flying):
        send_to_char(g, ch, "You can't do {}s in midair!\r\n", what)
        return False
    return True


@ported("do_situp")
def do_situp(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        send_to_char(g, ch, "You are a mob fool!\r\n")
        return
    if room_flagged(g, char_get_in_room(ch), room_flag.hell):
        send_to_char(g, ch, "The fire makes it too hot!\r\n")
        return
    if char_get_drag(g, ch):
        send_to_char(g, ch, "You are dragging someone!\r\n")
        return
    if char_plr_flagged(ch, player_flag.fishing):
        send_to_char(g, ch, "Stop fishing first.\r\n")
        return
    if char_get_carrying(g, ch):
        send_to_char(g, ch, "You are carrying someone!\r\n")
        return

    gravity = room_get_gravity(g, char_get_in_room(ch))
    cost = _exercise_cost(ch, gravity, int32)
    if not _fit_to_exercise(g, ch, cost, 1, "situp"):
        return

    bonus = _body_workout(g, ch, gravity, "situp")
    bonus = _challenge(g, ch, bonus, cost, getMaxST(g, ch), "This gravity is", "...", int32)
    if is_soft_cap(ch, 2, 1.0):
        bonus = 0
    bonus = _place_bonus(g, ch, bonus, 0, int32)  # quirk: 0, so a workout room never lifts the least
    bonus += cdiv(char_get_level(ch), 20)
    if char_is_namek(ch):
        bonus -= cdiv(bonus, 4)
    if char_get_bonuses(ch, BONUS_HARDWORKER):
        bonus = int(bonus + bonus * 0.5)
    if char_get_bonuses(ch, BONUS_LONER):
        bonus = int(bonus + bonus * 0.1)
    send_to_char(g, ch, "You feel slightly more vigorous @D[@G+{}@D]@n.\r\n", add_commas(bonus))
    gainBaseST(ch, bonus, True)
    _exercise_wait(ch, gravity)
    decCurST(g, ch, cost, 0)


@ported("do_pushup")
def do_pushup(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        send_to_char(g, ch, "You are a mob fool!\r\n")
        return
    if char_plr_flagged(ch, player_flag.fishing):
        send_to_char(g, ch, "Stop fishing first.\r\n")
        return
    if char_get_drag(g, ch):
        send_to_char(g, ch, "You are dragging someone!\r\n")
        return
    if char_get_carrying(g, ch):
        send_to_char(g, ch, "You are carrying someone!\r\n")
        return

    gravity = room_get_gravity(g, char_get_in_room(ch))
    cost = _exercise_cost(ch, gravity, int32)
    if not _fit_to_exercise(g, ch, cost, 0, "pushup"):
        return

    bonus = _body_workout(g, ch, gravity, "pushup")
    bonus = _challenge(g, ch, bonus, cost, getMaxPLTrans(g, ch), "This gravity is", "....", int32)
    if is_soft_cap(ch, 0, 1.0):
        bonus = 0
    bonus = _place_bonus(g, ch, bonus, 1, int32)
    bonus += cdiv(char_get_level(ch), 20)
    if char_is_namek(ch):
        bonus -= cdiv(bonus, 4)
    if char_get_bonuses(ch, BONUS_HARDWORKER):
        bonus = int(bonus + bonus * 0.5)
    if char_get_bonuses(ch, BONUS_LONER):
        bonus = int(bonus + bonus * 0.1)
    send_to_char(g, ch, "You feel slightly stronger @D[@G+{}@D]@n.\r\n", add_commas(bonus))
    if char_is_human(ch):
        bonus = int(bonus * 0.8)  # quirk: after they're told
    gainBasePL(ch, bonus, True)
    _exercise_wait(ch, gravity)
    decCurST(g, ch, cost, 0)


def _expand_mind(g: GameWorld, ch: char_data) -> None:
    """meditate expand: another skill slot, for practices"""
    slot_cost = 7000 if char_is_saiyan(ch) else 3500

    if char_get_practice_points(g, ch) < slot_cost:
        send_to_char(
            g, ch, "You do not have enough practice sessions to expand your mind and ability to remember skills.\r\n"
        )
        send_to_char(g, ch, "{} needed.\r\n", add_commas(slot_cost))
    elif (char_get_skill_slots(ch) >= 60 and char_get_bonuses(ch, BONUS_GMEMORY) == 0) or (
        char_get_skill_slots(ch) >= 65 and char_get_bonuses(ch, BONUS_GMEMORY) == 1
    ):
        send_to_char(g, ch, "You can not have any more slots through this process.\r\n")
    else:
        send_to_char(
            g,
            ch,
            "During your meditation you manage to expand your mind and get the feeling you could learn some new skills.\r\n",
        )
        char_set_skill_slots(ch, char_get_skill_slots(ch) + 1)
        char_set_practice_points(g, ch, char_get_practice_points(g, ch) - slot_cost)


def _break_mind_link(g: GameWorld, ch: char_data) -> None:
    """meditate break: pushing out the one mind linked with them"""
    linked = char_get_mindlink(g, ch)

    if linked is None:
        send_to_char(g, ch, "You are not mind linked with anyone.\r\n")
        return
    if char_get_linker(ch):
        send_to_char(g, ch, "This is not how you break YOUR mind link.\r\n")
        return
    if getCurKI(g, ch) < getMaxKI(g, linked) * 0.05:
        send_to_char(g, ch, "You do not have enough ki to manage a break.\r\n")
        return
    if char_get_aff_abils_intel(ch) + rand_number(g, -5, 10) >= char_get_aff_abils_intel(linked) + (
        char_get_skill(linked, SKILL_TELEPATHY) * 0.1
    ):
        act(
            g,
            "@rYou manage to break the mind link between you and @R$N@r!@n",
            False,
            ch,
            None,
            linked,
            act_target(act_to.actor),
        )
        act(g, "$n closes their eyes for a few seconds.", False, ch, None, linked, act_target(act_to.room))
        send_to_char(g, linked, "@rYour mind linked target manages to push you out!@n\r\n")
        if char_get_aff_abils_intel(linked) < axion_dice(g, -10) and not char_aff_flagged(linked, aff_flag.shocked):
            send_to_char(g, linked, "Your mind is shocked by the flood of mental energy that pushed it out!@n\r\n")
            char_aff_set(linked, aff_flag.shocked, False)  # quirk: they aren't, though
        char_set_linker(linked, False)
        char_set_mindlink(linked, None)
        char_set_mindlink(ch, None)
        return
    act(
        g,
        "@rYou struggle to free your mind of @R$N's@r link, but fail!@n",
        False,
        ch,
        None,
        linked,
        act_target(act_to.actor),
    )
    act(
        g,
        "$n closes their eyes for a few seconds, and appears to struggle quite a bit.",
        False,
        ch,
        None,
        linked,
        act_target(act_to.room),
    )
    send_to_char(g, linked, "@rYour mind linked target struggles to free their mind, but fails!@n\r\n")
    decCurKI(g, ch, int(getMaxKI(g, linked) * 0.05), 0)


@ported("do_meditate")
def do_meditate(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_is_npc(ch):
        send_to_char(g, ch, "You are a mob fool!\r\n")
        return
    if room_flagged(g, char_get_in_room(ch), room_flag.hell):
        send_to_char(g, ch, "The fire makes it too hot!\r\n")
        return
    if char_plr_flagged(ch, player_flag.fishing):
        send_to_char(g, ch, "Stop fishing first.\r\n")
        return
    if _gains_nothing(ch):
        send_to_char(g, ch, "You will gain nothing from exercising!\r\n")
        return
    if char_get_carrying(g, ch):
        send_to_char(g, ch, "You are carrying someone!\r\n")
        return
    if char_get_drag(g, ch):
        send_to_char(g, ch, "You are dragging someone!\r\n")
        return
    if char_plr_flagged(ch, player_flag.spar):
        send_to_char(g, ch, "You shouldn't be sparring if you want to work out, it could be dangerous.\r\n")
        return
    if char_get_fighting(g, ch):
        send_to_char(g, ch, "You are fighting you moron!\r\n")
        return
    if char_get_position(ch) != POS_SITTING:
        send_to_char(g, ch, "You need to be sitting to meditate.\r\n")
        return

    syntax = "Syntax: meditate (object)\nSyntax: meditate expand\nSyntax: meditate break\r\n"
    if not arg:
        send_to_char(g, ch, syntax)
        return
    if str_eq_nocase(arg, "expand"):
        _expand_mind(g, ch)
        return
    if str_eq_nocase(arg, "break"):
        _break_mind_link(g, ch)
        return

    obj = get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, char_get_in_room(ch)) or id_list())
    if obj is None:
        send_to_char(g, ch, syntax)
        return
    if obj_get_vnum(g, obj) == obj_vnum(79):
        send_to_char(g, ch, "It's frozen to the surface.\r\n")
        return

    weight = obj_get_weight(obj)
    sitting = obj_get_sitting(g, obj)
    if sitting is not None:
        weight += char_get_weight(sitting)

    gravity = room_get_gravity(g, char_get_in_room(ch))
    cost = _exercise_cost(ch, gravity, int64, weight)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You don't have enough ki!\r\n")
        return

    act(
        g,
        "@cYou close your eyes and concentrate, lifting $p@c with your ki.@n",
        True,
        ch,
        obj,
        None,
        act_target(act_to.actor),
    )
    act(g, "@c$n closes $s eyes and lifts $p@c with $s ki.@n", True, ch, obj, None, act_target(act_to.room))

    tier = _GRAVITIES.get(gravity)
    bonus = _roll(g, tier.mind_lo, tier.mind_hi) if tier is not None else 0
    bonus += cdiv(weight + 1, 500) + 1
    bonus = _challenge(g, ch, bonus, cost, getMaxKI(g, ch), "The object weight and gravity are", "....", int64)
    if is_soft_cap(ch, 1, 1.0):
        bonus = 0
    bonus = _place_bonus(g, ch, bonus, 1, int64)
    if bonus != 1 and char_is_demon(ch) and rand_number(g, 1, 100) >= 80:
        send_to_char(
            g, ch, "Your spirit magnifies the strength of your body! @D[@G+{}@D]@n\r\n", add_commas(cdiv(bonus, 2))
        )
        gainBasePL(ch, cdiv(bonus, 2), False)
    bonus += cdiv(char_get_level(ch), 20)
    if char_is_namek(ch):
        bonus += cdiv(bonus, 2)
    if char_get_bonuses(ch, BONUS_LONER):
        bonus = int(bonus + bonus * 0.1)
    send_to_char(g, ch, "You feel your spirit grow stronger @D[@G+{}@D]@n.\r\n", add_commas(bonus))
    gainBaseKI(ch, bonus, True)
    _exercise_wait(ch, gravity)
    decCurKI(g, ch, cost, 0)


def _absorbing_moved_off(g: GameWorld, ch: char_data) -> None:
    """ch stops absorbing someone who's left the room."""
    target = char_get_absorbing(g, ch)
    if target is not None and char_get_in_room(ch) != char_get_in_room(target):
        send_to_char(g, ch, "You stop absorbing {}!\r\n", char_get_name(target))
        char_set_absorbby(target, None)
        char_set_absorbing(ch, None)


def _stop_absorbing(g: GameWorld, ch: char_data, target: char_data, why: str) -> None:
    """An android stops absorbing target, and the two fight."""
    act(
        g,
        f"@WYou stop absorbing stamina and ki from @c$N as {why}@W!@n",
        True,
        ch,
        None,
        target,
        act_target(act_to.actor),
    )
    act(g, "@C$n@W stops absorbing stamina and ki from you!@n", True, ch, None, target, act_target(act_to.vict))
    act(g, "@C$n@W stops absorbing stamina and ki from @c$N@w!@n", True, ch, None, target, act_target(act_to.notvict))
    absorber = nn(char_get_absorbby(g, target))  # quirk: ch, so neither fights the other (set_fighting ignores it)
    if char_get_fighting(g, ch) is None or char_get_fighting(g, ch) is not target:
        set_fighting(g, ch, absorber)
    if char_get_fighting(g, absorber) is None or char_get_fighting(g, absorber) is not ch:
        set_fighting(g, absorber, ch)
    char_set_absorbby(target, None)
    char_set_absorbing(ch, None)


def _absorbed_gain(g: GameWorld, ch: char_data, leader: char_data, what: str, needs_master: bool) -> int | None:
    """A permanent gain from absorbing, if the roll gives one, with the group leader's bonus."""
    if rand_number(g, 1, 8) < 6:
        return None
    level = char_get_level(ch)
    gain = rand_number(g, cdiv(level, 2), level * 3) + level * 18
    if level > 30:
        gain += rand_number(g, level * 2, level * 4) + level * 50
    if level > 60:
        gain *= 2
    if level > 80:
        gain *= 3
    if level > 90:
        gain *= 4
    send_to_char(g, ch, "@gYou gain +@G{:d}@g permanent {}!@n\r\n", gain, what)
    if (not needs_master or char_get_master(g, ch) is not None) and group_bonus(g, ch, 2) == 7:
        if char_plr_flagged(leader, player_flag.sensem):
            gbonus = int32(int(gain * 0.15))
            gain += gbonus
            send_to_char(
                g, ch, "The leader of your group conveys an extra bonus! @D[@G+{}@D]@n \r\n", add_commas(gbonus)
            )
    return gain


def _absorb(g: GameWorld, ch: char_data) -> None:
    """An android's absorbing: stopping when the target is drained, and the stamina, ki and gains taken."""
    target = char_get_absorbing(g, ch)
    if (
        target is not None
        and getCurST(g, target) < cdiv(getMaxST(g, ch), 15)
        and getCurKI(g, target) < cdiv(getMaxKI(g, ch), 15)
    ):
        _stop_absorbing(g, ch, target, "they don't have enough for you to take")
    target = char_get_absorbing(g, ch)
    if target is None or rand_number(g, 1, 9) < 6:
        return
    if not (getCurST(g, target) > cdiv(getMaxST(g, ch), 15) or getCurKI(g, target) > cdiv(getMaxKI(g, ch), 15)):
        return
    incCurKI(g, ch, int(getMaxKI(g, ch) * 0.08), True)
    incCurST(g, ch, int(getMaxST(g, ch) * 0.08), True)
    decCurKI(g, target, cdiv(getMaxKI(g, ch), 20), 1)
    decCurST(g, target, cdiv(getMaxST(g, ch), 20), 1)
    act(g, "@WYou absorb stamina and ki from @c$N@W!@n", True, ch, None, target, act_target(act_to.actor))
    act(g, "@C$n@W absorbs stamina and ki from you!@n", True, ch, None, target, act_target(act_to.vict))
    send_to_char(g, target, "@wTry 'escape'!@n\r\n")
    act(g, "@C$n@W absorbs stamina and ki from @c$N@w!@n", True, ch, None, target, act_target(act_to.notvict))
    if getCurPL(g, ch) < getEffMaxPL(g, ch):
        incCurHealth(g, ch, int(getMaxKI(g, ch) * 0.04), True)
        send_to_char(g, ch, "@CYou convert a portion of the absorbed energy into refilling your powerlevel.@n\r\n")
    if isFullST(ch) and isFullKI(ch):
        _stop_absorbing(g, ch, target, "you are full")
    sum_ = not is_soft_cap(ch, 0, 1.0)
    mum = not is_soft_cap(ch, 2, 1.0)
    ium = not is_soft_cap(ch, 1, 1.0)
    leader = char_get_master(g, ch) or ch
    if sum_ and (gain := _absorbed_gain(g, ch, leader, "powerlevel", False)) is not None:
        gainBasePL(ch, gain, False)
    if mum and (gain := _absorbed_gain(g, ch, leader, "stamina", False)) is not None:
        gainBaseST(ch, gain, False)
    if ium and (gain := _absorbed_gain(g, ch, leader, "ki", True)) is not None:
        gainBaseKI(ch, gain, False)
    for capped, what, gain_base in (
        (sum_, "powerlevel", gainBasePL),
        (mum, "stamina", gainBaseST),
        (ium, "ki", gainBaseKI),
    ):
        if not capped and rand_number(g, 1, 8) >= 6:
            send_to_char(g, ch, "@gYou gain +@G{:d}@g permanent {}. You may need to level.@n\r\n", 1, what)
            gain_base(ch, 1, False)


def _npc_absorb(g: GameWorld, ch: char_data) -> None:
    """A switched-into NPC's absorbing."""
    _absorbing_moved_off(g, ch)
    drained = char_get_absorbing(g, ch)
    if char_is_android(ch) and drained is not None and rand_number(g, 1, 10) >= 7:
        drain1 = int(getMaxKI(g, ch) * 0.01)
        drain2 = int(getMaxST(g, ch) * 0.01)
        if getCurST(g, drained) - drain2 < 0:
            drain2 = getCurST(g, drained)
        if getCurKI(g, drained) - drain1 < 0:
            drain1 = getCurKI(g, drained)
        incCurST(g, ch, drain2, True)
        incCurKI(g, ch, drain1, True)
        incCurHealth(g, ch, int(drain1 * 0.5), True)
        if isFullKI(ch) and isFullST(ch):
            acmd("do_absorb")(g, ch, "", 0, 0)


# Goop regeneration's messages, by the ticks left: (bio's to ch, bio's to the room, others' to ch, others' to the room)
_GOOP_STAGES: dict[int, tuple[str, str | None, str, str | None]] = {
    60: ("@GConciousness slowly returns to you. You realize quickly that some of your cells have survived. You take control of your regenerative processes and focus on growing a new body!@n", None,
         "@MSlowly you regain conciousness. The various split off chunks of your body begin to likewise stir.@n",
         "@MYou think you notice the chunks of @m$n@M's moving slightly.@n"),
    30: ("@GFrom the collection of cells growing a crude form of your body starts to take shape!@n",
         "@GYou start to notice a large mass of pulsing flesh growing before you!@n",
         "@MYou will the various chunks of your body to return and slowly more and more of them begin to fly into you. Your body begins to grow larger and larger as this process unfolds!@n ",
         "@MThe various chunks of @m$n@M's body start to fly into the largest chunk! As the chunks collide they begin to form a larger and still growing blob of goo!@n"),
    15: ("@GYour body has almost reached its previous form! Only a little more regenerating is needed!@n",
         "@GThe lump of flesh has now grown to the size where the likeness of @g$n@G can be seen of it! It appears that $e is regenerating $s body from what was only a few cells!@n",
         "@MYour body has reached half its previous size as your limbs ooze slowly out into their proper shape!@n",
         "@m$n@M's body has regenerated to half its previous size! Slowly $s limbs ooze out into their proper shape! It won't be long now till $e has fully regenerated!@n"),
}  # fmt: skip


def _goop_regenerated(g: GameWorld, ch: char_data) -> None:
    if char_is_bio(ch):
        restoreHealth(ch, True)
        act(
            g,
            "@GYour body has fully regenerated! You flex your arms and legs outward with a rush of renewed strength!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n@G's body has fully regenerated! Suddenly $e flexes $s arms and legs and a rush of power erupts from off of $s body!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    elif char_is_saiyan(ch):  # Zenkai Boost
        setCurHealthPercent(g, ch, 0.5)
        if getCurKIPercent(g, ch) < 0.25:  # if less than 25%, restore up to 25%
            setCurKIPercent(g, ch, 0.25)
        if getCurSTPercent(g, ch) < 0.25:
            setCurSTPercent(g, ch, 0.25)
        if not char_in_arena(g, ch):
            zenkai_pl = int(getBasePL(ch) * 0.03)
            zenkai_ki = int(getBaseKI(ch) * 0.015)
            zenkai_st = int(getBaseST(ch) * 0.015)
            gainBasePL(ch, zenkai_pl, False)
            gainBaseKI(ch, zenkai_ki, False)
            gainBaseST(ch, zenkai_st, False)
            send_to_char(g, ch, "@D[@YZ@ye@wn@Wk@Ya@yi @YB@yo@wo@Ws@Yt@D] @WYou feel much stronger!\r\n")
            send_to_char(
                g,
                ch,
                "@D[@RPL@Y:@n+{}@D] @D[@CKI@Y:@n+{}@D] @D[@GSTA@Y:@n+{}@D]@n\r\n",
                add_commas(zenkai_pl),
                add_commas(zenkai_ki),
                add_commas(zenkai_st),
            )
        act(
            g,
            "@RYou collapse to the ground, body pushed beyond the typical limits of exhaustion. The passage of time distorts and an indescribable amount of time passes as raw emotions pass through your very being. Your eyes open and focus with a newfound clarity as your unadulterated emotions and feelings revive you for a second wind!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@r$n@R collapses to the ground, seemingly dead. After a brief moment, their eyes flash open with a determined look on their face!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        restoreHealth(ch, True)
        act(
            g,
            "@MYour body has fully regenerated! You scream out in triumph and a short gust of steam erupts from your pores!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@m$n@M's body has fully regenerated! Suddenly $e screams out in gleeful triumph and short gust of steam erupts from $s skin pores!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    char_plr_set(ch, player_flag.goop, False)


def _goop(g: GameWorld, ch: char_data) -> None:
    """Regenerating from goop, a stage every so many ticks (the timer counts down for everyone)."""
    goop = char_plr_flagged(ch, player_flag.goop)
    stage = _GOOP_STAGES.get(char_get_gooptime(ch)) if goop else None
    if stage is not None:
        bio_ch, bio_room, other_ch, other_room = stage
        to_ch, to_room = (bio_ch, bio_room) if char_is_bio(ch) else (other_ch, other_room)
        act(g, to_ch, True, ch, None, None, act_target(act_to.actor))
        if to_room is not None:
            act(g, to_room, True, ch, None, None, act_target(act_to.room))
        char_set_gooptime(ch, char_get_gooptime(ch) - 1)
    elif goop and char_get_gooptime(ch) == 0:
        _goop_regenerated(g, ch)
    else:
        char_set_gooptime(ch, char_get_gooptime(ch) - 1)


_LAVA = ("@RLava spews up violently from the cracks in the ground!@n", "@RThe lava bubbles and gives off tremendous heat!@n",
         "@RNoxious fumes rise from the bubbling lava!@n", "@RSome of the lava cools as it spreads further from the source!@n")  # fmt: skip


def _lava(g: GameWorld, ch: char_data) -> None:
    """Lava in the room spreads, now and then."""
    where = char_get_in_room(ch)
    if room_get_geffect(g, where) < 1 or rand_number(g, 1, 100) < 96:
        return
    if room_get_geffect(g, where) <= 4:
        text = _LAVA[rand_number(g, 1, 4) - 1]
    elif room_get_geffect(g, where) == 5:
        text = "@RLava covers the entire area now!@n"
    else:
        return
    act(g, text, False, ch, None, None, act_target(act_to.room))
    act(g, text, False, ch, None, None, act_target(act_to.actor))
    room_set_geffect(g, where, room_get_geffect(g, where) + 1)


def _player_tick(g: GameWorld, ch: char_data, cash: bool) -> None:
    if rand_number(g, 1, 15) >= 14:
        ash_burn(g, ch)
    forty_lf = int(getMaxLF(g, ch) * 0.4)
    if char_aff_flagged(ch, aff_flag.curse) and getCurLF(g, ch) > forty_lf:
        decCurLFPercent(g, ch, 0.01, 0)
        demon_refill_lf(g, ch, int(getMaxLF(g, ch) * 0.01))
        if getCurLF(g, ch) < forty_lf:
            incCurLF(g, ch, forty_lf - getCurLF(g, ch), True)
    if char_get_backstabcool(ch) > 0:
        char_set_backstabcool(ch, char_get_backstabcool(ch) - 1)
    _goop(g, ch)
    if char_get_con_cooldown(ch) > 0:
        char_set_con_cooldown(ch, char_get_con_cooldown(ch) - 2)
        if char_get_con_cooldown(ch) <= 0:
            char_set_con_cooldown(ch, 0)
            send_to_char(g, ch, "You can concentrate again.\r\n")
    if char_get_con_sdcooldown(ch) > 0:
        char_set_con_sdcooldown(ch, char_get_con_sdcooldown(ch) - 10)
        if char_get_con_sdcooldown(ch) <= 0:
            char_set_con_sdcooldown(ch, 0)
            send_to_char(g, ch, "Your body has recovered from your last selfdestruct.\r\n")
    carrying = char_get_carrying(g, ch)
    if carrying is not None and char_get_in_room(carrying) != char_get_in_room(ch):
        carry_drop(g, ch, 3)
    defender = char_get_defender(g, ch)
    if defender is not None and char_get_in_room(ch) != char_get_in_room(defender):
        char_set_defending(defender, None)
        char_set_defender(ch, None)
    defending = char_get_defending(g, ch)
    if defending is not None and char_get_in_room(ch) != char_get_in_room(defending):
        char_set_defender(defending, None)
        char_set_defending(ch, None)
    if char_plr_flagged(ch, player_flag.transmission):
        char_plr_set(ch, player_flag.transmission, False)
    if char_get_fighting(g, ch) is None and char_aff_flagged(ch, aff_flag.position):
        char_aff_set(ch, aff_flag.position, False)
    chair = char_get_sits(g, ch)
    if chair is not None and char_get_in_room(ch) != obj_get_in_room(chair):
        obj_set_sitting(chair, None)
        char_set_sits(ch, None)
    if char_get_ping(ch) >= 1:
        char_set_ping(ch, char_get_ping(ch) - 1)
        if char_plr_flagged(ch, player_flag.piloting) and char_get_ping(ch) == 0:
            send_to_char(g, ch, "Your radar is ready to calculate the direction of another destination.\r\n")
    if char_get_admlevel(ch) < 1 and g.TOPCOUNTDOWN <= 0 and char_get_level(ch) > 0:
        topWrite(g, ch)
    if char_plr_flagged(ch, player_flag.selfd) and not char_plr_flagged(ch, player_flag.selfd2):
        if rand_number(g, 4, 100) < char_get_skill(ch, SKILL_SELFD):
            send_to_char(g, ch, "You feel you are ready to self destruct!\r\n")
            char_plr_set(ch, player_flag.selfd2, True)
    if char_get_fighting(g, ch) is None and char_get_combo(ch) > -1:
        char_set_combo(ch, -1)
        char_set_combhits(ch, 0)
    if char_moon_ok(g, ch):
        oozaru_transform(g, ch)
    if cash and char_get_bank_gold(ch) > 0:
        inc = char_get_bank_interest(ch)
        char_set_lastint(ch, g.LASTINTEREST)
        char_set_bank_gold(ch, char_get_bank_gold(ch) + inc)
        send_to_char(g, ch, "@cBank Interest@D: @Y{}@n\r\n", add_commas(inc))
    check_eq(g, ch)
    _lava(g, ch)
    _absorbing_moved_off(g, ch)
    if char_is_android(ch):
        _absorb(g, ch)
    vict = char_get_blocks(g, ch)
    if vict is not None and char_get_in_room(vict) != char_get_in_room(ch):
        char_set_blocked(vict, None)
        char_set_blocks(ch, None)
    if char_get_overf(ch):
        mudlog(
            g,
            LOG_NRM,
            ADMLVL_GOD,
            True,
            "OVERFLOW: {} has caused an overflow, check for illegal activity.",
            char_get_name(ch),
        )
        char_set_overf(ch, False)
    if char_get_spam(ch) > 0:
        char_set_spam(ch, 0)


def base_update(g: GameWorld) -> None:
    """The heartbeat's every two seconds: the daily interest and player count, and each player's timers and effects."""
    cash = countch = False
    pcoun = 0
    if g.INTERESTTIME != 0 and game_now(g) >= g.INTERESTTIME and game_now(g) != 0:
        g.INTERESTTIME = game_now(g) + 86400
        g.LASTINTEREST = game_now(g)
        save_mud_time(g, g.time_info)
        cash = countch = True
    if g.TOPCOUNTDOWN > 0:
        g.TOPCOUNTDOWN -= 4

    for d in each_desc(g):
        if not desc_is_playing(d):
            continue
        ch = nn(d.character)
        if char_is_npc(ch):
            _npc_absorb(g, ch)
            continue
        if countch:
            pcoun += 1
        _player_tick(g, ch, cash)

    if countch:
        g.PCOUNT = pcoun
        g.PCOUNTDAY = game_now(g)
    if g.TOPCOUNTDOWN <= 0:
        g.TOPCOUNTDOWN = 60
