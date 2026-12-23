"""ASCII maps, as libs/dbat/src/systems/maputils.cpp (Kyle Goodwin, 1998; Paolo Libardi): the space radar (printmap)
and the ships it pings, ship objects and Vehicles. A room is drawn where surface.map puts it; a tile of an Area (space
converted by dbat.convert_space) among its Area's tiles."""

from __future__ import annotations

from collections.abc import Iterator

from dbat.consts import MAP_COLS, MAP_ROWS, VAL_CONTROL_VEHICLE, Direction, ItemType, RoomFlag
from dbat.entities import Character, Object
from dbat.entities.areas import Coordinates
from dbat.entities.location import Location
from dbat.entities.structures import Structure
from dbat.storage.files import read as read_text
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.vnum import raw_or_none, room_vnum

__all__ = ["printmap", "update_space"]


def _ping_ship(g: GameWorld, ship: Object | Structure, own: Object | Structure | None) -> None:
    """The ship's controls told a radar found it, if someone is at them (not the radar's own ship's)."""
    from dbat.systems.vehicles import find_control, vehicle_at_controls

    if own is None:
        return
    for tch in g.each_character():
        if isinstance(ship, Structure):
            if ship is not own and vehicle_at_controls(tch) is ship:
                tch.location.send(_ALERT)
                return
            continue
        obj = find_control(tch)
        if obj is None:
            continue
        own_number = own.item_number if isinstance(own, Object) else None
        if obj.value[VAL_CONTROL_VEHICLE] == raw_or_none(ship.item_number) and ship.item_number != own_number:
            obj.location.send(_ALERT)
            return


_ALERT = "@D[@RALERT@D: @YAn unknown radar signal has been detected!@D]@n"


def _flags(g: GameWorld, cell: Location) -> RoomFlag:
    """A cell's flags: its room's, or its tile's (without making the tile)."""
    if cell.grid is None or cell.at is None:
        return cell.room_flags
    grid = g.grid(cell.grid)
    if grid is None:
        return RoomFlag(0)
    tile = grid.tiles.get(cell.at)
    if tile is not None:
        return tile.room_flags
    look = grid.look(cell.at)
    return look.flags if look is not None else RoomFlag(0)


def _number(g: GameWorld, cell: Location) -> room_vnum | None:
    """A cell's room number: its own, or the one its tile was made from (dbat.convert_space)."""
    if cell.area is not None and cell.at is not None:
        area = g.areas.get(cell.area)
        return area.old_rooms.get(cell.at) if area is not None else None
    return cell.vnum


def _ships(g: GameWorld, cell: Location) -> Iterator[Object | Structure]:
    """The ships there: ship objects, then Vehicles (without making the tile)."""
    if cell.grid is None:
        yield from (item for item in cell.contents if item.type_flag == ItemType.VEHICLE)
    else:
        grid = g.grid(cell.grid)
        tile = grid.tiles.get(cell.at) if grid is not None and cell.at is not None else None
        if tile is not None:
            yield from (item for item in tile.inventory if item.type_flag == ItemType.VEHICLE)
    yield from (s for _, s in sorted(g.vehicles.items()) if s.standing == cell)


def _checkship(g: GameWorld, cell: Location, own: Object | Structure | None) -> bool:
    """Whether a ship is there (none is seen in a nebula), pinging the first one's controls."""
    if RoomFlag.NEBULA in _flags(g, cell):
        return False
    ship = next(_ships(g, cell), None)
    if ship is None:
        return False
    _ping_ship(g, ship, own)
    return True


def _marks(letter: str, there: bool, enemy: bool, tail: str = "") -> str:
    """A place's mark on the radar: its letter twice, or with an X where ch is, or a # for an unknown ship."""
    if there:
        return letter + "@RX" + tail
    if enemy:
        return letter + "@r#" + tail
    return letter + letter[-1] + tail


def _getmapchar(cell: Location, ch: Character, start: Location, own: Object | Structure | None) -> str:
    g = ch.world
    there = cell == start
    enemy = _checkship(g, cell, own)
    flags, rnum = _flags(g, cell), _number(g, cell)
    if cell and cell in (ch.buoy(1), ch.buoy(2), ch.buoy(3)):
        return _marks("@WB", there, enemy)  # Buoy
    for flag, letter in (
        (RoomFlag.EORBIT, "@GE"),
        (RoomFlag.CORBIT, "@MC"),
        (RoomFlag.FORBIT, "@CF"),
        (RoomFlag.KORBIT, "@mK"),
        (RoomFlag.NORBIT, "@gN"),
    ):
        if flag in flags:
            return _marks(letter, there, enemy)
    if rnum == room_vnum(50772):
        return _marks("@cZ", there, enemy)  # Zenith
    for flag, letter in (
        (RoomFlag.VORBIT, "@YV"),
        (RoomFlag.AORBIT, "@BA"),
        (RoomFlag.YORBIT, "@MY"),
        (RoomFlag.KANORB, "@CK"),
        (RoomFlag.ARLORB, "@mA"),
        (RoomFlag.NEBULA, "@m&"),
    ):
        if flag in flags:
            return _marks(letter, there, enemy)
    if rnum == room_vnum(38028):
        return _marks("@yQ", there, enemy)
    if RoomFlag.ASTERO in flags:
        return _marks("@y:", there, enemy)
    if RoomFlag.WORMHO in flags:
        return "@b@1*@RX@n" if there else "@b@1*@r#@n" if enemy else "@b@1**@n"
    if RoomFlag.STATION in flags:
        return _marks("@DS", there, enemy)
    if RoomFlag.STAR in flags:
        return "@6 @RX@n" if there else "@6 @r#@n" if enemy else "@6  @n"
    if there:
        return "@w @RX"
    if enemy:
        return "@w @r#"
    color = rand_number(g, 1, 30)
    shade = "@w" if color > 15 else ("@Y" if color >= 7 else ("@R" if color > 3 else "@B"))
    if rand_number(g, 1, 40) == 2:
        return f"{shade}. "
    if rand_number(g, 1, 40) == 2:
        return f"{shade} ."
    return "@w  "


def _findcoord(g: GameWorld, rnum: room_vnum | None) -> tuple[int, int]:
    """Where rnum is on the space map, as (x, y); (0, 0) for a room not on it."""
    for y in range(MAP_ROWS + 1):
        for x in range(MAP_COLS + 1):
            if g.mapnums[y][x] == rnum:
                return x, y
    mud_log("SYSERR: findcoord for non-map rnum")
    return 0, 0


_KEY = (
    "@b     [@CR. Key@b]     | ",
    "@GEE@D:@w Earth@b         | ",
    "@gNN@D:@w Namek@b         | ",
    "@YVV@D:@w Vegeta@b        | ",
    "@CFF@D:@w Frigid@b        | ",
    "@mKK@D:@w Konack@b        | ",
    "@BAA@D:@w Aether@b        | ",
    "@MYY@D:@w Yardrat@b       | ",
    "@CKK@D:@w Kanassa@b       | ",
    "@mAA@D:@w Arlia@b         | ",
    "@cZZ@D:@w Zenith@b        | ",
    "@MCC@D:@w Cerria@b        | ",
    "@WBB@D:@w Buoy@b          | ",
    "@m&&@D:@w Nebula@b        | ",
    "@yQQ@D:@w Asteroid@b      | ",
    "@y::@D:@w Asteroid Field@b| ",
    "@b@1**@n@D:@w Wormhole@b      | ",
    "@DSS@D:@w S. Station@b    | ",
    " @r#@D:@w Unknown Ship@b  | ",
    "@6  @n@D:@w Star@b          | ",
)


def printmap(where: Location, ch: Character, type_: int, own: Object | Structure | None) -> None:
    """The radar around where: the whole key and twelve places each way (type 0), or the compass and four. A room is
    found on surface.map; a tile is drawn among its Area's, north up (an Area has no edge drawn). own: the ship whose
    radar it is (one standing there isn't pinged)."""
    g = ch.world

    def has(door: Direction) -> bool:
        return where.exit(door) is not None

    if where.area is not None and where.at is not None:
        ref, centre = where.grid, where.at

        def cell(x: int, y: int) -> Location:
            return g.grid_tile(nn(ref), Coordinates(centre.x + x - cx, centre.y - (y - cy), centre.z))
    else:

        def cell(x: int, y: int) -> Location:
            return g.at(g.mapnums[y][x])

    on_map = where.area is None
    edge_shown = False  # the row's '?' for the map's side
    count = 0
    start = where
    cx, cy = _findcoord(g, where.vnum) if on_map else (0, 0)
    buf = "\n"
    sightradius = 12 if type_ == 0 else 4
    if type_ == 0:
        ch.send("@b______________________________________________________________________@n\n")
    for y in range(cy - sightradius, cy + sightradius + 1):
        if type_ == 0:
            buf += _KEY[count] if count < len(_KEY) else "                  @b| "
            count += 1
        else:
            if count == 0:
                buf += "      @RCompass@n           "
            elif count == 2:
                buf += f"@w       @w|{' @CN ' if has(Direction.NORTH) else '   '}@w|            "
            elif count == 3:
                buf += (
                    f"@w @w|{' @CNW' if has(Direction.NORTHWEST) else '   '}@w| "
                    f"|{' @YU ' if has(Direction.UP) else '   '}@w| "
                    f"|{'@CNE ' if has(Direction.NORTHEAST) else '   '}@w|      "
                )
            elif count == 4:
                buf += (
                    f"@w @w|{'  @CW' if has(Direction.WEST) else '   '}@w| "
                    f"|{'@m I ' if has(Direction.INSIDE) else ('@mOUT' if has(Direction.OUTSIDE) else '   ')}@w| "
                    f"|{'@CE  ' if has(Direction.EAST) else '   '}@w|      "
                )
            elif count == 5:
                buf += (
                    f"@w @w|{' @CSW' if has(Direction.SOUTHWEST) else '   '}@w| "
                    f"|{' @YD ' if has(Direction.DOWN) else '   '}@w| "
                    f"|{'@CSE ' if has(Direction.SOUTHEAST) else '   '}@w|      "
                )
            elif count == 6:
                buf += f"@w       @w|{' @CS ' if has(Direction.SOUTH) else '   '}@w|            "
            else:
                buf += "                        "
            count += 1
        for x in range(cx - sightradius, cx + sightradius + 1):
            if (x == cx and y == cy) or not on_map:
                buf += _getmapchar(cell(x, y), ch, start, own)
            elif x > MAP_COLS or x < 0:
                if not edge_shown and -1 < y < 200:
                    buf += "@D?"
                    edge_shown = True
            elif y > MAP_ROWS or y < 0:
                if y in (-1, 200):
                    buf += "@D??"
            else:
                buf += _getmapchar(cell(x, y), ch, start, own)
        buf += "\n"
        edge_shown = False
    ch.send(buf)
    if type_ == 0:
        ch.send("\n@b______________________________________________________________________@n")


def update_space(g: GameWorld) -> None:
    """Update things that need it. Just space for the moment - Iovan: the map's rooms read again."""
    mud_log("Updated Space Map. ")
    try:
        # in the world directory, whatever it is called (the C++ opens ../data/surface.map: changed on purpose)
        words = read_text("surface.map").split()
    except OSError as e:
        mud_log(f"SYSERR: update_space: can't open surface.map: {e.strerror or ''}")
        return
    at = 0
    for row in range(MAP_ROWS + 1):
        for col in range(MAP_COLS + 1):
            v: room_vnum | None = None
            if at < len(words) and words[at].lstrip("+-").isdigit():  # as fscanf("%d") reads them, one at a time
                n = int(words[at])
                at += 1
                if g.room(room_vnum(n)) is not None:
                    v = room_vnum(n)
            g.mapnums[row][col] = v
