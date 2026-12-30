"""ASCII maps, as libs/dbat/src/systems/maputils.cpp (Kyle Goodwin, 1998; Paolo Libardi): the space radar (printmap)
and the ships it pings, ship objects and Vehicles. A tile is drawn among its Grid's tiles, one character each (its
override's or Shape's mark, else now and then a star, always the same one there); a room around the tile its way out
leads to. (The C++ drew space's old rooms, two characters each, where surface.map put them: space is an Area now.)"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from hashlib import blake2b

from dbat.consts import VAL_CONTROL_VEHICLE, Direction, ItemType, RoomFlag
from dbat.entities import Character, Object
from dbat.entities.areas import Coordinates, Grid
from dbat.entities.location import GridRef, Location
from dbat.entities.structures import Structure
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.stringutils import pad_coloured
from dbat.vnum import raw_or_none

__all__ = ["printmap"]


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


# the key beside a radar of tiles, a character each
_KEY = (
    "@b     [@CR. Key@b]     | ",
    *(
        pad_coloured(f"{mark}@D:@w {name}", 18) + "@b| "
        for mark, name in (
            ("@GE", "Earth"), ("@gN", "Namek"), ("@YV", "Vegeta"), ("@CF", "Frigid"), ("@mK", "Konack"),
            ("@BA", "Aether"), ("@MY", "Yardrat"), ("@CK", "Kanassa"), ("@mA", "Arlia"), ("@cZ", "Zenith"),
            ("@MC", "Cerria"), ("@WB", "Buoy"), ("@m&", "Nebula"), ("@yQ", "Asteroid"), ("@y:", "Asteroid Field"),
            ("@b@1*@n", "Wormhole"), ("@DS", "S. Station"), ("@r#", "Unknown Ship"), ("@6 @n", "Star"),
        )
    ),
)  # fmt: skip


def _row_prefix(row: int, type_: int, has: Callable[[Direction], bool]) -> str:
    """What goes before the radar's row: a line of the key (type 0), or of the compass."""
    if type_ == 0:
        return _KEY[row] if row < len(_KEY) else "                  @b| "
    if row == 0:
        return "      @RCompass@n           "
    if row == 2:
        return f"@w       @w|{' @CN ' if has(Direction.NORTH) else '   '}@w|            "
    if row == 3:
        return (
            f"@w @w|{' @CNW' if has(Direction.NORTHWEST) else '   '}@w| "
            f"|{' @YU ' if has(Direction.UP) else '   '}@w| "
            f"|{'@CNE ' if has(Direction.NORTHEAST) else '   '}@w|      "
        )
    if row == 4:
        return (
            f"@w @w|{'  @CW' if has(Direction.WEST) else '   '}@w| "
            f"|{'@m I ' if has(Direction.INSIDE) else ('@mOUT' if has(Direction.OUTSIDE) else '   ')}@w| "
            f"|{'@CE  ' if has(Direction.EAST) else '   '}@w|      "
        )
    if row == 5:
        return (
            f"@w @w|{' @CSW' if has(Direction.SOUTHWEST) else '   '}@w| "
            f"|{' @YD ' if has(Direction.DOWN) else '   '}@w| "
            f"|{'@CSE ' if has(Direction.SOUTHEAST) else '   '}@w|      "
        )
    if row == 6:
        return f"@w       @w|{' @CS ' if has(Direction.SOUTH) else '   '}@w|            "
    return "                        "


def _star(ref: GridRef, at: Coordinates) -> str:
    """A plain tile's look on the radar: now and then a star, the same one each time, as often as the old radar's
    random ones (one in 40, then one in 40 again: 79 in 1,600), and of their shades (white half the time, yellow 3 in
    10, red and blue 1 in 10 each)."""
    h = int.from_bytes(blake2b(f"{ref}:{at.x}:{at.y}:{at.z}".encode(), digest_size=8).digest())
    if h % 1600 >= 79:
        return "@w "
    color = (h // 1600) % 30 + 1
    return ("@w" if color > 15 else "@Y" if color >= 7 else "@R" if color > 3 else "@B") + "."


def _tile_mark(g: GameWorld, grid: Grid, cell: Location, there: bool, buoys: list[Location],
               own: Object | Structure | None) -> str:  # fmt: skip
    """A tile's one character on the radar: X where the radar is, # for an unknown ship, B for a buoy, then the tile's
    own mark (its override's or Shape's), else a star or nothing; ? where the Grid has no tile."""
    if there:
        return "@RX"
    if _checkship(g, cell, own):
        return "@r#"
    if cell in buoys:
        return "@WB"
    look = grid.look(nn(cell.at))
    if look is None:
        return "@D?"
    return look.display if look.display is not None else _star(nn(cell.grid), nn(cell.at))


def _beyond(where: Location) -> Location | None:
    """The tile of an Area a room's exit leads to (a low orbit's way up, a wormhole's way out), if one does."""
    for way in Direction:
        e = where.exit(way)
        if e is not None and e.to_room.area is not None and e.to_room.at is not None and e.to_room.exists():
            return e.to_room
    return None


def _tile_radar(centre: Location, start: Location, ch: Character, type_: int, own: Object | Structure | None) -> None:
    """The radar among a Grid's tiles, one character each, north up, around centre (where start is, or where its way
    out leads); its compass is start's."""
    g = ch.world
    ref, at = nn(centre.grid), nn(centre.at)
    grid = g.grid(ref)
    if grid is None:
        return
    buoys = [b for b in (ch.buoy(1), ch.buoy(2), ch.buoy(3)) if b and b.grid == ref]
    sight = 12 if type_ == 0 else 4
    if type_ == 0:
        ch.send("@b______________________________________________________________________@n\n")
    buf = "\n"
    for row, y in enumerate(range(at.y + sight, at.y - sight - 1, -1)):
        buf += _row_prefix(row, type_, lambda door: start.exit(door) is not None)
        for x in range(at.x - sight, at.x + sight + 1):
            cell = g.grid_tile(ref, Coordinates(x, y, at.z))  # across the seam where it wraps
            buf += _tile_mark(g, grid, cell, cell == centre, buoys, own)
        buf += "\n"
    ch.send(buf)
    if type_ == 0:
        ch.send("\n@b______________________________________________________________________@n")


def printmap(where: Location, ch: Character, type_: int, own: Object | Structure | None) -> None:
    """The radar around where: the whole key and twelve places each way (type 0), or the compass and four. A tile is
    drawn among its Grid's, one character each; a room that leads out to one (a low orbit, a wormhole's end) around
    the tile it leads to; another room isn't on a map. own: the ship whose radar it is (one standing there isn't
    pinged)."""
    if where.grid is not None and where.at is not None:
        _tile_radar(where, where, ch, type_, own)
        return
    beyond = _beyond(where)
    if beyond is not None:
        _tile_radar(beyond, where, ch, type_, own)
        return
    ch.send("@wThe radar can't find this place on a map.\r\n")
