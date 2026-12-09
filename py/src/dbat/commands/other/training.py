"""Training, exercises and growth, as libs/dbat/src/commands/other/training.cpp (split from act.other.c): train,
potential, situp, pushup and meditate. (bring_to_cap is in dbat.systems.races; base_update, the heartbeat's player
upkeep, is systems/player_tick.py's tick_players.)"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.base import Command, Name
from dbat.consts import (
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    PULSE_5SEC,
    PULSE_6SEC,
    PULSE_7SEC,
    AffFlag,
    BonusTrait,
    FindFlag,
    PlayerFlag,
    Position,
    RoomFlag,
    Stat,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import (
    room_get_gravity,
)
from dbat.net.messages import ActMessages, To, act, act_triple
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.storage.players import save_player
from dbat.structs import GameWorld, IdList
from dbat.systems.class_ import level_exp
from dbat.systems.guild import do_teach
from dbat.systems.search import SearchTarget, get_obj_in_list_vis
from dbat.util.args import take_arg
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import obj_vnum, vnum_range

__all__ = ["CmdMeditate", "CmdPotential", "CmdPushup", "CmdSitup", "CmdTrain"]


@dataclass(frozen=True, slots=True)
class _TrainedStat:
    """The stats one can train, in the order the status shows them"""

    word: str  # what's typed
    name: str
    label: str  # in the status
    stat: Stat
    bonus_trait: BonusTrait
    nega_trait: BonusTrait
    uses_ki: bool  # rather than stamina
    drills: tuple[tuple[str, str], tuple[str, str], tuple[str, str]]  # what one does, to themselves and to the room


_STATS = (
    _TrainedStat(
        "str",
        "strength",
        "Strength Progress    ",
        Stat.STRENGTH,
        BonusTrait.BRAWNY,
        BonusTrait.WIMP,
        False,
        (
            (
                "@WYou throw a flurry of punches into the air at an invisible opponent.@n",
                "@W$n throws a flurry of punches into the air.@n",
            ),
            (
                "@WYou leap into the air and throw a wild kick at an invisible opponent@n",
                "@W$n leaps into the air and throws a wild kick at nothing.@n",
            ),
            (
                "@WYou leap high into the air and unleash a flurry of punches and kicks at an invisible opponent@n",
                "@W$n leaps high into the air and unleashes a flurry of punches and kicks at nothing.@n",
            ),
        ),
    ),
    _TrainedStat(
        "spd",
        "speed",
        "Speed Progress       ",
        Stat.SPEED,
        BonusTrait.QUICK,
        BonusTrait.SLOW,
        False,
        (
            (
                "@WYou dash quickly around the surrounding area as fast as you can!@n",
                "@W$n dashes quickly around the surrounding area as fast as $e can!@n",
            ),
            ("@WYou dodge to the side as fast as you can!@n", "@W$n dodges to the side as fast as $e can!@n"),
            ("@WYou dash backwards as fast as you can!@n", "@W$n dashes backwards as fast as $e can!@n"),
        ),
    ),
    _TrainedStat(
        "con",
        "constitution",
        "Constitution Progress",
        Stat.CONSTITUTION,
        BonusTrait.STURDY,
        BonusTrait.FRAIL,
        False,
        (
            (
                "@WYou leap into the air and then slam into the ground with your feet outstretched!@n",
                "@W$n leaps into the air and then slams into the ground with $s feet outstretched!?@n",
            ),
            (
                "@WYou leap into the air and then slam into the ground with your fists!@n",
                "@W$n leaps into the air and then slams into the ground with $s fists!?@n",
            ),
            (
                "@WYou leap into the air and then slam into the ground with your body!@n",
                "@W$n leaps into the air and then slams into the ground with $s body!?@n",
            ),
        ),
    ),
    _TrainedStat(
        "int",
        "intelligence",
        "Intelligence Progress",
        Stat.INTELLIGENCE,
        BonusTrait.SCHOLARLY,
        BonusTrait.DULL,
        True,
        (
            (
                "@WConcentrating you fly high into the air as fast as you can before settling slowly back to the "
                "ground.@n",
                "@W$n flies high into the air as fast as $e can before settling slowly back to the ground.@n",
            ),
            (
                "@WYou focus your ki at your outstretched hand and send a mild shockwave in that direction!@n",
                "@W$n focuses $s ki at $s outstretched hand and sends a mild shockwave in that direction!@n",
            ),
            (
                "@WYou concentrate on your ki and force torrents of it to rush out from your body randomly!@n",
                "@W$n seems to concentrate before torrents of ki randomly blasts out from $s body!@n",
            ),
        ),
    ),
    _TrainedStat(
        "wis",
        "wisdom",
        "Wisdom Progress      ",
        Stat.WISDOM,
        BonusTrait.SAGE,
        BonusTrait.FOOLISH,
        True,
        (
            (
                "@WYou close your eyes and wage a mental battle against an imaginary opponent.@n",
                "@W$n closes $s eyes for a moment and an expression of intensity forms on it.@n",
            ),
            (
                "@WYou look around and contemplate battle tactics for an imaginary scenario.@n",
                "@W$n looks around and appears to be imagining things that aren't there.@n",
            ),
            (
                "@WYou invent a battle plan for a battle that doesn't exist!@n",
                "@W$n seems to have thought of something.@n",
            ),
        ),
    ),
    _TrainedStat(
        "agl",
        "agility",
        "Agility Progress     ",
        Stat.AGILITY,
        BonusTrait.AGILE,
        BonusTrait.CLUMSY,
        False,
        (
            (
                "@WYou do a series of backflips through the air, landing gracefully on one foot a moment later.@n",
                "@W$n does a series of backflips through the air, landing gracefully on one foot a moment later.@n",
            ),
            (
                "@WYou flip forward and launch off your hands into the air. You land gracefully on one foot a moment "
                "later.@n",
                "@W$n flips forward and launches off $s hands into the air. Then $e lands gracefully on one foot a "
                "moment later.@n",
            ),
            (
                "@WYou flip to the side off one hand and then land on your feet.@n",
                "@W$n flips to the side off one hand and then lands on $s feet.@n",
            ),
        ),
    ),
)

# Some races need more (or less) training for some stats: shares of the usual, in _STATS' order
_RACE_SHARES: tuple[tuple[Callable[[Character], bool], tuple[float, ...]], ...] = (
    (Race.HUMAN.matches, (1, 1, 1, 0.75, 0.75, 1)),
    (Race.KANASSAN.matches, (1, 1, 1, 0.4, 0.4, 0.4)),
    (Race.HALFBREED.matches, (0.75, 1, 1, 0.75, 1, 1)),
    (Race.TRUFFLE.matches, (1.5, 1, 1.5, 1, 1, 1)),
)


def _training_needed(ch: Character, stat: int) -> int:
    """The training a stat takes to go up by one"""
    needed = 5000 + 500 * _STATS[stat].stat.of(ch.real_abils)
    share = next((shares[stat] for is_race, shares in _RACE_SHARES if is_race(ch)), None)
    if share is not None:
        needed = int(needed * share)
    return needed


def _training_status(ch: Character, weight: int) -> None:
    ch.send("@D-------------[ @GTraining Status @D]-------------@n\r\n")
    for i, s in enumerate(_STATS):
        ch.send(
            f"  @m{s.label}@D: "
            f"@R{add_commas(ch.training(s.stat)):>6}"
            f"/{'@rCAPPED' if s.stat.of(ch.real_abils) >= 80 else add_commas(_training_needed(ch, i)):>6}@n\r\n"
        )
    ch.send("@D  -----------------------------------------  @n\r\n")
    ch.send(f"  @CCurrent Weight Held  @D: @c{add_commas(weight)}@n\r\n")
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


def _training_difficulty(ch: Character, total: int) -> int:
    """0 for too easy to count, or 1 + the row of _GAINS"""
    pl = ch.effective_maximum_power_level()
    return sum(1 for t in (pl // 8, pl // 4, pl // 2, pl, pl * 2) if total > t)


def _stat_cap(ch: Character) -> int:
    """The stat cap for a level"""
    level = ch.total_level()
    return 80 if level >= 61 else 60 if level > 40 else 40 if level > 20 else 20


def _in_rooms(ch: Character, lo: int, hi: int) -> bool:
    return ch.in_room in vnum_range(lo, hi)


class CmdTrain(Command):
    names = ("train",)
    priority = 10
    min_position = Position.STANDING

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
            _training_status(ch, weight)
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
                total *= mult
            ch.send(f"@G{ch.sensei_name()} begins to instruct you in training technique.@n\r\n")

        bonus = _training_difficulty(ch, total)
        cost = total // 25 + ch.maximum_stamina() // 60 if sensei else total // 20 + ch.maximum_stamina() // 50
        if ch.has_bonus(BonusTrait.HARD_WORKER):
            cost = int(cost - cost * 0.25)
        if ch.relax_count >= 464:
            cost *= 10
        elif ch.relax_count >= 232:
            cost *= 5
        elif ch.relax_count >= 116:
            cost *= 2

        index = next((i for i, s in enumerate(_STATS) if s.word.lower() == arg.lower()), None)
        if index is None:
            ch.send("Syntax: train (str | spd | agl | wis | int | con)\r\n")
            return
        stat = _STATS[index]

        if stat.stat.of(ch.real_abils) == 80:
            ch.send(f"Your base {stat.name} is maxed!\r\n")
            return
        if stat.stat.of(ch.real_abils) >= 70 and ch.has_bonus(stat.nega_trait):
            ch.send(f"You're not able to withstand increasing your {stat.name} beyond 70.\r\n")
            return
        if stat.stat.of(ch.real_abils) >= _stat_cap(ch):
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
        act(to_char, ch, to=To.ACTOR)
        act(to_room, ch)

        plus = (plus + 75) * 2
        if _in_rooms(ch, 19800, 19899):
            plus *= 4
        if has_flag(g.room(ch.in_room), RoomFlag.HBTC):
            plus *= 3
        if ch.has_bonus(BonusTrait.HARD_WORKER):
            plus = int(plus + plus * 0.25)
        if ch.has_bonus(stat.bonus_trait):
            plus = int(plus + plus * 0.75)
        if ch.has_bonus(BonusTrait.LONER):
            plus = int(plus + plus * 0.05)
        if sensei:
            plus = int(plus + plus * 0.2)

        if bonus == 0:
            ch.set_training(stat.stat, ch.training(stat.stat) + 1)
            ch.send("You barely feel any improvement. @D[@G+1@D]@n\r\n")
            ch.wait = PULSE_3SEC
        else:
            gain, feel, wait = _GAINS[bonus - 1]
            ch.set_training(stat.stat, ch.training(stat.stat) + gain + plus)
            ch.send(f"You feel {feel} @D[@G+{plus + gain}@D]@n\r\n")
            ch.wait = wait

        if sensei:
            ch.gold -= 8
            ch.practice_points -= 1

        needed = _training_needed(ch, index)
        if ch.training(stat.stat) >= needed:
            ch.set_training(stat.stat, ch.training(stat.stat) - needed)
            ch.send(f"You feel your {stat.name} improve!@n\r\n")
            stat.stat.set_in(ch.real_abils, stat.stat.of(ch.real_abils) + 1)
            if (
                ch.sensei is Sensei.PICCOLO
                and ch.race is Race.NAMEK
                and level_exp(ch, ch.total_level() + 1) - ch.exp > 0
            ):
                ch.exp = int(ch.exp + (level_exp(ch, ch.total_level() + 1) * 0.25))
                ch.send("You gained quite a bit of experience from that!\r\n")
            save_player(ch)


class CmdPotential(Command):
    names = (Name("potential", "poten"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.knows_skill(Skill.POTENTIAL_RELEASE):
            return
        if not arg:
            ch.send(f"Who's potential do you want to release?\r\nPotential Releases: {ch.boosts}\r\n")
            return
        vict = self.find_char(SearchTarget(arg), FindFlag.CHAR_ROOM, "That target isn't here.\r\n")
        if self.reject(vict):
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
            ActMessages(
                "You place your hand on top of $N's head. After a moment of concentrating you release their hidden "
                "potential.",
                "$n places $s hand on top of your head. After a moment you feel a rush of power as your hidden "
                "potential is released!",
                "$n places $s hand on $N's head. After a moment a rush of power explodes off of $N's body!",
                True,
            ),
            ch,
            None,
            vict,
        )
        for _ in range(4):  # quirk: four times over
            ch.improve_skill(Skill.POTENTIAL_RELEASE, 0)
        ch.boosts -= 1


# Situps, pushups and meditation: in gravity, each costs (stamina, or ki to meditate) and gains (stamina, power level
# or ki) more the stronger it is.

# What the stronger gravities add to the cost
_HEAVY_GRAVITY = {300: 1000000, 400: 2000000, 500: 7500000, 1000: 15000000, 5000: 25000000, 10000: 50000000}


def _exercise_cost(ch: Character, gravity: int, weight: int = 0) -> int:
    """What exercising costs in this gravity, with this weight lifted (by the mind)."""
    cost = 1
    if ch.sensei is not Sensei.BARDOCK or gravity != 10:
        cost += gravity * ((gravity * 2) + ch.total_level())
    else:
        cost += gravity * ch.total_level()
    cost += weight * ((gravity + 1) // 5)
    cost += _HEAVY_GRAVITY.get(gravity, 0)
    if cost < weight:
        cost = weight

    if cost in (1, 0):
        cost = 25
    if ch.has_bonus(BonusTrait.HARD_WORKER):
        cost = int(cost - cost * 0.25)
    elif ch.has_bonus(BonusTrait.SLACKER):
        cost = int(cost + cost * 0.25)

    if ch.relax_count >= 464:
        cost *= 50
    elif ch.relax_count >= 232:
        cost *= 15
    elif ch.relax_count >= 116:
        cost *= 4
    return cost


@dataclass(frozen=True, slots=True)
class _GravityTier:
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
        _GravityTier(0, 1, 1, 1, 1, ".", "."),
        _GravityTier(10, 3, 7, 2, 4, ", feeling the strain of gravity.", ", while sweating."),
        _GravityTier(20, 8, 14, 5, 10, ", and feel gravity's pull.", ", while sweating."),
        _GravityTier(30, 14, 20, 10, 15, ", and feel the burn.", ", while sweating."),
        _GravityTier(40, 20, 35, 15, 20, ", and feel the burn.", ", while sweating."),
        _GravityTier(50, 40, 60, 40, 60, ", and feel the burn.", ", while sweating."),
        _GravityTier(100, 180, 250, 180, 250, ", and really strain against the gravity.", ", while sweating."),
        _GravityTier(200, 400, 600, 400, 600, ", and really strain against the gravity.", ", while sweating."),
        _GravityTier(300, 800, 1200, 800, 1200, ", and really strain against the gravity.", ", while sweating."),
        _GravityTier(400, 2000, 3000, 2000, 3000, ", and really strain against the gravity.", ", while sweating."),
        _GravityTier(500, 4000, 6000, 4000, 6000, ", and really strain against the gravity.", ", while sweating."),
        _GravityTier(
            1000, 9000, 10000, 9000, 10000, ", and it was a really hard one to finish.", ", while sweating profusely."
        ),
        _GravityTier(
            5000, 15000, 20000, 15000, 20000, ", and it was a really hard one to finish.", ", while sweating profusely."
        ),
        _GravityTier(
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


def _body_workout(ch: Character, gravity: int, what: str) -> int:
    """A situp or a pushup (what), shown off: what it gains before the rest is reckoned"""
    g = ch.world
    tier = _GRAVITIES.get(gravity)
    if tier is None:
        return 0
    bonus = _roll(g, tier.body_lo, tier.body_hi)
    act(f"@gYou do a {what}{tier.to_char}@n", ch, to=To.ACTOR)
    act(f"@g$n does a {what}{tier.to_room}@n", ch)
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


def _challenge(ch: Character, bonus: int, cost: int, most: int, what: str, ellipsis: str) -> int:
    """bonus, as the challenge makes it. what is "This gravity is" or the like; ellipsis ends the easy ones and the
    just right"""
    row = next((r for r in _CHALLENGES if (cost >= most // r[0] if r[1] else cost < most // r[0])), None)
    if row is None:
        ch.send(f"This gravity is just perfect for you{ellipsis}\r\n")  # quirk: meditating, too
        return bonus * 4
    _, _, mult, how, has_ellipsis = row
    ch.send(f"{what} {how}{ellipsis if has_ellipsis else ''}\r\n")
    return bonus * mult if mult > 0 else bonus // -mult


def _place_bonus(ch: Character, bonus: int, workout_least: int) -> int:
    """What the place adds: the time chamber, a workout room (better at 19100 to 19199) or 19800 to 19899's magic.
    The least one gains is 1, 15 in the time chamber, and in a workout room 12 or 6 when the bonus is no more than
    workout_least."""
    g = ch.world
    room = ch.in_room
    if has_flag(g.room(room), RoomFlag.HBTC):
        ch.send("@rThis place feels like it operates on a different time frame, it feels great...@n\r\n")
        bonus *= 10
    elif has_flag(g.room(room), RoomFlag.WORKOUT):
        bonus *= 10 if _in_rooms(ch, 19100, 19199) else 5
    elif _in_rooms(ch, 19800, 19899):
        ch.send("@rThis place feels like... Magic.@n\r\n")
        bonus *= 20
    if bonus <= 0:
        bonus = 15 if has_flag(g.room(room), RoomFlag.HBTC) else 1
    if bonus <= workout_least and has_flag(g.room(room), RoomFlag.WORKOUT):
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


def _fit_to_exercise(ch: Character, cost: int, limb: int, what: str) -> bool:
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
        ch.send(f"You can't do {what}s in midair!\r\n")
        return False
    return True


class CmdSitup(Command):
    names = ("situp",)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            ch.send("You are a mob fool!\r\n")
            return
        if has_flag(g.room(ch.in_room), RoomFlag.HELL):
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
        if not _fit_to_exercise(ch, cost, 1, "situp"):
            return

        bonus = _body_workout(ch, gravity, "situp")
        bonus = _challenge(ch, bonus, cost, ch.maximum_stamina(), "This gravity is", "...")
        if ch.at_soft_cap(2, 1.0):
            bonus = 0
        bonus = _place_bonus(ch, bonus, 0)  # quirk: 0, so a workout room never lifts the least
        bonus += ch.total_level() // 20
        if ch.race is Race.NAMEK:
            bonus -= bonus // 4
        if ch.has_bonus(BonusTrait.HARD_WORKER):
            bonus = int(bonus + bonus * 0.5)
        if ch.has_bonus(BonusTrait.LONER):
            bonus = int(bonus + bonus * 0.1)
        ch.send(f"You feel slightly more vigorous @D[@G+{add_commas(bonus)}@D]@n.\r\n")
        ch.gain_base_stamina(bonus, True)
        _exercise_wait(ch, gravity)
        ch.lose_stamina(cost, 0)


class CmdPushup(Command):
    names = (Name("pushup", "pushu"),)
    min_position = Position.STANDING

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
        if not _fit_to_exercise(ch, cost, 0, "pushup"):
            return

        bonus = _body_workout(ch, gravity, "pushup")
        bonus = _challenge(ch, bonus, cost, ch.maximum_power_level_in_form(), "This gravity is", "....")
        if ch.at_soft_cap(0, 1.0):
            bonus = 0
        bonus = _place_bonus(ch, bonus, 1)
        bonus += ch.total_level() // 20
        if ch.race is Race.NAMEK:
            bonus -= bonus // 4
        if ch.has_bonus(BonusTrait.HARD_WORKER):
            bonus = int(bonus + bonus * 0.5)
        if ch.has_bonus(BonusTrait.LONER):
            bonus = int(bonus + bonus * 0.1)
        ch.send(f"You feel slightly stronger @D[@G+{add_commas(bonus)}@D]@n.\r\n")
        if ch.race is Race.HUMAN:
            bonus = int(bonus * 0.8)  # quirk: after they're told
        ch.gain_base_power_level(bonus, True)
        _exercise_wait(ch, gravity)
        ch.lose_stamina(cost, 0)


def _expand_mind(ch: Character) -> None:
    """meditate expand: another skill slot, for practices"""
    slot_cost = 7000 if ch.race is Race.SAIYAN else 3500

    if ch.practice_points < slot_cost:
        ch.send("You do not have enough practice sessions to expand your mind and ability to remember skills.\r\n")
        ch.send(f"{add_commas(slot_cost)} needed.\r\n")
    elif (ch.skill_slots >= 60 and ch.bonus(BonusTrait.GOOD_MEMORY) == 0) or (
        ch.skill_slots >= 65 and ch.bonus(BonusTrait.GOOD_MEMORY) == 1
    ):
        ch.send("You can not have any more slots through this process.\r\n")
    else:
        ch.send(
            "During your meditation you manage to expand your mind and get the feeling you could learn some new "
            "skills.\r\n"
        )
        ch.skill_slots += 1
        ch.practice_points -= slot_cost


def _break_mind_link(ch: Character) -> None:
    """meditate break: pushing out the one mind linked with them"""
    g = ch.world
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
        act("@rYou manage to break the mind link between you and @R$N@r!@n", ch, vict=linked, to=To.ACTOR)
        act("$n closes their eyes for a few seconds.", ch, vict=linked, hide_invisible=False)
        linked.send("@rYour mind linked target manages to push you out!@n\r\n")
        if linked.aff_abils.intel < axion_dice(g, -10) and not has_flag(linked, AffFlag.SHOCKED):
            linked.send("Your mind is shocked by the flood of mental energy that pushed it out!@n\r\n")
            set_flag(linked, AffFlag.SHOCKED, False)  # quirk: they aren't, though
        linked.linker = False
        linked.mindlink = None
        ch.mindlink = None
        return
    act("@rYou struggle to free your mind of @R$N's@r link, but fail!@n", ch, vict=linked, to=To.ACTOR)
    act(
        "$n closes their eyes for a few seconds, and appears to struggle quite a bit.",
        ch,
        vict=linked,
        hide_invisible=False,
    )
    linked.send("@rYour mind linked target struggles to free their mind, but fails!@n\r\n")
    ch.lose_ki(int(linked.maximum_ki() * 0.05), 0)


class CmdMeditate(Command):
    names = (Name("meditate", "medita"),)
    priority = 10
    min_position = Position.SITTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc():
            ch.send("You are a mob fool!\r\n")
            return
        if has_flag(g.room(ch.in_room), RoomFlag.HELL):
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
        if ch.position != Position.SITTING:
            ch.send("You need to be sitting to meditate.\r\n")
            return

        syntax = "Syntax: meditate (object)\nSyntax: meditate expand\nSyntax: meditate break\r\n"
        if not arg:
            ch.send(syntax)
            return
        if arg.lower() == "expand":
            _expand_mind(ch)
            return
        if arg.lower() == "break":
            _break_mind_link(ch)
            return

        obj = get_obj_in_list_vis(ch, SearchTarget(arg), g.room_contents_slot(ch.in_room) or IdList())
        if obj is None:
            ch.send(syntax)
            return
        if obj.item_number == obj_vnum(79):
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

        act("@cYou close your eyes and concentrate, lifting $p@c with your ki.@n", ch, obj, to=To.ACTOR)
        act("@c$n closes $s eyes and lifts $p@c with $s ki.@n", ch, obj)

        tier = _GRAVITIES.get(gravity)
        bonus = _roll(g, tier.mind_lo, tier.mind_hi) if tier is not None else 0
        bonus += (weight + 1) // 500 + 1
        bonus = _challenge(ch, bonus, cost, ch.maximum_ki(), "The object weight and gravity are", "....")
        if ch.at_soft_cap(1, 1.0):
            bonus = 0
        bonus = _place_bonus(ch, bonus, 1)
        if bonus != 1 and ch.race is Race.DEMON and rand_number(g, 1, 100) >= 80:
            ch.send(f"Your spirit magnifies the strength of your body! @D[@G+{add_commas(bonus // 2)}@D]@n\r\n")
            ch.gain_base_power_level(bonus // 2, False)
        bonus += ch.total_level() // 20
        if ch.race is Race.NAMEK:
            bonus += bonus // 2
        if ch.has_bonus(BonusTrait.LONER):
            bonus = int(bonus + bonus * 0.1)
        ch.send(f"You feel your spirit grow stronger @D[@G+{add_commas(bonus)}@D]@n.\r\n")
        ch.gain_base_ki(bonus, True)
        _exercise_wait(ch, gravity)
        ch.lose_ki(cost, 0)


class CmdTeach(Command):
    names = (Name("teach", "teac"),)
    priority = 20
    min_position = Position.STANDING

    def execute(self) -> None:
        do_teach(self.ch, self.args)
