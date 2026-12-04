"""What an attack is told as."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, NamedTuple

from dbat.combat.kinds import HitSpot
from dbat.net.messages import act_msgs

__all__ = ["NO_MSGS", "AttackText", "Landing"]

NO_MSGS: Final = act_msgs()


class Landing(NamedTuple):
    """A place an attack can land: what it counts as, and how it is told."""

    spot: HitSpot
    msgs: act_msgs


@dataclass(slots=True, frozen=True, eq=False, kw_only=True)
class AttackText:
    parry: act_msgs = NO_MSGS
    block: act_msgs = NO_MSGS
    dodge: act_msgs = NO_MSGS
    miss: act_msgs = NO_MSGS  # when the victim could have avoided it
    miss_spent: act_msgs | None = None  # when they had no stamina left to; none for as any miss
    landings: tuple[Landing, ...] = ()  # by roll_place()'s place, from 1
    at_object: tuple[str, str] = ("", "")  # to the attacker, to the room
    at_object_hidden: bool = False  # ... not to those who can't see the attacker

    @property
    def spent(self) -> act_msgs:
        return self.miss_spent if self.miss_spent is not None else self.miss
