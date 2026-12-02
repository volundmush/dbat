"""Training, exercises and growth, as libs/dbat/src/commands/other/training.cpp (split from act.other.c): train,
potential, situp, pushup and meditate. (bring_to_cap is in dbat.systems.races; base_update, the heartbeat's player
upkeep, comes with the rest of the heartbeat, P6.)"""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.act_movement import carry_drop
from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import acmd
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
    POS_STANDING,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    PULSE_5SEC,
    PULSE_6SEC,
    PULSE_7SEC,
    AffFlag,
    FindFlag,
    PlayerFlag,
    RoomFlag,
    act_to,
)
from dbat.db.etc.time_file import save_mud_time
from dbat.db.etc.toplist import topWrite
from dbat.db.players.pfile import save_char
from dbat.entities import Character
from dbat.entities.characters import desc_is_playing
from dbat.entities.field_paths import getter, setter
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import (
    room_contents_slot,
    room_get_geffect,
    room_get_gravity,
    room_of,
    room_set_geffect,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, id_list, obj_vnum, player_special_data, room_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.fight import group_bonus, set_fighting
from dbat.systems.guild import do_teach
from dbat.systems.search import get_obj_in_list_vis, search_target
from dbat.systems.weather import oozaru_transform
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, str_eq_nocase
from dbat.vnum import opt_ge, opt_le

__all__ = ["CmdMeditate", "CmdPotential", "CmdPushup", "CmdSitup", "CmdTrain", "base_update"]


@dataclass(frozen=True, slots=True)
class _trained_stat:
    """The stats one can train, in the order the status shows them"""

    word: str  # what's typed
    name: str
    label: str  # in the status
    get: Callable[[Character], int]
    set: Callable[[Character, int], None]
    progress: Callable[[player_special_data], int]
    set_progress: Callable[[player_special_data, int], None]
    bonus_trait: int
    nega_trait: int
    uses_ki: bool  # rather than stamina
    drills: tuple[tuple[str, str], tuple[str, str], tuple[str, str]]  # what one does, to themselves and to the room


def _set_trainstr(p: player_special_data, v: int) -> None:
    p.trainstr = v


def _set_trainspd(p: player_special_data, v: int) -> None:
    p.trainspd = v


def _set_traincon(p: player_special_data, v: int) -> None:
    p.traincon = v


def _set_trainint(p: player_special_data, v: int) -> None:
    p.trainint = v


def _set_trainwis(p: player_special_data, v: int) -> None:
    p.trainwis = v


def _set_trainagl(p: player_special_data, v: int) -> None:
    p.trainagl = v


_STATS = (
    _trained_stat("str", "strength", "Strength Progress    ", getter("real_abils.str"), setter("real_abils.str"), lambda p: p.trainstr, _set_trainstr, BONUS_BRAWNY, BONUS_WIMP, False,
                  (("@WYou throw a flurry of punches into the air at an invisible opponent.@n", "@W$n throws a flurry of punches into the air.@n"),
                   ("@WYou leap into the air and throw a wild kick at an invisible opponent@n", "@W$n leaps into the air and throws a wild kick at nothing.@n"),
                   ("@WYou leap high into the air and unleash a flurry of punches and kicks at an invisible opponent@n", "@W$n leaps high into the air and unleashes a flurry of punches and kicks at nothing.@n"))),
    _trained_stat("spd", "speed", "Speed Progress       ", getter("real_abils.cha"), setter("real_abils.cha"), lambda p: p.trainspd, _set_trainspd, BONUS_QUICK, BONUS_SLOW, False,
                  (("@WYou dash quickly around the surrounding area as fast as you can!@n", "@W$n dashes quickly around the surrounding area as fast as $e can!@n"),
                   ("@WYou dodge to the side as fast as you can!@n", "@W$n dodges to the side as fast as $e can!@n"),
                   ("@WYou dash backwards as fast as you can!@n", "@W$n dashes backwards as fast as $e can!@n"))),
    _trained_stat("con", "constitution", "Constitution Progress", getter("real_abils.con"), setter("real_abils.con"), lambda p: p.traincon, _set_traincon, BONUS_STURDY, BONUS_FRAIL, False,
                  (("@WYou leap into the air and then slam into the ground with your feet outstretched!@n", "@W$n leaps into the air and then slams into the ground with $s feet outstretched!?@n"),
                   ("@WYou leap into the air and then slam into the ground with your fists!@n", "@W$n leaps into the air and then slams into the ground with $s fists!?@n"),
                   ("@WYou leap into the air and then slam into the ground with your body!@n", "@W$n leaps into the air and then slams into the ground with $s body!?@n"))),
    _trained_stat("int", "intelligence", "Intelligence Progress", getter("real_abils.intel"), setter("real_abils.intel"), lambda p: p.trainint, _set_trainint, BONUS_SCHOLARLY, BONUS_DULL, True,
                  (("@WConcentrating you fly high into the air as fast as you can before settling slowly back to the ground.@n", "@W$n flies high into the air as fast as $e can before settling slowly back to the ground.@n"),
                   ("@WYou focus your ki at your outstretched hand and send a mild shockwave in that direction!@n", "@W$n focuses $s ki at $s outstretched hand and sends a mild shockwave in that direction!@n"),
                   ("@WYou concentrate on your ki and force torrents of it to rush out from your body randomly!@n", "@W$n seems to concentrate before torrents of ki randomly blasts out from $s body!@n"))),
    _trained_stat("wis", "wisdom", "Wisdom Progress      ", getter("real_abils.wis"), setter("real_abils.wis"), lambda p: p.trainwis, _set_trainwis, BONUS_SAGE, BONUS_FOOLISH, True,
                  (("@WYou close your eyes and wage a mental battle against an imaginary opponent.@n", "@W$n closes $s eyes for a moment and an expression of intensity forms on it.@n"),
                   ("@WYou look around and contemplate battle tactics for an imaginary scenario.@n", "@W$n looks around and appears to be imagining things that aren't there.@n"),
                   ("@WYou invent a battle plan for a battle that doesn't exist!@n", "@W$n seems to have thought of something.@n"))),
    _trained_stat("agl", "agility", "Agility Progress     ", getter("real_abils.dex"), setter("real_abils.dex"), lambda p: p.trainagl, _set_trainagl, BONUS_AGILE, BONUS_CLUMSY, False,
                  (("@WYou do a series of backflips through the air, landing gracefully on one foot a moment later.@n", "@W$n does a series of backflips through the air, landing gracefully on one foot a moment later.@n"),
                   ("@WYou flip forward and launch off your hands into the air. You land gracefully on one foot a moment later.@n", "@W$n flips forward and launches off $s hands into the air. Then $e lands gracefully on one foot a moment later.@n"),
                   ("@WYou flip to the side off one hand and then land on your feet.@n", "@W$n flips to the side off one hand and then lands on $s feet.@n"))),
)  # fmt: skip

# Some races need more (or less) training for some stats: shares of the usual, in _STATS' order
_RACE_SHARES: tuple[tuple[Callable[[Character], bool], tuple[float, ...]], ...] = (
    (Race.HUMAN.matches, (1, 1, 1, 0.75, 0.75, 1)),
    (Race.KANASSAN.matches, (1, 1, 1, 0.4, 0.4, 0.4)),
    (Race.HALFBREED.matches, (0.75, 1, 1, 0.75, 1, 1)),
    (Race.TRUFFLE.matches, (1.5, 1, 1.5, 1, 1, 1)),
)


def _training_needed(ch: Character, stat: int) -> int:
    """The training a stat takes to go up by one"""
    needed = 5000 + 500 * _STATS[stat].get(ch)
    share = next((shares[stat] for is_race, shares in _RACE_SHARES if is_race(ch)), None)
    if share is not None:
        needed = int(needed * share)
    return needed


def _training_status(g: GameWorld, ch: Character, weight: int) -> None:
    specials = nn(ch.player_specials)
    ch.send("@D-------------[ @GTraining Status @D]-------------@n\r\n")
    for i, s in enumerate(_STATS):
        ch.send(
            "  @m{}@D: @R{:>6}/{:>6}@n\r\n",
            s.label,
            add_commas(s.progress(specials)),
            "@rCAPPED" if s.get(ch) >= 80 else add_commas(_training_needed(ch, i)),
        )
    ch.send("@D  -----------------------------------------  @n\r\n")
    ch.send("  @CCurrent Weight Held  @D: @c{}@n\r\n", add_commas(weight))
    ch.send("@D---------------------------------------------@n\r\n")
    ch.send("Syntax: train (str | spd | agl | wis | int | con)\r\n")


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


def _training_difficulty(g: GameWorld, ch: Character, total: int) -> int:
    """0 for too easy to count, or 1 + the row of _GAINS"""
    pl = ch.effective_maximum_power_level()
    return sum(1 for t in (pl // 8, pl // 4, pl // 2, pl, pl * 2) if total > t)


def _stat_cap(ch: Character) -> int:
    """The stat cap for a level"""
    level = ch.total_level()
    return 80 if level >= 61 else 60 if level > 40 else 40 if level > 20 else 20


def _in_rooms(ch: Character, lo: int, hi: int) -> bool:
    room = ch.in_room
    return opt_ge(room, room_vnum(lo)) and opt_le(room, room_vnum(hi))


class CmdTrain(Command):
    names = ("train",)
    priority = 10
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return

        if ch.carry_weight > ch.maximum_carry_weight():
            ch.send("You are weighted down too much!\r\n")
            return

        arg, _ = take_arg(argument)
        weight = ch.carried_weight()

        if not arg:
            _training_status(g, ch, weight)
            return

        # Figure up the weight bonus
        gravity = room_get_gravity(g, ch.in_room)
        total = weight * (gravity + 1)
        total += (gravity + 1) ^ 2  # quirk: ^ is exclusive or, not a power
        if _in_rooms(ch, 6100, 6135):
            total = int(total + total * 0.15)

        sensei = ch.in_room == ch.sensei.location_id()
        if sensei:
            if not (ch.gold >= 8 and ch.practice_points >= 1):
                ch.send("It costs 8 Zenni and 1 PS to train with your sensei.\r\n")
                return
            total = int(total + total * 0.85)
            mult = next((m for least, m in _SENSEI_MULTS if ch.total_level() >= least), None)
            if mult is not None:
                total = total * mult
            ch.send("@G{} begins to instruct you in training technique.@n\r\n", ch.sensei_name())

        bonus = _training_difficulty(g, ch, total)
        cost = total // 25 + ch.maximum_stamina() // 60 if sensei else total // 20 + ch.maximum_stamina() // 50
        if ch.bonuses[BONUS_HARDWORKER]:
            cost = int(cost - cost * 0.25)
        if ch.relax_count >= 464:
            cost *= 10
        elif ch.relax_count >= 232:
            cost *= 5
        elif ch.relax_count >= 116:
            cost *= 2

        index = next((i for i, s in enumerate(_STATS) if str_eq_nocase(s.word, arg)), None)
        if index is None:
            ch.send("Syntax: train (str | spd | agl | wis | int | con)\r\n")
            return
        stat = _STATS[index]

        if stat.get(ch) == 80:
            ch.send("Your base {} is maxed!\r\n", stat.name)
            return
        if stat.get(ch) >= 70 and ch.bonuses[stat.nega_trait] > 0:
            ch.send("You're not able to withstand increasing your {} beyond 70.\r\n", stat.name)
            return
        if stat.get(ch) >= _stat_cap(ch):
            ch.send("You have reached the stat cap for your level.\r\n")
            return

        if stat.uses_ki:
            if ch.current_ki() < cost:
                ch.send("You do not have enough ki with the current weight worn and gravity!\r\n")
                return
            plus = (total // 20 + ch.maximum_ki() // 50) * 100 // ch.maximum_ki()
            ch.lose_ki(cost, 0)
        else:
            if ch.current_stamina() < cost:
                ch.send("You do not have enough stamina with the current weight worn and gravity!\r\n")
                return
            plus = (total // 20 + ch.maximum_stamina() // 50) * 100 // ch.maximum_stamina()
            ch.lose_stamina(cost, 0)

        ch.reveal_hiding(0)
        to_char, to_room = stat.drills[rand_number(g, 1, 3) - 1]
        act(g, to_char, True, ch, None, None, act_target(act_to.actor))
        act(g, to_room, True, ch, None, None, act_target(act_to.room))

        plus = (plus + 75) * 2
        if _in_rooms(ch, 19800, 19899):
            plus = plus * 4
        if has_flag(room_of(g, ch.in_room), RoomFlag.HBTC):
            plus = plus * 3
        if ch.bonuses[BONUS_HARDWORKER]:
            plus = int(plus + plus * 0.25)
        if ch.bonuses[stat.bonus_trait]:
            plus = int(plus + plus * 0.75)
        if ch.bonuses[BONUS_LONER]:
            plus = int(plus + plus * 0.05)
        if sensei:
            plus = int(plus + plus * 0.2)

        specials = nn(ch.player_specials)
        if bonus == 0:
            stat.set_progress(specials, stat.progress(specials) + 1)
            ch.send("You barely feel any improvement. @D[@G+1@D]@n\r\n")
            ch.wait = PULSE_3SEC
        else:
            gain, feel, wait = _GAINS[bonus - 1]
            stat.set_progress(specials, stat.progress(specials) + gain + plus)
            ch.send("You feel {} @D[@G+{:d}@D]@n\r\n", feel, plus + gain)
            ch.wait = wait

        if sensei:
            ch.gold = ch.gold - 8
            ch.practice_points = ch.practice_points - 1

        needed = _training_needed(ch, index)
        if stat.progress(specials) >= needed:
            stat.set_progress(specials, stat.progress(specials) - needed)
            ch.send("You feel your {} improve!@n\r\n", stat.name)
            stat.set(ch, stat.get(ch) + 1)
            if (
                ch.sensei is Sensei.PICCOLO
                and ch.race is Race.NAMEK
                and level_exp(ch, ch.total_level() + 1) - ch.exp > 0
            ):
                ch.exp = int(ch.exp + (level_exp(ch, ch.total_level() + 1) * 0.25))
                ch.send("You gained quite a bit of experience from that!\r\n")
            save_char(g, ch)


class CmdPotential(Command):
    names = (Name("potential", "poten"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.knows_skill(Skill.POTENTIAL_RELEASE):
            return
        if not arg:
            ch.send("Who's potential do you want to release?\r\nPotential Releases: {:d}\r\n", ch.boosts)
            return
        vict = find_char(g, ch, search_target(arg), FindFlag.CHAR_ROOM, "That target isn't here.\r\n")
        if reject(vict, g, ch):
            return
        refusal = ""
        if vict.is_npc():
            refusal = "Why would you waste your time releasing their potential?\r\n"
        elif vict is ch:
            refusal = "You can't release your own potential.\r\n"
        elif ch.boosts == 0:
            refusal = "You have no potential releases to perform.\r\n"
        elif has_flag(vict, PlayerFlag.PR):
            refusal = "Their potential has already been released\r\n"
        elif vict.race is Race.ANDROID:
            refusal = "They are a machine and have no potential to release.\r\n"
        elif vict.majinize > 0:
            refusal = "They are already majinized and have no potential to release.\r\n"
        elif vict.race is Race.MAJIN:
            refusal = "They have no potential to release...\r\n"
        if refusal:
            ch.send(refusal)
            return
        boost = ch.skill(Skill.POTENTIAL_RELEASE) // 2
        set_flag(vict, PlayerFlag.PR, True)
        vict.gain_base_power_level(vict.basepl // 100 * boost, False)
        if vict.race is Race.HALFBREED:
            vict.gain_base_ki(vict.baseki // 100 * boost, False)
            vict.gain_base_stamina(vict.basest // 100 * boost, False)
        ch.reveal_hiding(0)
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
            ch.improve_skill(Skill.POTENTIAL_RELEASE, 0)
        ch.boosts = ch.boosts - 1


# Situps, pushups and meditation: in gravity, each costs (stamina, or ki to meditate) and gains (stamina, power level
# or ki) more the stronger it is.

# What the stronger gravities add to the cost
_HEAVY_GRAVITY = {300: 1000000, 400: 2000000, 500: 7500000, 1000: 15000000, 5000: 25000000, 10000: 50000000}


def _exercise_cost(ch: Character, gravity: int, weight: int = 0) -> int:
    """What exercising costs in this gravity, with this weight lifted (by the mind)."""
    cost = 1
    if ch.sensei is not Sensei.BARDOCK or gravity != 10:
        cost = cost + gravity * ((gravity * 2) + ch.total_level())
    else:
        cost = cost + gravity * ch.total_level()
    cost = cost + weight * ((gravity + 1) // 5)
    cost = cost + _HEAVY_GRAVITY.get(gravity, 0)
    if cost < weight:
        cost = weight

    if cost in (1, 0):
        cost = 25
    if ch.bonuses[BONUS_HARDWORKER] > 0:
        cost = int(cost - cost * 0.25)
    elif ch.bonuses[BONUS_SLACKER] > 0:
        cost = int(cost + cost * 0.25)

    if ch.relax_count >= 464:
        cost = cost * 50
    elif ch.relax_count >= 232:
        cost = cost * 15
    elif ch.relax_count >= 116:
        cost = cost * 4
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


def _body_workout(g: GameWorld, ch: Character, gravity: int, what: str) -> int:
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


def _challenge(g: GameWorld, ch: Character, bonus: int, cost: int, most: int, what: str, ellipsis: str) -> int:
    """bonus, as the challenge makes it. what is "This gravity is" or the like; ellipsis ends the easy ones and the
    just right"""
    row = next((r for r in _CHALLENGES if (cost >= most // r[0] if r[1] else cost < most // r[0])), None)
    if row is None:
        ch.send("This gravity is just perfect for you{}\r\n", ellipsis)  # quirk: meditating, too
        return bonus * 4
    _, _, mult, how, has_ellipsis = row
    ch.send("{} {}{}\r\n", what, how, ellipsis if has_ellipsis else "")
    return bonus * mult if mult > 0 else bonus // -mult


def _place_bonus(g: GameWorld, ch: Character, bonus: int, workout_least: int) -> int:
    """What the place adds: the time chamber, a workout room (better at 19100 to 19199) or 19800 to 19899's magic.
    The least one gains is 1, 15 in the time chamber, and in a workout room 12 or 6 when the bonus is no more than
    workout_least."""
    room = ch.in_room
    if has_flag(room_of(g, room), RoomFlag.HBTC):
        ch.send("@rThis place feels like it operates on a different time frame, it feels great...@n\r\n")
        bonus = bonus * 10
    elif has_flag(room_of(g, room), RoomFlag.WORKOUT):
        bonus = bonus * (10 if _in_rooms(ch, 19100, 19199) else 5)
    elif _in_rooms(ch, 19800, 19899):
        ch.send("@rThis place feels like... Magic.@n\r\n")
        bonus = bonus * 20
    if bonus <= 0:
        bonus = 15 if has_flag(room_of(g, room), RoomFlag.HBTC) else 1
    if bonus <= workout_least and has_flag(room_of(g, room), RoomFlag.WORKOUT):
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


def _exercise_wait(ch: Character, gravity: int) -> None:
    wait = next((w for most, w in _EXERCISE_WAITS if gravity <= most), None)
    if wait is not None:
        ch.wait = wait


def _gains_nothing(ch: Character) -> bool:
    """The races that exercise for nothing"""
    return ch.race is Race.ANDROID or ch.race is Race.BIO or ch.race is Race.MAJIN or ch.race is Race.ARLIAN


def _fit_to_exercise(g: GameWorld, ch: Character, cost: int, limb: int, what: str) -> bool:
    """The checks between paying and exercising, for situps and pushups; False if one fails"""
    if _gains_nothing(ch):
        ch.send("You will gain nothing from exercising!\r\n")
        return False
    if not ch.limbs_usable(limb):
        return False
    if ch.current_stamina() < cost:
        ch.send("You are too tired!\r\n")
        return False
    if has_flag(ch, PlayerFlag.SPAR):
        ch.send("You shouldn't be sparring if you want to work out, it could be dangerous.\r\n")
        return False
    if ch.fighting:
        ch.send("You are fighting you moron!\r\n")
        return False
    if has_flag(ch, AffFlag.FLYING):
        ch.send("You can't do {}s in midair!\r\n", what)
        return False
    return True


class CmdSitup(Command):
    names = ("situp",)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            ch.send("You are a mob fool!\r\n")
            return
        if has_flag(room_of(g, ch.in_room), RoomFlag.HELL):
            ch.send("The fire makes it too hot!\r\n")
            return
        if ch.drag:
            ch.send("You are dragging someone!\r\n")
            return
        if has_flag(ch, PlayerFlag.FISHING):
            ch.send("Stop fishing first.\r\n")
            return
        if ch.carried_character():
            ch.send("You are carrying someone!\r\n")
            return

        gravity = room_get_gravity(g, ch.in_room)
        cost = _exercise_cost(ch, gravity)
        if not _fit_to_exercise(g, ch, cost, 1, "situp"):
            return

        bonus = _body_workout(g, ch, gravity, "situp")
        bonus = _challenge(g, ch, bonus, cost, ch.maximum_stamina(), "This gravity is", "...")
        if ch.at_soft_cap(2, 1.0):
            bonus = 0
        bonus = _place_bonus(g, ch, bonus, 0)  # quirk: 0, so a workout room never lifts the least
        bonus += ch.total_level() // 20
        if ch.race is Race.NAMEK:
            bonus -= bonus // 4
        if ch.bonuses[BONUS_HARDWORKER]:
            bonus = int(bonus + bonus * 0.5)
        if ch.bonuses[BONUS_LONER]:
            bonus = int(bonus + bonus * 0.1)
        ch.send("You feel slightly more vigorous @D[@G+{}@D]@n.\r\n", add_commas(bonus))
        ch.gain_base_stamina(bonus, True)
        _exercise_wait(ch, gravity)
        ch.lose_stamina(cost, 0)


class CmdPushup(Command):
    names = (Name("pushup", "pushu"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            ch.send("You are a mob fool!\r\n")
            return
        if has_flag(ch, PlayerFlag.FISHING):
            ch.send("Stop fishing first.\r\n")
            return
        if ch.drag:
            ch.send("You are dragging someone!\r\n")
            return
        if ch.carried_character():
            ch.send("You are carrying someone!\r\n")
            return

        gravity = room_get_gravity(g, ch.in_room)
        cost = _exercise_cost(ch, gravity)
        if not _fit_to_exercise(g, ch, cost, 0, "pushup"):
            return

        bonus = _body_workout(g, ch, gravity, "pushup")
        bonus = _challenge(g, ch, bonus, cost, ch.maximum_power_level_in_form(), "This gravity is", "....")
        if ch.at_soft_cap(0, 1.0):
            bonus = 0
        bonus = _place_bonus(g, ch, bonus, 1)
        bonus += ch.total_level() // 20
        if ch.race is Race.NAMEK:
            bonus -= bonus // 4
        if ch.bonuses[BONUS_HARDWORKER]:
            bonus = int(bonus + bonus * 0.5)
        if ch.bonuses[BONUS_LONER]:
            bonus = int(bonus + bonus * 0.1)
        ch.send("You feel slightly stronger @D[@G+{}@D]@n.\r\n", add_commas(bonus))
        if ch.race is Race.HUMAN:
            bonus = int(bonus * 0.8)  # quirk: after they're told
        ch.gain_base_power_level(bonus, True)
        _exercise_wait(ch, gravity)
        ch.lose_stamina(cost, 0)


def _expand_mind(g: GameWorld, ch: Character) -> None:
    """meditate expand: another skill slot, for practices"""
    slot_cost = 7000 if ch.race is Race.SAIYAN else 3500

    if ch.practice_points < slot_cost:
        ch.send("You do not have enough practice sessions to expand your mind and ability to remember skills.\r\n")
        ch.send("{} needed.\r\n", add_commas(slot_cost))
    elif (ch.skill_slots >= 60 and ch.bonuses[BONUS_GMEMORY] == 0) or (
        ch.skill_slots >= 65 and ch.bonuses[BONUS_GMEMORY] == 1
    ):
        ch.send("You can not have any more slots through this process.\r\n")
    else:
        ch.send(
            "During your meditation you manage to expand your mind and get the feeling you could learn some new skills.\r\n"
        )
        ch.skill_slots = ch.skill_slots + 1
        ch.practice_points = ch.practice_points - slot_cost


def _break_mind_link(g: GameWorld, ch: Character) -> None:
    """meditate break: pushing out the one mind linked with them"""
    linked = ch.mindlink

    if linked is None:
        ch.send("You are not mind linked with anyone.\r\n")
        return
    if ch.linker:
        ch.send("This is not how you break YOUR mind link.\r\n")
        return
    if ch.current_ki() < linked.maximum_ki() * 0.05:
        ch.send("You do not have enough ki to manage a break.\r\n")
        return
    if ch.aff_abils.intel + rand_number(g, -5, 10) >= linked.aff_abils.intel + (linked.skill(Skill.TELEPATHY) * 0.1):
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
        linked.send("@rYour mind linked target manages to push you out!@n\r\n")
        if linked.aff_abils.intel < axion_dice(g, -10) and not has_flag(linked, AffFlag.SHOCKED):
            linked.send("Your mind is shocked by the flood of mental energy that pushed it out!@n\r\n")
            set_flag(linked, AffFlag.SHOCKED, False)  # quirk: they aren't, though
        linked.linker = False
        linked.mindlink = None
        ch.mindlink = None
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
    linked.send("@rYour mind linked target struggles to free their mind, but fails!@n\r\n")
    ch.lose_ki(int(linked.maximum_ki() * 0.05), 0)


class CmdMeditate(Command):
    names = (Name("meditate", "medita"),)
    priority = 10
    min_position = POS_SITTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc():
            ch.send("You are a mob fool!\r\n")
            return
        if has_flag(room_of(g, ch.in_room), RoomFlag.HELL):
            ch.send("The fire makes it too hot!\r\n")
            return
        if has_flag(ch, PlayerFlag.FISHING):
            ch.send("Stop fishing first.\r\n")
            return
        if _gains_nothing(ch):
            ch.send("You will gain nothing from exercising!\r\n")
            return
        if ch.carried_character():
            ch.send("You are carrying someone!\r\n")
            return
        if ch.drag:
            ch.send("You are dragging someone!\r\n")
            return
        if has_flag(ch, PlayerFlag.SPAR):
            ch.send("You shouldn't be sparring if you want to work out, it could be dangerous.\r\n")
            return
        if ch.fighting:
            ch.send("You are fighting you moron!\r\n")
            return
        if ch.position != POS_SITTING:
            ch.send("You need to be sitting to meditate.\r\n")
            return

        syntax = "Syntax: meditate (object)\nSyntax: meditate expand\nSyntax: meditate break\r\n"
        if not arg:
            ch.send(syntax)
            return
        if str_eq_nocase(arg, "expand"):
            _expand_mind(g, ch)
            return
        if str_eq_nocase(arg, "break"):
            _break_mind_link(g, ch)
            return

        obj = get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, ch.in_room) or id_list())
        if obj is None:
            ch.send(syntax)
            return
        if obj_get_vnum(g, obj) == obj_vnum(79):
            ch.send("It's frozen to the surface.\r\n")
            return

        weight = obj.weight
        sitting = obj.sitting
        if sitting is not None:
            weight += sitting.weight

        gravity = room_get_gravity(g, ch.in_room)
        cost = _exercise_cost(ch, gravity, weight)
        if ch.current_ki() < cost:
            ch.send("You don't have enough ki!\r\n")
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
        bonus += (weight + 1) // 500 + 1
        bonus = _challenge(g, ch, bonus, cost, ch.maximum_ki(), "The object weight and gravity are", "....")
        if ch.at_soft_cap(1, 1.0):
            bonus = 0
        bonus = _place_bonus(g, ch, bonus, 1)
        if bonus != 1 and ch.race is Race.DEMON and rand_number(g, 1, 100) >= 80:
            ch.send("Your spirit magnifies the strength of your body! @D[@G+{}@D]@n\r\n", add_commas(bonus // 2))
            ch.gain_base_power_level(bonus // 2, False)
        bonus += ch.total_level() // 20
        if ch.race is Race.NAMEK:
            bonus += bonus // 2
        if ch.bonuses[BONUS_LONER]:
            bonus = int(bonus + bonus * 0.1)
        ch.send("You feel your spirit grow stronger @D[@G+{}@D]@n.\r\n", add_commas(bonus))
        ch.gain_base_ki(bonus, True)
        _exercise_wait(ch, gravity)
        ch.lose_ki(cost, 0)


def _absorbing_moved_off(g: GameWorld, ch: Character) -> None:
    """ch stops absorbing someone who's left the room."""
    target = ch.absorbing
    if target is not None and ch.in_room != target.in_room:
        ch.send("You stop absorbing {}!\r\n", target.display_name())
        target.absorbby = None
        ch.absorbing = None


def _stop_absorbing(g: GameWorld, ch: Character, target: Character, why: str) -> None:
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
    absorber = nn(target.absorbby)  # quirk: ch, so neither fights the other (set_fighting ignores it)
    if ch.fighting is None or ch.fighting is not target:
        set_fighting(g, ch, absorber)
    if absorber.fighting is None or absorber.fighting is not ch:
        set_fighting(g, absorber, ch)
    target.absorbby = None
    ch.absorbing = None


def _absorbed_gain(g: GameWorld, ch: Character, leader: Character, what: str, needs_master: bool) -> int | None:
    """A permanent gain from absorbing, if the roll gives one, with the group leader's bonus."""
    if rand_number(g, 1, 8) < 6:
        return None
    level = ch.total_level()
    gain = rand_number(g, level // 2, level * 3) + level * 18
    if level > 30:
        gain += rand_number(g, level * 2, level * 4) + level * 50
    if level > 60:
        gain *= 2
    if level > 80:
        gain *= 3
    if level > 90:
        gain *= 4
    ch.send("@gYou gain +@G{:d}@g permanent {}!@n\r\n", gain, what)
    if (not needs_master or ch.master is not None) and group_bonus(g, ch, 2) == 7:
        if has_flag(leader, PlayerFlag.SENSEM):
            gbonus = int(gain * 0.15)
            gain += gbonus
            ch.send("The leader of your group conveys an extra bonus! @D[@G+{}@D]@n \r\n", add_commas(gbonus))
    return gain


def _absorb(g: GameWorld, ch: Character) -> None:
    """An android's absorbing: stopping when the target is drained, and the stamina, ki and gains taken."""
    target = ch.absorbing
    if (
        target is not None
        and target.current_stamina() < ch.maximum_stamina() // 15
        and target.current_ki() < ch.maximum_ki() // 15
    ):
        _stop_absorbing(g, ch, target, "they don't have enough for you to take")
    target = ch.absorbing
    if target is None or rand_number(g, 1, 9) < 6:
        return
    if not (target.current_stamina() > ch.maximum_stamina() // 15 or target.current_ki() > ch.maximum_ki() // 15):
        return
    ch.gain_ki(int(ch.maximum_ki() * 0.08), True)
    ch.gain_stamina(int(ch.maximum_stamina() * 0.08), True)
    target.lose_ki(ch.maximum_ki() // 20, 1)
    target.lose_stamina(ch.maximum_stamina() // 20, 1)
    act(g, "@WYou absorb stamina and ki from @c$N@W!@n", True, ch, None, target, act_target(act_to.actor))
    act(g, "@C$n@W absorbs stamina and ki from you!@n", True, ch, None, target, act_target(act_to.vict))
    target.send("@wTry 'escape'!@n\r\n")
    act(g, "@C$n@W absorbs stamina and ki from @c$N@w!@n", True, ch, None, target, act_target(act_to.notvict))
    if ch.current_power_level() < ch.effective_maximum_power_level():
        ch.gain_health(int(ch.maximum_ki() * 0.04), True)
        ch.send("@CYou convert a portion of the absorbed energy into refilling your powerlevel.@n\r\n")
    if ch.is_full_stamina() and ch.is_full_ki():
        _stop_absorbing(g, ch, target, "you are full")
    sum_ = not ch.at_soft_cap(0, 1.0)
    mum = not ch.at_soft_cap(2, 1.0)
    ium = not ch.at_soft_cap(1, 1.0)
    leader = ch.master or ch
    if sum_ and (gain := _absorbed_gain(g, ch, leader, "powerlevel", False)) is not None:
        ch.gain_base_power_level(gain, False)
    if mum and (gain := _absorbed_gain(g, ch, leader, "stamina", False)) is not None:
        ch.gain_base_stamina(gain, False)
    if ium and (gain := _absorbed_gain(g, ch, leader, "ki", True)) is not None:
        ch.gain_base_ki(gain, False)
    for capped, what, gain_base in (
        (sum_, "powerlevel", Character.gain_base_power_level),
        (mum, "stamina", Character.gain_base_stamina),
        (ium, "ki", Character.gain_base_ki),
    ):
        if not capped and rand_number(g, 1, 8) >= 6:
            ch.send("@gYou gain +@G{:d}@g permanent {}. You may need to level.@n\r\n", 1, what)
            gain_base(ch, 1, False)


def _npc_absorb(g: GameWorld, ch: Character) -> None:
    """A switched-into NPC's absorbing."""
    _absorbing_moved_off(g, ch)
    drained = ch.absorbing
    if ch.race is Race.ANDROID and drained is not None and rand_number(g, 1, 10) >= 7:
        drain1 = int(ch.maximum_ki() * 0.01)
        drain2 = int(ch.maximum_stamina() * 0.01)
        if drained.current_stamina() - drain2 < 0:
            drain2 = drained.current_stamina()
        if drained.current_ki() - drain1 < 0:
            drain1 = drained.current_ki()
        ch.gain_stamina(drain2, True)
        ch.gain_ki(drain1, True)
        ch.gain_health(int(drain1 * 0.5), True)
        if ch.is_full_ki() and ch.is_full_stamina():
            acmd("do_absorb")(g, ch, "", None, 0)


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


def _goop_regenerated(g: GameWorld, ch: Character) -> None:
    if ch.race is Race.BIO:
        ch.restore_health(True)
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
    elif ch.race is Race.SAIYAN:  # Zenkai Boost
        ch.set_current_health_percent(0.5)
        if ch.current_ki_percent() < 0.25:  # if less than 25%, restore up to 25%
            ch.set_current_ki_percent(0.25)
        if ch.current_stamina_percent() < 0.25:
            ch.set_current_stamina_percent(0.25)
        if not ch.in_arena():
            zenkai_pl = int(ch.basepl * 0.03)
            zenkai_ki = int(ch.baseki * 0.015)
            zenkai_st = int(ch.basest * 0.015)
            ch.gain_base_power_level(zenkai_pl, False)
            ch.gain_base_ki(zenkai_ki, False)
            ch.gain_base_stamina(zenkai_st, False)
            ch.send("@D[@YZ@ye@wn@Wk@Ya@yi @YB@yo@wo@Ws@Yt@D] @WYou feel much stronger!\r\n")
            ch.send(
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
        ch.restore_health(True)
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
    set_flag(ch, PlayerFlag.GOOP, False)


def _goop(g: GameWorld, ch: Character) -> None:
    """Regenerating from goop, a stage every so many ticks (the timer counts down for everyone)."""
    goop = has_flag(ch, PlayerFlag.GOOP)
    stage = _GOOP_STAGES.get(ch.gooptime) if goop else None
    if stage is not None:
        bio_ch, bio_room, other_ch, other_room = stage
        to_ch, to_room = (bio_ch, bio_room) if ch.race is Race.BIO else (other_ch, other_room)
        act(g, to_ch, True, ch, None, None, act_target(act_to.actor))
        if to_room is not None:
            act(g, to_room, True, ch, None, None, act_target(act_to.room))
        ch.gooptime = ch.gooptime - 1
    elif goop and ch.gooptime == 0:
        _goop_regenerated(g, ch)
    else:
        ch.gooptime = ch.gooptime - 1


_LAVA = ("@RLava spews up violently from the cracks in the ground!@n", "@RThe lava bubbles and gives off tremendous heat!@n",
         "@RNoxious fumes rise from the bubbling lava!@n", "@RSome of the lava cools as it spreads further from the source!@n")  # fmt: skip


def _lava(g: GameWorld, ch: Character) -> None:
    """Lava in the room spreads, now and then."""
    where = ch.in_room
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


def _player_tick(g: GameWorld, ch: Character, cash: bool) -> None:
    if rand_number(g, 1, 15) >= 14:
        ash_burn(g, ch)
    forty_lf = int(ch.maximum_life_force() * 0.4)
    if has_flag(ch, AffFlag.CURSE) and ch.current_life_force() > forty_lf:
        ch.lose_life_force_percent(0.01, 0)
        ch.demon_refill_life_force(int(ch.maximum_life_force() * 0.01))
        if ch.current_life_force() < forty_lf:
            ch.gain_life_force(forty_lf - ch.current_life_force(), True)
    if ch.backstabcool > 0:
        ch.backstabcool = ch.backstabcool - 1
    _goop(g, ch)
    if ch.con_cooldown > 0:
        ch.con_cooldown = ch.con_cooldown - 2
        if ch.con_cooldown <= 0:
            ch.con_cooldown = 0
            ch.send("You can concentrate again.\r\n")
    if ch.con_sdcooldown > 0:
        ch.con_sdcooldown = ch.con_sdcooldown - 10
        if ch.con_sdcooldown <= 0:
            ch.con_sdcooldown = 0
            ch.send("Your body has recovered from your last selfdestruct.\r\n")
    carrying = ch.carried_character()
    if carrying is not None and carrying.in_room != ch.in_room:
        carry_drop(g, ch, 3)
    defender = ch.defender
    if defender is not None and ch.in_room != defender.in_room:
        defender.defending = None
        ch.defender = None
    defending = ch.defending
    if defending is not None and ch.in_room != defending.in_room:
        defending.defender = None
        ch.defending = None
    if has_flag(ch, PlayerFlag.TRANSMISSION):
        set_flag(ch, PlayerFlag.TRANSMISSION, False)
    if ch.fighting is None and has_flag(ch, AffFlag.POSITION):
        set_flag(ch, AffFlag.POSITION, False)
    chair = ch.sits
    if chair is not None and ch.in_room != chair.in_room:
        chair.sitting = None
        ch.sits = None
    if ch.ping >= 1:
        ch.ping = ch.ping - 1
        if has_flag(ch, PlayerFlag.PILOTING) and ch.ping == 0:
            ch.send("Your radar is ready to calculate the direction of another destination.\r\n")
    if ch.admlevel < 1 and g.TOPCOUNTDOWN <= 0 and ch.total_level() > 0:
        topWrite(g, ch)
    if has_flag(ch, PlayerFlag.SELFD) and not has_flag(ch, PlayerFlag.SELFD2):
        if rand_number(g, 4, 100) < ch.skill(Skill.SELF_DESTRUCT):
            ch.send("You feel you are ready to self destruct!\r\n")
            set_flag(ch, PlayerFlag.SELFD2, True)
    if ch.fighting is None and ch.combo > -1:
        ch.combo = -1
        ch.combhits = 0
    if ch.moon_ok():
        oozaru_transform(g, ch)
    if cash and ch.bank_gold > 0:
        inc = ch.bank_interest()
        ch.lastint = g.LASTINTEREST
        ch.bank_gold = ch.bank_gold + inc
        ch.send("@cBank Interest@D: @Y{}@n\r\n", add_commas(inc))
    check_eq(g, ch)
    _lava(g, ch)
    _absorbing_moved_off(g, ch)
    if ch.race is Race.ANDROID:
        _absorb(g, ch)
    vict = ch.blocks
    if vict is not None and vict.in_room != ch.in_room:
        vict.blocked = None
        ch.blocks = None
    if ch.overf:
        mudlog(
            g,
            LOG_NRM,
            ADMLVL_GOD,
            True,
            "OVERFLOW: {} has caused an overflow, check for illegal activity.",
            ch.display_name(),
        )
        ch.overf = False
    if ch.spam > 0:
        ch.spam = 0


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

    for d in g.each_connection():
        if not desc_is_playing(d):
            continue
        ch = nn(d.character)
        if ch.is_npc():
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


class CmdTeach(Command):
    names = (Name("teach", "teac"),)
    priority = 20
    min_position = POS_STANDING

    def execute(self) -> None:
        do_teach(self.g, self.ch, self.args)
