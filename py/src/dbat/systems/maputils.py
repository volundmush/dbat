"""ASCII maps, as libs/dbat/src/systems/maputils.cpp (Kyle Goodwin, 1998; Paolo Libardi): the space radar (printmap)
and the ships it pings."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import MAP_COLS, MAP_ROWS, Direction, ItemType, RoomFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import room_get_dir_option, room_of
from dbat.io.files import read_text
from dbat.structs import GameWorld
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.vnum import obj_vnum, raw_or_none, room_vnum

__all__ = ["printmap", "update_space"]


def _ping_ship(g: GameWorld, vnum: obj_vnum | None, vnum2: obj_vnum | None) -> None:
    from dbat.net.messages import send_to_room
    from dbat.systems.vehicles import find_control

    controls = None
    found = False
    if vnum2 is None:
        return
    for tch in g.each_character():
        if not found:
            obj = find_control(g, tch)
            if obj is None:
                continue
            if obj.value[0] == raw_or_none(vnum) and vnum != vnum2:
                controls = obj
                found = True
    if found:
        assert controls is not None
        send_to_room(g, controls.in_room, "@D[@RALERT@D: @YAn unknown radar signal has been detected!@D]@n")


def _checkship(g: GameWorld, rnum: room_vnum | None, vnum: obj_vnum | None) -> bool:
    from dbat.entities.iterate import room_contents
    from dbat.entities.objects import obj_get_vnum

    there = False
    for item in room_contents(g, rnum):
        if not has_flag(room_of(g, rnum), RoomFlag.NEBULA):
            if item.type_flag == ItemType.VEHICLE and not there:
                there = True
                _ping_ship(g, obj_get_vnum(g, item), vnum)
    return there


def _marks(letter: str, there: bool, enemy: bool, tail: str = "") -> str:
    """A place's mark on the radar: its letter twice, or with an X where ch is, or a # for an unknown ship."""
    if there:
        return letter + "@RX" + tail
    if enemy:
        return letter + "@r#" + tail
    return letter + letter[-1] + tail


def _getmapchar(
    g: GameWorld, rnum: room_vnum | None, ch: Character, start: room_vnum | None, vnum: obj_vnum | None
) -> str:
    there = rnum == start
    enemy = _checkship(g, rnum, vnum)
    if rnum in (ch.buoy(1), ch.buoy(2), ch.buoy(3)):
        return _marks("@WB", there, enemy)  # Buoy
    for flag, letter in ((RoomFlag.EORBIT, "@GE"), (RoomFlag.CORBIT, "@MC"), (RoomFlag.FORBIT, "@CF"),
                         (RoomFlag.KORBIT, "@mK"), (RoomFlag.NORBIT, "@gN")):  # fmt: skip
        if has_flag(room_of(g, rnum), flag):
            return _marks(letter, there, enemy)
    if rnum == room_vnum(50772):
        return _marks("@cZ", there, enemy)  # Zenith
    for flag, letter in ((RoomFlag.VORBIT, "@YV"), (RoomFlag.AORBIT, "@BA"), (RoomFlag.YORBIT, "@MY"),
                         (RoomFlag.KANORB, "@CK"), (RoomFlag.ARLORB, "@mA"), (RoomFlag.NEBULA, "@m&")):  # fmt: skip
        if has_flag(room_of(g, rnum), flag):
            return _marks(letter, there, enemy)
    if rnum == room_vnum(38028):
        return _marks("@yQ", there, enemy)
    if has_flag(room_of(g, rnum), RoomFlag.ASTERO):
        return _marks("@y:", there, enemy)
    if has_flag(room_of(g, rnum), RoomFlag.WORMHO):
        return "@b@1*@RX@n" if there else "@b@1*@r#@n" if enemy else "@b@1**@n"
    if has_flag(room_of(g, rnum), RoomFlag.STATION):
        return _marks("@DS", there, enemy)
    if has_flag(room_of(g, rnum), RoomFlag.STAR):
        return "@6 @RX@n" if there else "@6 @r#@n" if enemy else "@6  @n"
    if there:
        return "@w @RX"
    if enemy:
        return "@w @r#"
    color = rand_number(g, 1, 30)
    shade = "@w" if color > 15 else ("@Y" if color >= 7 else ("@R" if color > 3 else "@B"))
    if rand_number(g, 1, 40) == 2:
        return str_format("{}. ", shade)
    if rand_number(g, 1, 40) == 2:
        return str_format("{} .", shade)
    return "@w  "


def _findcoord(g: GameWorld, rnum: room_vnum | None) -> tuple[int, int]:
    """Where rnum is on the space map, as (x, y); (0, 0) for a room not on it."""
    for y in range(MAP_ROWS + 1):
        for x in range(MAP_COLS + 1):
            if g.mapnums[y][x] == rnum:
                return x, y
    mud_log("SYSERR: findcoord for non-map rnum")
    return 0, 0


_KEY = ("@b     [@CR. Key@b]     | ", "@GEE@D:@w Earth@b         | ", "@gNN@D:@w Namek@b         | ",
        "@YVV@D:@w Vegeta@b        | ", "@CFF@D:@w Frigid@b        | ", "@mKK@D:@w Konack@b        | ",
        "@BAA@D:@w Aether@b        | ", "@MYY@D:@w Yardrat@b       | ", "@CKK@D:@w Kanassa@b       | ",
        "@mAA@D:@w Arlia@b         | ", "@cZZ@D:@w Zenith@b        | ", "@MCC@D:@w Cerria@b        | ",
        "@WBB@D:@w Buoy@b          | ", "@m&&@D:@w Nebula@b        | ", "@yQQ@D:@w Asteroid@b      | ",
        "@y::@D:@w Asteroid Field@b| ", "@b@1**@n@D:@w Wormhole@b      | ", "@DSS@D:@w S. Station@b    | ",
        " @r#@D:@w Unknown Ship@b  | ", "@6  @n@D:@w Star@b          | ")  # fmt: skip


def printmap(g: GameWorld, rnum: room_vnum | None, ch: Character, type_: int, vnum: obj_vnum | None) -> None:
    """The radar around rnum: the whole key and twelve rooms each way (type 0), or the compass and four."""

    def has(door: Direction) -> bool:
        return room_get_dir_option(g, rnum, door) is not None

    lasty = -1
    count = 0
    start = rnum
    cx, cy = _findcoord(g, rnum)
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
                buf += str_format("@w       @w|{}@w|            ", " @CN " if has(Direction.NORTH) else "   ")
            elif count == 3:
                buf += str_format("@w @w|{}@w| |{}@w| |{}@w|      ", " @CNW" if has(Direction.NORTHWEST) else "   ", " @YU " if has(Direction.UP) else "   ",
                                  "@CNE " if has(Direction.NORTHEAST) else "   ")  # fmt: skip
            elif count == 4:
                buf += str_format("@w @w|{}@w| |{}@w| |{}@w|      ", "  @CW" if has(Direction.WEST) else "   ",
                                  "@m I " if has(Direction.INSIDE) else ("@mOUT" if has(Direction.OUTSIDE) else "   "), "@CE  " if has(Direction.EAST) else "   ")  # fmt: skip
            elif count == 5:
                buf += str_format("@w @w|{}@w| |{}@w| |{}@w|      ", " @CSW" if has(Direction.SOUTHWEST) else "   ", " @YD " if has(Direction.DOWN) else "   ",
                                  "@CSE " if has(Direction.SOUTHEAST) else "   ")  # fmt: skip
            elif count == 6:
                buf += str_format("@w       @w|{}@w|            ", " @CS " if has(Direction.SOUTH) else "   ")
            else:
                buf += "                        "
            count += 1
        for x in range(cx - sightradius, cx + sightradius + 1):
            if x == cx and y == cy:
                buf += _getmapchar(g, g.mapnums[y][x], ch, start, vnum)
            elif x > MAP_COLS or x < 0:
                if lasty != 1 and -1 < y < 200:  # quirk: lasty, an int, against true
                    buf += "@D?"
                    lasty = 1
            elif y > MAP_ROWS or y < 0:
                if y in (-1, 200):
                    buf += "@D??"
            else:
                buf += _getmapchar(g, g.mapnums[y][x], ch, start, vnum)
        buf += "\n"
        lasty = 0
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
        mud_log("SYSERR: update_space: can't open surface.map: {}", e.strerror or "")
        return
    at = 0
    for row in range(MAP_ROWS + 1):
        for col in range(MAP_COLS + 1):
            v: room_vnum | None = None
            if at < len(words) and words[at].lstrip("+-").isdigit():  # as fscanf("%d") reads them, one at a time
                n = int(words[at])
                at += 1
                if room_of(g, room_vnum(n)) is not None:
                    v = room_vnum(n)
            g.mapnums[row][col] = v
