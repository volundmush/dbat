"""The transformations, as libs/dbat/src/systems/transformations.cpp: the base form and oozaru. (The races' own
tables are in dbat.systems.races, as they are in races.cpp.)"""

from __future__ import annotations

from dbat.consts import player_flag
from dbat.structs import transform_bonus

__all__ = ["base_form", "oozaru_form"]

base_form = transform_bonus(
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

oozaru_form = transform_bonus(
    bonus=10000,
    mult=2.0,
    drain=0.0,
    flag=player_flag.oozaru,
    rpp_cost=0,
    requires_pl=0,
    name="@ROozaru@n",
    msg_transform_self="@WYou howl as the power of the full moon washes over you! Your body grows massive amounts of "
    "hair, your face pushes out into a muzzle, and your tail grows back if it was missing. You are now the @RGreat "
    "@ROozaru@W!@n",
    msg_transform_others="@C$n@W howls as a wave of power washes over $m! $s body grows massive amounts of hair, $s "
    "face pushes out into a muzzle, and $s tail grows back if it was missing. $e is now the @RGreat @ROozaru@W!@n",
)
