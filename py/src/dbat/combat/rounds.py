"""Rounds: what happens to each character every second, fighting or not.

fight_rounds() takes each through steps in order (as combat.hit does a hit): each step does something about it, or ends
the round there, by returning True."""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from dbat.combat.balance import balance_roll
from dbat.combat.fighting import regrow_limbs, stop_fighting
from dbat.combat.hit import Hit
from dbat.combat.kinds import Hold
from dbat.combat.mob_ai import mob_acts
from dbat.combat.powering import charge, charge_broken, charge_fades, form_upkeep, power_up
from dbat.consts import AffFlag, BonusTrait, MobFlag, Mutation, PlayerFlag, Position
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import ActMessages, To, act, act_triple
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.rng import axion_dice, rand_number
lazy from dbat.combat.rewards import lessons_on
lazy from dbat.commands.offense.general import CmdFlee
lazy from dbat.commands.offense.spiral import SpiralBlast
lazy from dbat.commands.other.grapple import CmdEscape

__all__ = ["fight_rounds"]

type Step = Callable[[Character], bool | None]


def fight_rounds(g: GameWorld) -> None:
    for ch in g.each_character():
        for step in ROUND_STEPS:
            if step(ch):
                break


# ---- before anything else ----


def ready(ch: Character) -> None:
    if ch.position == Position.FIGHTING:
        ch.position = Position.STANDING


def spiral(ch: Character) -> None:
    if has_flag(ch, PlayerFlag.SPIRAL):
        SpiralBlast.fire(ch, None, ch.skill(Skill.SPIRAL_COMET))


def mob_cools_down(ch: Character) -> bool:
    if not ch.is_npc() or ch.cooldown <= 0:
        return False
    ch.cooldown -= 1
    if rand_number(ch.world, 1, 2) == 2 and ch.cooldown > 0:
        ch.cooldown -= 1
    return ch.cooldown > 0


def mob_powers_up(ch: Character) -> None:
    if not ch.is_npc() or not has_flag(ch, MobFlag.POWERUP) or axion_dice(ch.world, 0) < 90:
        return
    power, most = ch.current_power_level(), ch.effective_maximum_power_level()
    if power >= most:
        told = (
            "@g$n@ finishes powering up as $s aura flashes brightly filling the entire area briefly with its light!@n"
        )
        more = None
    elif power >= most // 2:
        told = "@g$n@G continues powering up as torrents of energy crackle within $s aura.@n"
        more = 0.1
    elif power > most // 4:
        told = "@g$n@G powers up as a steady aura around $s body grow brighter.@n"
        more = 0.125
    elif power > 0:
        told = "@g$n@G powers up, as a weak aura flickers around $s body.@n"
        more = 0.2
    else:
        return
    act(told, ch)
    if more is not None:
        ch.gain_health_percent(more, True)
    else:
        ch.restore_health(False)
        set_flag(ch, MobFlag.POWERUP, False)


def frozen_mob(ch: Character) -> bool:
    return ch.is_npc() and has_flag(ch, AffFlag.FROZEN)


def idle(ch: Character) -> bool:
    return (
        ch.grappling is None
        and ch.grappled is None
        and ch.fighting is None
        and not has_flag(ch, PlayerFlag.CHARGE)
        and not has_flag(ch, PlayerFlag.POWERUP)
        and ch.charge <= 0
        and not ch.is_transformed()
    )


# ---- the fight ----


def parted(ch: Character) -> None:
    foe = ch.fighting
    if foe is not None and foe.location != ch.location:
        stop_fighting(foe)
        stop_fighting(ch)


def lets_go_of_dragged(ch: Character) -> None:
    dragged = ch.drag
    if ch.fighting is None or dragged is None:
        return
    act("@WYou are forced to stop dragging @C$N@W!@n", ch, vict=dragged, to=To.ACTOR)
    act("@C$n@W is forced to stop dragging @c$N@W!@n", ch, vict=dragged)
    dragged.dragged = None
    ch.drag = None


def life_force(ch: Character) -> None:
    """Life force keeps up whoever asked it to, once they're hurt enough."""
    if (
        ch.lifeperc <= 0
        or ch.health >= ch.lifeperc / 100
        or ch.current_life_force() <= 0
        or ch.race is Race.ANDROID
        or rand_number(ch.world, 1, 15) < 14
    ):
        return
    most = ch.maximum_life_force()
    healing = has_flag(ch, AffFlag.HEALGLOW)
    kanassan = ch.race is Race.KANASSAN
    if ch.current_life_force() >= most * 0.05 or healing or (kanassan and ch.current_life_force() >= most * 0.03):
        regenerates = ch.has_mutation(Mutation.CELL_REGENERATION)
        cost = 0.05
        if ch.has_bonus(BonusTrait.DIEHARD):
            refill = 0.17 if regenerates else 0.1
        elif regenerates:
            refill = 0.12
        elif kanassan:
            cost = refill = 0.03
        else:
            refill = 0.05
        ch.gain_health(int(most * refill), True)
        if not healing:
            ch.lose_life_force(int(most * cost), 0)
    else:
        ch.gain_health(ch.current_life_force(), True)
        ch.lose_life_force_percent(2, -1)
    ch.send("@YYour life force has kept you strong@n!\r\n")


_BETTER_POSITION: Final = ActMessages(
    "@YYou struggle to gain a better position than @y$N@Y and succeed!@n",
    "@y$n@Y struggles to gain a better position than you and succeeds!@n",
    "@y$n@Y struggles to gain a better position than @y$N@Y and succeeds!@n",
    True,
)


def advantage(ch: Character) -> None:
    """Good balance wins an advantageous position, and bad loses it."""
    g = ch.world
    if has_flag(ch, AffFlag.POSITION):
        if balance_roll(ch) < axion_dice(g, -30) or ch.position < Position.STANDING:
            act("@YYou are moved out of your position!@n", ch, to=To.ACTOR)
            act("@y$n@Y is moved out of $s position!@n", ch)
            set_flag(ch, AffFlag.POSITION, False)
        return
    if balance_roll(ch) <= axion_dice(g, 0) or rand_number(g, 1, 10) < 7:
        return
    foe = ch.fighting
    if foe is None:
        return
    if not has_flag(foe, AffFlag.POSITION):
        act("@YYou manage to move into an advantageous position!@n", ch, to=To.ACTOR)
        act("@y$n@Y manages to move into an advantageous position!@n", ch)
        set_flag(ch, AffFlag.POSITION, True)
    elif balance_roll(ch) > balance_roll(foe):
        act_triple(_BETTER_POSITION, ch, None, foe)
        set_flag(foe, AffFlag.POSITION, False)
        set_flag(ch, AffFlag.POSITION, True)


_CHOKES: Final = ActMessages("@WYou choke @C$N@W!@n", "@C$n@W chokes YOU@W!@n", "@C$n@W chokes @c$N@W!@n", True)
_CHOKES_OUT: Final = ActMessages(
    "@WYou choke @C$N@W, and $E passes out!@n",
    "@C$n@W chokes YOU@W, and you pass out!@n",
    "@C$n@W chokes @c$N@W, and $E passes out!@n",
    True,
)
_CRUSHES: Final = ActMessages(
    "@WYou crush @C$N@W some more!@n", "@C$n@W crushes YOU@W some more!@n", "@C$n@W crushes @c$N@W some more!@n", True
)


def hold_tightens(ch: Character) -> None:
    g, held = ch.world, ch.grappling
    if held is None:
        return
    if ch.hold is Hold.CHOKE:
        if rand_number(g, 1, 11) < 8:
            return
        if held.current_stamina() >= held.maximum_stamina() // 8:
            act_triple(_CHOKES, ch, None, held)
            held.lose_stamina(held.maximum_stamina() // 8, 0)
        else:
            act_triple(_CHOKES_OUT, ch, None, held)
            set_flag(held, AffFlag.KNOCKED, True)
            held.position = Position.SLEEPING
            ch.release_held()
    elif ch.hold is Hold.WRAP and rand_number(g, 1, 12) >= 8:
        act_triple(_CRUSHES, ch, None, held)
        Hit(ch, held, int(ch.aff_abils.str * (10 + ch.effective_maximum_power_level() * 0.005))).deal()


def told_to_escape(ch: Character) -> None:
    if ch.grappled is not None and rand_number(ch.world, 1, 2) == 2:
        ch.send("@CTry 'escape' to break free from the hold!@n\r\n")


def fury(ch: Character) -> None:
    if ch.race is not Race.HALFBREED or not has_flag(ch, PlayerFlag.FURY):
        return
    ch.rage_meter += 1
    if ch.rage_meter >= 1000:
        ch.gain_health_percent(0.15, True)
        ch.gain_ki_percent(0.15, True)
        ch.gain_stamina_percent(0.15, True)
        ch.send("Your fury has called forth more of your hidden power and you feel better!\r\n")


def form(ch: Character) -> None:
    if not ch.is_npc() and ch.is_transformed() and ch.race is not Race.ICER and ch.is_non_powerup_race():
        form_upkeep(ch)


def _spars_to_the_end(mob: Character) -> bool:
    """With combat lessons on, a mob of the people races sparring with one who spars too doesn't run when it's hurt:
    the spar ends with it knocked out or admitting defeat. A beast doesn't understand sparring, and runs."""
    foe = mob.fighting
    return lessons_on(mob) and mob.race.people and mob.is_sparring() and foe is not None and foe.is_sparring()


def wimps_out(ch: Character) -> None:
    """A player below the power level they set flees, and so may a mob at a tenth of its."""
    if ch.fighting is None:
        return
    power = ch.current_power_level()
    if not ch.is_npc():
        if ch.wimp_level and 0 < power < ch.wimp_level:
            ch.send("You wimp out, and attempt to flee!\r\n")
            CmdFlee.run(ch)
    elif (
        0 < power < ch.effective_maximum_power_level() // 10
        and not has_flag(ch, MobFlag.SENTINEL)
        and not _spars_to_the_end(ch)
        and rand_number(ch.world, 1, 30) >= 25
        and ch.position > Position.SITTING
    ):
        CmdFlee.run(ch)


# ---- what heals, and what wears off ----


def limbs_regrow(ch: Character) -> None:
    if ch.has_mutation(Mutation.LIMB_REGENERATION) and rand_number(ch.world, 1, 200) >= 175:
        regrow_limbs(ch)


def disguise_slips(ch: Character) -> None:
    if (
        not ch.is_npc()
        and has_flag(ch, PlayerFlag.DISGUISED)
        and ch.fighting is not None
        and ch.skill(Skill.DISGUISE) < rand_number(ch.world, 1, 125)
    ):
        ch.send("Your disguise comes off because of your swift movements!\r\n")
        set_flag(ch, PlayerFlag.DISGUISED, False)
        act("@W$n's@W disguise comes off because of $s swift movements!@n", ch, hide_invisible=False)


def mob_sees_again(ch: Character) -> None:
    if ch.is_npc() and has_flag(ch, AffFlag.BLIND) and rand_number(ch.world, 1, 200) >= 190:
        act("@W$n@W is no longer blind.@n", ch, hide_invisible=False)
        set_flag(ch, AffFlag.BLIND, False)


def comes_round(ch: Character) -> None:
    if not has_flag(ch, AffFlag.KNOCKED) or rand_number(ch.world, 1, 200) < 195:
        return
    ch.cure_knockout(True)
    if ch.is_npc() and rand_number(ch.world, 1, 20) >= 12:
        act("@W$n@W stands up.@n", ch, hide_invisible=False)
        ch.position = Position.STANDING


# ---- what they do ----


def linkdead_flees(ch: Character) -> None:
    if (
        not ch.is_npc()
        and ch.desc is None
        and ch.position > Position.STUNNED
        and not has_flag(ch, AffFlag.FROZEN)
        and ch.fighting is not None
    ):
        CmdFlee.run(ch)


def mob_escapes(ch: Character) -> bool:
    if not ch.is_npc() or ch.grappled is None or has_flag(ch, MobFlag.DUMMY) or rand_number(ch.world, 1, 5) < 4:
        return False
    CmdEscape.run(ch)
    return True


def mob_fights(ch: Character) -> bool:
    return ch.fighting is not None and ch.is_npc() and not has_flag(ch, MobFlag.DUMMY) and mob_acts(ch)


def powers_up(ch: Character) -> None:
    if ch.position <= Position.RESTING and has_flag(ch, PlayerFlag.POWERUP):
        set_flag(ch, PlayerFlag.POWERUP, False)
    if ch.barrier > 0:
        ch.improve_skill(Skill.BARRIER, 0)
    if has_flag(ch, PlayerFlag.POWERUP) and rand_number(ch.world, 1, 3) == 3:
        power_up(ch)


def concentrates(ch: Character) -> None:
    if ch.charge >= ch.maximum_ki() // 2:
        ch.improve_skill(Skill.CONCENTRATION, 1)


def charges(ch: Character) -> None:
    if has_flag(ch, PlayerFlag.CHARGE):
        charge(ch)


ROUND_STEPS: Final[tuple[Step, ...]] = (
    ready, spiral, mob_cools_down, mob_powers_up, frozen_mob, idle,
    parted, lets_go_of_dragged, life_force, advantage, hold_tightens, told_to_escape, fury, form, wimps_out,
    limbs_regrow, disguise_slips, mob_sees_again, comes_round,
    linkdead_flees, mob_escapes, mob_fights, powers_up, charge_broken, concentrates, charge_fades, charges,
)  # fmt: skip
