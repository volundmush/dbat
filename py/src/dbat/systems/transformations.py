"""The transformations, as libs/dbat/src/systems/transformations.cpp: the base form so far. The races' tables
(races.cpp) come with players, who can be in them (P2h)."""

from __future__ import annotations

from dbat.structs import transform_bonus

__all__ = ["base_form"]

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
