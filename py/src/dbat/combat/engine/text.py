"""What an attack is told as."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, NamedTuple

from dbat.combat.kinds import HitSpot
from dbat.net.messages import ActMessages

__all__ = ["NO_MSGS", "AttackText", "CutText", "Landing", "SeverText"]

NO_MSGS: Final = ActMessages()


class Landing(NamedTuple):
    """A place an attack can land: what it counts as, and how it is told."""

    spot: HitSpot
    msgs: ActMessages


@dataclass(slots=True, frozen=True, eq=False, kw_only=True)
class AttackText:
    parry: ActMessages = NO_MSGS
    block: ActMessages = NO_MSGS
    dodge: ActMessages = NO_MSGS
    miss: ActMessages = NO_MSGS  # when the victim could have avoided it
    miss_spent: ActMessages | None = None  # when they had no stamina left to; none for as any miss
    landings: tuple[Landing, ...] = ()  # by roll_place()'s place, from 1
    at_object: tuple[str, str] = ("", "")  # to the attacker, to the room
    at_object_hidden: bool = False  # ... not to those who can't see the attacker

    @property
    def spent(self) -> ActMessages:
        return self.miss_spent if self.miss_spent is not None else self.miss


@dataclass(slots=True, frozen=True, eq=False)
class CutText:
    """A cut that can kill outright."""

    kills: ActMessages
    regenerates: ActMessages
    beheads: bool = False  # the head comes off


@dataclass(slots=True, frozen=True, eq=False)
class SeverText:
    """A cut that can take off the left or the right of a pair of limbs."""

    left: ActMessages
    right: ActMessages
    told_to_vict: bool = False  # quirk: the third message goes to the victim again rather than to the room
