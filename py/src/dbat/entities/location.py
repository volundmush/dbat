"""Where something is (PYTHON_PORT.md, "Places"). A character's or an object's `location` is always one: NOWHERE, which
tests false, for what is carried, worn, inside something, or on its way.

A Location is a plain value, to keep, compare or use as a key. It only says which place: what there is to know about the
place is looked up when asked. Nowhere, or a room that doesn't exist, gives harmless answers: indoors, no name, no
exits, nobody there. Changing a place is done to its room (`here.room`).

    here = ch.location
    if here.sector_type is Sector.WATER and here.exit(Direction.DOWN) is not None:
        here.send("The water churns.\\r\\n")

`g.at(300)` is the Location of a room by its number, `g.find_location("#R300")` by what someone typed."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Self, cast

from dbat.consts import Direction, RoomFlag, Sector
from dbat.vnum import room_vnum

if TYPE_CHECKING:
    from dbat.entities import Character, Object, Room, Zone
    from dbat.entities.room import Exit
    from dbat.structs import ExtraDescription, GameWorld
lazy from dbat.util.log import mud_log

__all__ = ["NOWHERE", "Location", "read_place"]

_ROOM = re.compile(r"(?:#[Rr])?([0-9]{1,9})")


def read_place(word: str) -> room_vnum | None:
    """The room a whole word names, "300" or "#R300", whether or not there is one; None if it names none."""
    m = _ROOM.fullmatch(word)
    return room_vnum(int(m[1])) if m is not None else None


@dataclass(frozen=True, slots=True)
class Location:
    world: GameWorld = field(repr=False, compare=False)
    vnum: room_vnum | None  # the room's number; None: nowhere

    def __bool__(self) -> bool:
        """Whether it is somewhere."""
        return self.vnum is not None

    def __str__(self) -> str:
        """As g.find_location() reads it."""
        return "nowhere" if self.vnum is None else f"#R{self.vnum}"

    def __copy__(self) -> Self:
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> Self:
        """Itself: it can't change, and its world isn't to be copied."""
        return self

    @property
    def room(self) -> Room | None:
        """The room itself, to change it; None for nowhere, or if there is no such room."""
        return None if self.vnum is None else self.world.rooms.find(self.vnum)

    # ---- what the place is like ----

    @property
    def name(self) -> str:
        r = self.room
        return r.name if r is not None else ""

    @property
    def description(self) -> str:
        r = self.room
        return r.description if r is not None else ""

    @property
    def ex_description(self) -> list[ExtraDescription]:
        r = self.room
        return r.ex_description if r is not None else []

    @property
    def zone(self) -> Zone | None:
        r = self.room
        return r.zone if r is not None else None

    @property
    def sector_type(self) -> Sector:
        r = self.room
        return r.sector_type if r is not None else Sector.INSIDE

    @property
    def room_flags(self) -> RoomFlag:
        r = self.room
        return r.room_flags if r is not None else RoomFlag(0)

    @property
    def gravity(self) -> int:
        r = self.room
        return r.gravity if r is not None else 0

    @property
    def geffect(self) -> int:
        r = self.room
        return r.geffect if r is not None else 0

    @property
    def light(self) -> int:
        r = self.room
        return r.light if r is not None else 0

    @property
    def dmg(self) -> int:
        r = self.room
        return r.dmg if r is not None else 0

    @property
    def timed(self) -> int:
        r = self.room
        return r.timed if r is not None else 0

    def exit(self, d: Direction) -> Exit | None:
        r = self.room
        return r.exit(d) if r is not None else None

    def is_dark(self) -> bool:
        """Room.is_dark(); nowhere is logged, and lit."""
        r = self.room
        if r is None:
            mud_log(f"room_is_dark: Invalid room {-1 if self.vnum is None else self.vnum.value}.")
            return False
        return r.is_dark()

    def is_light(self) -> bool:
        return not self.is_dark()

    def is_sunken(self) -> bool:
        r = self.room
        return r is not None and r.is_sunken()

    def cooking_fire(self) -> int:
        r = self.room
        return r.cooking_fire() if r is not None else 0

    # ---- who and what is there ----

    @property
    def people(self) -> Iterator[Character]:
        """Who is there now, newest first; one who leaves before their turn is passed over."""
        return self.world.room_people(self.vnum) if self.vnum is not None else iter(())

    @property
    def contents(self) -> Iterator[Object]:
        """What lies there now, in the same way."""
        return self.world.room_contents(self.vnum) if self.vnum is not None else iter(())

    def player_count(self) -> int:
        r = self.room
        return r.player_count() if r is not None else 0

    def send(self, text: str) -> None:
        """text to everyone there, and to the players watching the place or listening in."""
        if self.vnum is not None:
            self.world.send_to_room(self.vnum, text)


NOWHERE = Location(cast("GameWorld", None), None)  # (it never asks its world anything)
