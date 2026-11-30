"""A zone and its reset commands, as libs/dbat/include/dbat/zones.hpp's zone_data."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import ZoneFlag
from dbat.entities.entity import Entity
from dbat.vnum import zone_vnum

if TYPE_CHECKING:
    from dbat.structs import reset_com

__all__ = ["Zone"]


@dataclass(slots=True, eq=False)
class Zone(Entity):
    """dbat/zones.hpp"""

    number: zone_vnum = zone_vnum(0)
    name: str = ""
    builders: str = ""
    lifespan: int = 0
    age: int = 0
    bot: int = 0
    top: int = 0
    reset_mode: int = 0
    min_level: int = 0
    max_level: int = 0
    zone_flags: ZoneFlag = field(default_factory=lambda: ZoneFlag(0))
    cmd: list[reset_com] = field(default_factory=lambda: [])
