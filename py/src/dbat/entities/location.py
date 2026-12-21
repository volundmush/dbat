"""Where something is (PYTHON_PORT.md, "Places"). A character's or an object's `location` is always one: NOWHERE, which
tests false, for what is carried, worn, inside something, or on its way.

A Location is a plain value, to keep, compare or use as a key. It only says which place: what there is to know about the
place is looked up when asked. Nowhere, or a room that doesn't exist, gives harmless answers: indoors, no name, no
exits, nobody there. Changing a place is done to it
(`here.place`, a Room or a Tile; `here.room` only for a room).

    here = ch.location
    if here.sector_type is Sector.WATER and here.exit(Direction.DOWN) is not None:
        here.send("The water churns.\\r\\n")

A place is a room, by its number, or a tile of a Grid (an Area, a Structure or a Vehicle, each kind numbered on its
own), at Coordinates. `g.at(300)` is the Location of a room, `g.tile_at(2, Coordinates(59, 399, 2))` of an Area's tile,
`g.grid_tile(GridRef(GridKind.STRUCTURE, 5), at)` of any Grid's; `g.find_location()` reads what someone typed, "300",
"#R300", "#A2" (the Area's destination), "#A2:59:399:2", "#S5" or "#V7:0:1:0", and `str()` writes it back that way."""

from __future__ import annotations

import enum
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Self, cast

from dbat.consts import AdminLevel, ConnectionState, Direction, PrefFlag, RoomFlag, Sector
from dbat.vnum import mob_vnum, room_vnum

if TYPE_CHECKING:
    from dbat.entities import Character, Object, Room, Zone
    from dbat.entities.areas import Coordinates
    from dbat.entities.place import Place
    from dbat.entities.room import Exit
    from dbat.entities.structures import Structure
    from dbat.structs import ExtraDescription, GameWorld
lazy from dbat.entities.flags import has_flag
lazy from dbat.net.messages import arena_watch
lazy from dbat.registry import IdList
lazy from dbat.skills import Skill
lazy from dbat.util.log import mud_log
lazy from dbat.util.rng import rand_number

__all__ = ["NOWHERE", "GridKind", "GridRef", "Location", "means_place", "read_place", "read_tile"]

_ROOM = re.compile(r"(?:#[Rr])?([0-9]{1,9})")
_TILE = re.compile(r"#([AaSsVv])([0-9]{1,9})?(?::(-?[0-9]{1,9}):(-?[0-9]{1,9}):(-?[0-9]{1,9}))?")


class GridKind(enum.Enum):
    """The kinds of Grid, each numbered on its own (an #A2 and a #V2 are different places), by the letter they're
    written with."""

    AREA = "A"
    STRUCTURE = "S"
    VEHICLE = "V"


@dataclass(frozen=True, slots=True)
class GridRef:
    """A Grid, by its kind and number: "#A2" written. With no number, "#S", the Grid it's in: a prototype's exit to
    "#S:1:0:0" leads to that tile of whichever Structure made from it the exit is in."""

    kind: GridKind
    number: int | None

    def __str__(self) -> str:
        return f"#{self.kind.value}{'' if self.number is None else self.number}"


def read_place(word: str) -> room_vnum | None:
    """The room a whole word names, "300" or "#R300", whether or not there is one; None if it names none."""
    m = _ROOM.fullmatch(word)
    return room_vnum(int(m[1])) if m is not None else None


def read_tile(word: str) -> tuple[GridRef, tuple[int, int, int] | None] | None:
    """The Grid and coordinates a whole word names, "#A2:59:399:2", or only the Grid, "#A2" (its destination), whether
    or not there is one; or a tile of the Grid it's in, "#S:1:0:0" (with no number: see GridRef). None if it names
    none."""
    m = _TILE.fullmatch(word)
    if m is None or (m[2] is None and m[3] is None):
        return None
    ref = GridRef(GridKind(m[1].upper()), None if m[2] is None else int(m[2]))
    return ref, None if m[3] is None else (int(m[3]), int(m[4]), int(m[5]))


def means_place(word: str) -> bool:
    """Whether a word can only be meant as a place, right or wrong, where a name would do too: it starts with a digit or
    a # (but "2.guard" is the second guard)."""
    return word[:1] == "#" or ("0" <= word[:1] <= "9" and "." not in word)


@dataclass(frozen=True, slots=True)
class Location:
    world: GameWorld = field(repr=False, compare=False)
    vnum: room_vnum | None  # the room's number; None: a tile, or nowhere
    grid: GridRef | None = None  # a tile's Grid
    at: Coordinates | None = None  # a tile's place in its Grid

    def __bool__(self) -> bool:
        """Whether it is somewhere."""
        return self.vnum is not None or self.grid is not None

    def __eq__(self, other: object) -> bool:
        """The same place (which, for a room, is usually the very same Location: see g.at())."""
        return self is other or (
            isinstance(other, Location) and self.vnum == other.vnum and self.grid == other.grid and self.at == other.at
        )

    def __hash__(self) -> int:
        return hash(self.vnum) if self.grid is None else hash((self.grid, self.at))

    def __repr__(self) -> str:
        """Its number, or its Grid and coordinates: not its world."""
        if self.grid is not None:
            return f"Location(grid={self.grid}, at={self.at!r})"
        return f"Location(vnum={self.vnum!r})"

    def __str__(self) -> str:
        """As g.find_location() reads it."""
        if self.grid is not None:
            return f"{self.grid}:{self.at}"
        return "nowhere" if self.vnum is None else f"#R{self.vnum}"

    @property
    def area(self) -> int | None:
        """The number of the Area it is a tile of; None for a room, nowhere, or another kind of Grid's tile."""
        return self.grid.number if self.grid is not None and self.grid.kind is GridKind.AREA else None

    def __copy__(self) -> Self:
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> Self:
        """Itself: it can't change, and its world isn't to be copied."""
        return self

    @property
    def shown(self) -> int | str:
        """How staff are shown it: a room's number (-1 for nowhere), or a tile as "#A2:59:399:2"."""
        if self.grid is not None:
            return str(self)
        return -1 if self.vnum is None else self.vnum.value

    @property
    def room(self) -> Room | None:
        """The room itself, to change it; None for a tile, nowhere, or if there is no such room."""
        return None if self.vnum is None else self.world.rooms.find(self.vnum)

    @property
    def place(self) -> Place | None:
        """The Room or the Tile itself, to change it (a tile is made when first asked for); None for nowhere, or if
        there is no such place."""
        if self.vnum is not None:
            return self.world.rooms.find(self.vnum)
        if self.grid is None or self.at is None:
            return None
        grid = self.world.grid(self.grid)
        return grid.tile(self.at) if grid is not None else None

    def exists(self) -> bool:
        """Whether there is such a place (without making its tile)."""
        if self.vnum is not None:
            return self.world.rooms.find(self.vnum) is not None
        if self.grid is None or self.at is None:
            return False
        grid = self.world.grid(self.grid)
        return grid is not None and grid.has_tile(self.at)

    # ---- what the place is like ----

    @property
    def name(self) -> str:
        r = self.place
        return r.name if r is not None else ""

    @property
    def description(self) -> str:
        r = self.place
        return r.description if r is not None else ""

    @property
    def ex_description(self) -> list[ExtraDescription]:
        r = self.place
        return r.ex_description if r is not None else []

    @property
    def zone(self) -> Zone | None:
        r = self.place
        return r.zone if r is not None else None

    @property
    def sector_type(self) -> Sector:
        r = self.place
        return r.sector_type if r is not None else Sector.INSIDE

    @property
    def room_flags(self) -> RoomFlag:
        r = self.place
        return r.room_flags if r is not None else RoomFlag(0)

    @property
    def gravity(self) -> int:
        r = self.place
        return r.gravity if r is not None else 0

    @property
    def geffect(self) -> int:
        r = self.place
        return r.geffect if r is not None else 0

    @property
    def light(self) -> int:
        r = self.place
        return r.light if r is not None else 0

    @property
    def dmg(self) -> int:
        r = self.place
        return r.dmg if r is not None else 0

    @property
    def timed(self) -> int:
        r = self.place
        return r.timed if r is not None else 0

    def exit(self, d: Direction) -> Exit | None:
        r = self.place
        return r.exit(d) if r is not None else None

    def is_dark(self) -> bool:
        """Room.is_dark(); nowhere is logged, and lit."""
        r = self.place
        if r is None:
            mud_log(f"room_is_dark: Invalid room {-1 if self.vnum is None else self.vnum.value}.")
            return False
        return r.is_dark()

    def is_light(self) -> bool:
        return not self.is_dark()

    def is_sunken(self) -> bool:
        r = self.place
        return r is not None and r.is_sunken()

    def vicinity(self) -> object | None:
        """What a message to the surrounding area reaches: everyone whose place has the same vicinity. A room's is its
        zone (not the zones in it), a tile's its whole Area; inside a Structure or Vehicle, where it stands'. None for
        nowhere."""
        from dbat.entities.areas import Area, Tile

        place = self.place
        if place is None:
            return None
        if isinstance(place, Tile):
            grid = place.grid
            return grid if isinstance(grid, Area) else cast("Structure", grid).outermost().vicinity()
        return place.zone

    @property
    def planet(self) -> str | None:
        """The key of the planet it is on ("earth"), its zone's (Zone.on_planet()); None for none, or nowhere."""
        z = self.zone
        return z.on_planet() if z is not None else None

    def cooking_fire(self) -> int:
        r = self.place
        return r.cooking_fire() if r is not None else 0

    # ---- who and what is there ----

    @property
    def people(self) -> Iterator[Character]:
        """Who is there now, newest first; one who leaves before their turn is passed over."""
        r = self.place
        return iter(r.occupants) if r is not None else iter(())

    @property
    def contents(self) -> Iterator[Object]:
        """What lies there now, in the same way."""
        r = self.place
        return iter(r.inventory) if r is not None else iter(())

    @property
    def people_ids(self) -> IdList:
        """The ids of who is there (not to be changed), for code that is handed a list to look in."""
        r = self.place
        return r.people if r is not None else IdList()

    @property
    def contents_ids(self) -> IdList:
        """The ids of what lies there (not to be changed)."""
        r = self.place
        return r.contents if r is not None else IdList()

    def player_count(self) -> int:
        r = self.place
        return r.player_count() if r is not None else 0

    def playing_count(self) -> int:
        """How many are being played here, without staff nobody is to notice (NOHASSLE)."""
        if self.place is None:
            return 0
        return sum(
            1
            for d in self.world.each_connection()
            if d.state == ConnectionState.PLAYING
            and (ch := d.character) is not None
            and ch.location == self
            and not (ch.admlevel >= AdminLevel.IMMORTAL and has_flag(ch, PrefFlag.NOHASSLE))
        )

    def has_mob(self, mob: mob_vnum) -> bool:
        """Whether one made from that prototype is here."""
        return any(ch.mob_vnum() == mob for ch in self.people)

    def send(self, text: str) -> None:
        """text to everyone here with a connection, and to the players watching the place (the arena) or listening
        in."""
        if not self:
            return
        g, r = self.world, self.place
        if r is not None:
            for id_ in r.people.ids():
                i = g.characters.find(id_)
                if i is not None and i.desc is not None:
                    i.desc.send(text)
        for _, d in g.descriptors.visit():
            if d.state != ConnectionState.PLAYING or d.character is None:
                continue
            ch = d.character
            if (
                ch.player_specials is not None
                and PrefFlag.ARENAWATCH in ch.player_specials.pref
                and arena_watch(ch) == self
            ):
                d.send(f"@c-----@CArena@c-----@n\r\n{text}\r\n@c-----@CArena@c-----@n\r\n")
            if ch.listenroom:
                roll = rand_number(g, 1, 101)
                if ch.listenroom == self and ch.skill(Skill.EAVESDROP) > roll:
                    d.send(f"-----Eavesdrop-----\r\n{text}\r\n-----Eavesdrop-----\r\n")


NOWHERE: Location = Location(cast("GameWorld", None), None)  # (it never asks its world anything)
