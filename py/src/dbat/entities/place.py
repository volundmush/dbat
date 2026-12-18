"""What a place is, a Room or a Tile in an Area (PYTHON_PORT.md, "Places"): what a Location's `place` is.

Code that only needs what both answer takes a Place; code that needs a real Room (its number, its triggers, its zone's
resets, the editors) takes `location.room`, which is None for a tile."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from dbat.consts import ItemType, RoomFlag, Sector, Sun
from dbat.vnum import obj_vnum

if TYPE_CHECKING:
    from dbat.entities.areas import Tile
    from dbat.entities.components import Occupants, RoomInventory
    from dbat.entities.room import Room
lazy from dbat.entities.components import Occupants, RoomInventory

__all__ = ["Place", "PlaceBehaviour"]


type Place = Room | Tile


class PlaceBehaviour:
    """What a Room and a Tile do alike, from the fields they both have."""

    __slots__ = ()

    @property
    def inventory(self) -> RoomInventory:
        """What lies here."""
        return RoomInventory(cast("Place", self))

    @property
    def occupants(self) -> Occupants:
        """Who is here."""
        return Occupants(cast("Place", self))

    def cooking_fire(self) -> int:
        """A campfire here (1), or the grill (2, object 19093): the last of them found, newest first."""
        me = cast("Place", self)
        found = 0
        for id_ in me.contents.ids():
            obj = me.world.objects.find(id_)
            if obj is None:
                continue
            if obj.type_flag == ItemType.CAMPFIRE:
                found = 1
            elif obj.item_number == obj_vnum(19093):
                found = 2
        return found

    def is_dark(self) -> bool:
        me = cast("Place", self)
        if me.light:
            return False
        if me.cooking_fire():
            return False
        flags = me.room_flags
        if RoomFlag.NOINSTANT in flags:
            return RoomFlag.DARK in flags
        if RoomFlag.DARK in flags:
            return True
        if RoomFlag.INDOORS in flags:
            return False
        if me.sector_type in (Sector.INSIDE, Sector.CITY, Sector.IMPORTANT, Sector.SHOP, Sector.SPACE):
            return False
        return me.world.weather_info.sunlight in (Sun.SET, Sun.DARK)

    def is_light(self) -> bool:
        return not self.is_dark()

    def is_sunken(self) -> bool:
        """Under water: a mystical cube of it, or the sector."""
        me = cast("Place", self)
        return me.geffect < 0 or me.sector_type == Sector.UNDERWATER

    def player_count(self) -> int:
        """How many players are here."""
        return sum(1 for ch in cast("Place", self).occupants if not ch.is_npc())
