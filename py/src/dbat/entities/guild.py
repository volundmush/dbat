"""A guild, as libs/dbat/include/dbat/guild.hpp's guild_data."""

from __future__ import annotations

from dataclasses import dataclass, field

from dbat.consts import TradeFlag
from dbat.entities.entity import Entity
from dbat.vnum import guild_vnum, mob_vnum

__all__ = ["Guild"]


@dataclass(slots=True, eq=False)
class Guild(Entity):
    """dbat/guild.hpp"""

    vnum: guild_vnum = guild_vnum(0)
    skills: list[bool] = field(default_factory=lambda: [False] * 600)
    charge: float = 0.0
    no_such_skill: str = ""
    not_enough_gold: str = ""
    minlvl: int = 0
    gm: mob_vnum | None = mob_vnum(0)
    with_who: TradeFlag = field(default_factory=lambda: TradeFlag(0))
    open: int = 0
    close: int = 0
    func: object | None = None
    feats: list[bool] = field(default_factory=lambda: [False] * 252)
