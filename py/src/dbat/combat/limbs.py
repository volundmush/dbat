"""Limbs hurt and destroyed."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dbat.consts import Limb, PlayerFlag
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act_msgs
from dbat.util.rng import axion_dice, rand_number

if TYPE_CHECKING:
    from dbat.combat.hit import Hit
lazy from dbat.combat.corpse import Severed, leave_part

__all__ = ["hurt_limb"]

# The limbs an attack can hurt, left first: (limb, the flag checked, the flag cleared, name). (quirk: the right arm
# checks the left's flag, and both legs check and clear the left's)
_ARMS: Final = (
    (Limb.LEFT_ARM, PlayerFlag.CLARM, PlayerFlag.CLARM, "left arm"),
    (Limb.RIGHT_ARM, PlayerFlag.CLARM, PlayerFlag.CRARM, "right arm"),
)
_LEGS: Final = (
    (Limb.LEFT_LEG, PlayerFlag.CLLEG, PlayerFlag.CLLEG, "left leg"),
    (Limb.RIGHT_LEG, PlayerFlag.CLLEG, PlayerFlag.CLLEG, "right leg"),
)

# How badly a hit of more than this share of the victim's power level hurts: (the share, from, to)
_HURTS: Final = ((0.5, 25, 40), (0.25, 15, 24), (0.10, 8, 14), (0.05, 4, 7))

# What armor of more than this takes off that
_PADDING: Final = ((50000, 5), (40000, 4), (30000, 3), (20000, 2), (10000, 1))


def hurt_limb(hit: Hit) -> None:
    """The first of the victim's arms, or legs, that is there is hurt, or destroyed (a player's, not in sparring)."""
    g, vict = hit.world, hit.victim
    if vict.is_npc() or hit.limb_chance > axion_dice(g, 100):
        return
    power = vict.effective_maximum_power_level()
    low, high = next(((low, high) for share, low, high in _HURTS if hit.damage > power * share), (1, 3))
    hurt = rand_number(g, low, high)
    padding = next((less for over, less in _PADDING if vict.armor > over), None)
    if padding is not None:
        hurt -= padding
    elif vict.armor > 5000:
        hurt -= rand_number(g, 0, 1)
    if hurt <= 0 or hit.attacker.is_sparring():
        return
    for limb, checked, cleared, name in _LEGS if hit.leg else _ARMS:
        if vict.limb(limb) - hurt <= 0:  # quirk: one already gone is destroyed again
            does = "@YDESTROYS"
            hit.tell(
                act_msgs(
                    f"@RYour attack {does} @r$N's@R {name}!@n",
                    f"@r$n's@R attack {does}@R YOUR {name}!@n",
                    f"@r$n's@R attack {does} @r$N's@R {name}!@n",
                    True,
                )
            )
            vict.set_limb(limb, 0)
            if has_flag(vict, PlayerFlag.THANDW):
                set_flag(vict, PlayerFlag.THANDW, False)
            if has_flag(vict, checked):
                set_flag(vict, cleared, False)
            leave_part(vict, Severed.LEFT_ARM)  # quirk: the left arm, whichever limb it was
            return
        if vict.limb(limb) > 0:
            vict.set_limb(limb, vict.limb(limb) - hurt)
            hit.tell(
                act_msgs(
                    f"@RYour attack hurts @r$N's@R {name}!@n",
                    f"@r$n's@R attack hurts YOUR {name}!@n",
                    f"@r$n's@R attack hurts @r$N's@R {name}!@n",
                    True,
                )
            )
            return
