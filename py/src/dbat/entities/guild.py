"""A guild, as libs/dbat/include/dbat/guild.hpp's guild_data."""

from __future__ import annotations

from dataclasses import dataclass, field

from dbat.consts import TradeFlag
from dbat.entities.entity import Entity
from dbat.skills import Skill
from dbat.value_semantics import assign
from dbat.vnum import guild_vnum, mob_vnum

__all__ = ["Guild"]


@dataclass(slots=True, eq=False)
class Guild(Entity):
    """dbat/guild.hpp"""

    vnum: guild_vnum = guild_vnum(0)
    skills: set[Skill] = field(default_factory=lambda: set())
    charge: float = 0.0
    no_such_skill: str = ""
    not_enough_gold: str = ""
    minlvl: int = 0
    gm: mob_vnum | None = mob_vnum(0)
    with_who: TradeFlag = field(default_factory=lambda: TradeFlag(0))
    open: int = 0
    close: int = 0
    func: object | None = None
    feats: set[int] = field(default_factory=lambda: set())

    def teaches(self, skill: Skill) -> bool:
        return skill in self.skills

    def set_teaches(self, skill: Skill, yes: bool) -> None:
        (self.skills.add if yes else self.skills.discard)(skill)

    def teaches_feat(self, feat: int) -> bool:
        return feat in self.feats

    def set_teaches_feat(self, feat: int, yes: bool) -> None:
        (self.feats.add if yes else self.feats.discard)(feat)

    def copy_from(self, other: Guild) -> None:
        """Every field of other (but its world), as an editor copies one in or out; the special procedure shared."""
        assign(self, other, pointers=frozenset({"func"}))
