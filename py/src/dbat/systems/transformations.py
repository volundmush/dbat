"""The transformations, as libs/dbat/src/systems/transformations.cpp: the base form and oozaru. (The races' own
tables are in dbat.systems.races, as they are in races.cpp.)"""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import PlayerFlag

__all__ = ["TransformBonus", "base_form", "oozaru_form"]


@dataclass(slots=True, eq=False)
class TransformBonus:
    """dbat/transformations.hpp"""

    bonus: int = 0
    mult: float = 0.0
    drain: float = 0.0
    flag: PlayerFlag | None = None
    rpp_cost: int = 0
    requires_pl: int = 0
    name: str = ""
    msg_transform_self: str = ""
    msg_transform_others: str = ""


base_form = TransformBonus(
    bonus=0,
    mult=1.0,
    drain=0.0,
    flag=None,
    rpp_cost=0,
    requires_pl=0,
    name="base form",
    msg_transform_self="",
    msg_transform_others="",
)

oozaru_form = TransformBonus(
    bonus=10000,
    mult=2.0,
    drain=0.0,
    flag=PlayerFlag.OOZARU,
    rpp_cost=0,
    requires_pl=0,
    name="@ROozaru@n",
    msg_transform_self="@WYou howl as the power of the full moon washes over you! Your body grows massive amounts of "
    "hair, your face pushes out into a muzzle, and your tail grows back if it was missing. You are now the @RGreat "
    "@ROozaru@W!@n",
    msg_transform_others="@C$n@W howls as a wave of power washes over $m! $s body grows massive amounts of hair, $s "
    "face pushes out into a muzzle, and $s tail grows back if it was missing. $e is now the @RGreat @ROozaru@W!@n",
)
