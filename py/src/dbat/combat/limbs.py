"""Limbs hurt and destroyed."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dbat.consts import PlayerFlag
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import ActMessages
from dbat.util.rng import axion_dice, rand_number

if TYPE_CHECKING:
    from dbat.combat.hit import Hit
from dbat.combat.corpse import Severed
from dbat.util.asserts import nn
lazy from dbat.combat.corpse import leave_part

__all__ = ["hurt_limb"]

# The limbs an attack can hurt, left first
_ARMS: Final = (Severed.LEFT_ARM, Severed.RIGHT_ARM)
_LEGS: Final = (Severed.LEFT_LEG, Severed.RIGHT_LEG)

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
    for part in _LEGS if hit.leg else _ARMS:
        limb, name = nn(part.limb), part.label
        if vict.limb(limb) <= 0:
            continue
        if vict.limb(limb) - hurt <= 0:
            does = "@YDESTROYS"
            hit.tell(
                ActMessages(
                    f"@RYour attack {does} @r$N's@R {name}!@n",
                    f"@r$n's@R attack {does}@R YOUR {name}!@n",
                    f"@r$n's@R attack {does} @r$N's@R {name}!@n",
                    True,
                )
            )
            vict.set_limb(limb, 0)
            if has_flag(vict, PlayerFlag.THANDW):
                set_flag(vict, PlayerFlag.THANDW, False)
            leave_part(vict, part)  # its cybernetic flag goes with it
            return
        vict.set_limb(limb, vict.limb(limb) - hurt)
        hit.tell(
            ActMessages(
                f"@RYour attack hurts @r$N's@R {name}!@n",
                f"@r$n's@R attack hurts YOUR {name}!@n",
                f"@r$n's@R attack hurts @r$N's@R {name}!@n",
                True,
            )
        )
        return
