"""What ki does between blows: powering up, charging, letting a charge go, and what forms cost."""

from __future__ import annotations

from typing import Final

from dbat.combat.arith import tier
from dbat.consts import BonusTrait, FightPreference, PlayerFlag, Position, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.systems.races import race_current_trans_tier
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas
lazy from dbat.commands.other.abilities import CmdKaioken, CmdTransform
lazy from dbat.systems.broadcast import send_to_scouter, send_to_sense, send_to_worlds

__all__ = ["charge", "charge_broken", "charge_fades", "form_upkeep", "power_up"]


def _room_sees(ch: Character, text: str) -> None:
    act(ch.world, text, True, ch, None, None, act_target(act_to.room))


# ---- forms ----


def form_upkeep(ch: Character) -> None:
    """A transformed player's form costs stamina, and runs out with it."""
    if ch.current_stamina() < ch.maximum_stamina() // 60 and not (
        race_current_trans_tier(ch) == 1 and has_flag(ch, PlayerFlag.FPSSJ)
    ):
        act(ch.world, "@mExhausted of stamina, your body forcibly reverts from its form.@n", True, ch, None, None,
            act_target(act_to.actor))  # fmt: skip
        _room_sees(ch, "@C$n @wbreathing heavily, reverts from $s form, returning to normal.@n")
        if ch.kaioken < 1:  # quirk: it is those who aren't using the kaioken that stop
            CmdKaioken.run(ch, "0")
        CmdTransform.run(ch, "revert")
    share = _form_cost(ch)
    if share:
        ch.lose_stamina(ch.maximum_stamina() // share, 0)


def _form_cost(ch: Character) -> int:
    """A 1/this share of their max stamina a round; 0 for none. (quirk: one they can't afford is free, or what another
    form costs)"""
    stamina, most = ch.current_stamina(), ch.maximum_stamina()
    strong = ch.race is Race.SAIYAN and ch.current_life_force() >= ch.maximum_life_force() * 0.7

    def in_form(form: PlayerFlag, share: int) -> bool:
        return stamina >= most // share and has_flag(ch, form)

    if in_form(PlayerFlag.TRANS1, 800):
        if has_flag(ch, PlayerFlag.FPSSJ):
            return 0
        return 900 if strong else 800
    if in_form(PlayerFlag.TRANS2, 600) and ch.race not in (Race.KONATSU, Race.KAI, Race.NAMEK):
        return 700 if strong else 600
    if in_form(PlayerFlag.TRANS2, 500):
        return 500
    if in_form(PlayerFlag.TRANS3, 400) and ch.race is not Race.SAIYAN:
        return 400
    if in_form(PlayerFlag.TRANS3, 250):
        return 300 if strong else 250
    if in_form(PlayerFlag.TRANS4, 200) and ch.race is not Race.SAIYAN:
        return 200
    if in_form(PlayerFlag.TRANS4, 170):
        return 240 if strong else 170
    return 0


# ---- powering up ----

# The ground's answer to a powerup, by the max PL under which it comes
_SIGHTS: Final = (
    (
        50000,
        "@RYou continue to powerup, as wind billows out from around you!@n",
        "@R$n continues to powerup, as wind billows out from around $m!@n",
    ),
    (
        500000,
        "@RYou continue to powerup, as the ground splits beneath you!@n",
        "@R$n continues to powerup, as the ground splits beneath $m!@n",
    ),
    (
        5000000,
        "@RYou continue to powerup, as the ground shudders and splits beneath you!@n",
        "@R$n continues to powerup, as the ground shudders and splits beneath $m!@n",
    ),
    (
        50000000,
        "@RYou continue to powerup, as a huge depression forms beneath you!@n",
        "@R$n continues to powerup, as a huge depression forms beneath $m!@n",
    ),
    (
        100000000,
        "@RYou continue to powerup, as the entire area quakes around you!@n",
        "@R$n continues to powerup, as the entire area quakes around $m!@n",
    ),
    (
        300000000,
        "@RYou continue to powerup, as huge chunks of ground are ripped apart beneath you!@n",
        "@R$n continues to powerup, as huge chunks of ground are ripped apart beanth $m!@n",
    ),
)
_GREATEST_SIGHT: Final = (
    "@RYou continue to powerup, as the very air around you crackles and burns!@n",
    "@R$n continues to powerup, as the very air around $m crackles and burns!@n",
)


def power_up(ch: Character) -> None:
    """A round of it: PL up, ki down, and stopping at the top or when the ki runs out."""
    ki_fighter = ch.preference == FightPreference.KI

    def cost() -> float:
        """The least ki it takes, and at the top costs."""
        return ch.maximum_ki() * 0.0375 + 1 if ki_fighter else ch.maximum_ki() // 20

    if ch.current_power_level() >= ch.effective_maximum_power_level() and ch.current_ki() >= cost():
        if ki_fighter or ch.current_ki() >= ch.maximum_ki() * 0.5:
            ch.gain_stamina(int(ch.maximum_stamina() * 0.02), True)
        least = cost()
        ch.restore_health(False)
        ch.lose_ki(int(least), 0)
        ch.dispel_ash()
        _stop(ch, "@RYou have reached your maximum!@n")
    if ch.current_ki() < cost():
        ch.lose_ki(int(cost()), 0)
        _stop(ch, "@RYou have run out of ki.@n")
    if ch.current_power_level() < ch.effective_maximum_power_level() and ch.current_ki() >= cost():
        _rise(ch, int(ch.maximum_ki() * 0.0375) if ki_fighter else ch.maximum_ki() // 20)


def _stop(ch: Character, why: str) -> None:
    """ch stops powering up: the messages, and the scouters' last reading."""
    g = ch.world
    act(g, why, True, ch, None, None, act_target(act_to.actor))
    _room_sees(ch, "@R$n stops powering up in a flash of light!@n")
    send_to_sense(g, 0, "You sense someone stop powering up", ch)
    reading = str_format("@D[@GBlip@D]@r Rising Powerlevel Final@D: [@Y{}@D]", add_commas(ch.current_power_level()))
    send_to_scouter(g, reading, ch, 1, 0)
    set_flag(ch, PlayerFlag.POWERUP, False)


def _rise(ch: Character, cost: int) -> None:
    g = ch.world
    ch.gain_health_percent(0.1, True)
    ch.lose_ki(cost, 0)
    if ch.current_ki() >= ch.maximum_ki() * 0.5:
        ch.gain_stamina(int(ch.maximum_stamina() * 0.02), True)
    power = ch.effective_maximum_power_level()
    to_char, to_room = next(((a, r) for under, a, r in _SIGHTS if power < under), _GREATEST_SIGHT)
    act(g, to_char, True, ch, None, None, act_target(act_to.actor))
    _room_sees(ch, to_room)
    send_to_sense(g, 0, "You sense someone powering up", ch)
    send_to_worlds(g, ch)
    reading = str_format("@D[@GBlip@D]@r Rising Powerlevel Detected@D: [@Y{}@D]", add_commas(ch.current_power_level()))
    send_to_scouter(g, reading, ch, 1, 0)
    ch.dispel_ash()


# ---- charging ----

_LET_GO: Final = (
    "$n@w's aura disappears.@n", "$n@w's aura fades.@n", "$n@w's aura flickers brightly before disappearing.@n",
)  # fmt: skip
_FADES: Final = (
    "$n@w's aura flickers weakly.@n", "$n@w's aura sheds energy.@n",
    "$n@w's aura flickers brightly before growing dimmer.@n",
)  # fmt: skip
_GROWS: Final = (
    (
        "$n@w's aura ripples magnificantly while growing brighter!@n",
        "Your aura grows bright as you charge more ki.\r\n",
    ),
    ("$n@w's aura ripples with power as it grows larger!@n", "Your aura ripples with power as you charge more ki.\r\n"),
    ("$n@w's aura throws sparks off violently!.@n", "Your aura throws sparks off violently as you charge more ki.\r\n"),
)


def charge_broken(ch: Character) -> None:
    """Lying down, or an unfocused mind, lets a charge go."""
    if ch.position in (Position.SLEEPING, Position.RESTING) and (has_flag(ch, PlayerFlag.CHARGE) or ch.charge >= 1):
        _let_go(ch, "You stop charging and release all your pent up energy!\r\n")
    if has_flag(ch, PlayerFlag.CHARGE) and ch.has_bonus(BonusTrait.UNFOCUSED) and rand_number(ch.world, 1, 80) >= 70:
        _let_go(ch, "You lose concentration due to your unfocused mind and release your charged energy!\r\n")


def _let_go(ch: Character, why: str) -> None:
    ch.send(why)
    _room_sees(ch, _LET_GO[rand_number(ch.world, 1, 3) - 1])
    set_flag(ch, PlayerFlag.CHARGE, False)
    ch.gain_ki(ch.charge, True)
    ch.charge = 0
    ch.chargeto = 0


def charge_fades(ch: Character) -> None:
    """A charge that isn't kept up, or used, is lost little by little."""
    if (
        has_flag(ch, PlayerFlag.CHARGE)
        or rand_number(ch.world, 1, 40) < 38
        or ch.fighting is not None
        or (ch.preference == FightPreference.KI and ch.charge <= ch.maximum_ki() * 0.1)
    ):
        return
    if ch.charge >= ch.maximum_ki() // 100:
        ch.send("You lose some of your energy slowly.\r\n")
        _room_sees(ch, _FADES[rand_number(ch.world, 1, 3) - 1])
        ch.charge -= ch.charge // 20
    elif ch.charge != 0:
        ch.send("Your charged energy is completely gone as your aura fades.\r\n")
        _room_sees(ch, "$n@w's aura fades away dimmly.@n")
        ch.charge = 0


def charge(ch: Character) -> None:
    """A round of charging ki, as much of it as their concentration puts in."""
    percent = tier(ch.skill(Skill.CONCENTRATION), ((75, 10), (50, 5), (25, 2))) or 1
    if ch.race is Race.MUTANT and percent > 1:
        percent -= 1
    if percent > 1 and ch.preference == FightPreference.HAND_TO_HAND:
        percent = int(percent * 0.5)
    share = (ch.maximum_ki() * 0.01) * percent
    if ch.current_ki() <= 0:
        ch.send("You can not charge anymore, you have charged all your energy!\r\n")
        _room_sees(ch, "$n@w's aura grows calm.@n")
        set_flag(ch, PlayerFlag.CHARGE, False)
        return
    if share >= ch.current_ki():
        ch.send("You have charged the last that you can.\r\n")
        _room_sees(ch, "$n@w's aura @Yflashes@w spectacularly, rushing upwards in torrents!@n")
        ch.charge += ch.current_ki()
        ch.lose_ki_percent(1, 0)
        _charged(ch)
        return
    if ch.charge >= ch.chargeto:
        ch.send("You have already reached the maximum that you wished to charge.\r\n")
        _room_sees(ch, "$n@w's aura burns steadily.@n")
        _charged(ch)
    elif ch.charge + (share + 1) >= ch.chargeto:
        ch.lose_ki(ch.chargeto - ch.charge, 0)
        ch.charge = ch.chargeto
        ch.send("You stop charging as you reach the maximum that you wished to charge.\r\n")
        _room_sees(ch, "$n@w's aura flares up brightly and then burns steadily.@n")
        _charged(ch)
    else:
        ch.lose_ki(int(share + 1), 0)
        ch.charge = int(ch.charge + (share + 1))
        sight, told = _GROWS[rand_number(ch.world, 1, 3) - 1]
        _room_sees(ch, sight)
        ch.send(told)
        if ch.charge >= ch.chargeto:
            ch.charge = ch.chargeto + ch.total_level()
            ch.send("You have finished charging!\r\n")
            _room_sees(ch, "$n@w's aura burns brightly and then evens out.@n")
            _charged(ch)
    if ch.skill(Skill.CONCENTRATION):
        ch.improve_skill(Skill.CONCENTRATION, 1)


def _charged(ch: Character) -> None:
    ch.chargeto = 0
    set_flag(ch, PlayerFlag.CHARGE, False)
