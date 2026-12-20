"""Vehicles, as libs/dbat/src/systems/vehicles.cpp: ships (a VEHICLE object, the rooms it leads to, and their controls
object) piloted, flown, warped, landed and launched; and Vehicles (entities/structures.py) driven from their controls
tile: a direction, into a Vehicle that carries them and out of the one they're in, burning their own fuel. (Warping,
landing, launching, the radar and the buoys still want room numbers: they wait for the switch to Vehicles.)"""

from __future__ import annotations

from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    PULSE_1SEC,
    PULSE_2SEC,
    VAL_CONTROL_ENGINE,
    VAL_CONTROL_FUEL,
    VAL_CONTROL_FUEL_TICKS,
    VAL_CONTROL_VEHICLE,
    VAL_HATCH_DEST,
    VAL_HATCH_OUTSIDE,
    VAL_VEHICLE_ROOM,
    AffFlag,
    ContainerFlag,
    Direction,
    ExitFlag,
    ItemType,
    PlayerFlag,
    Position,
    RoomFlag,
)
from dbat.entities import Character, Object
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.location import NOWHERE, GridKind, Location
from dbat.entities.structures import Hatch, Structure
from dbat.net.messages import To, act
from dbat.registry import IdList
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.systems.class_ import invalid_class
from dbat.systems.races import invalid_race
from dbat.systems.search import SearchTarget, get_obj_in_list_vis
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas, fname, is_abbrev
from dbat.vnum import raw_or_none
lazy from dbat.storage.structures import save_structure
lazy from dbat.systems.structures import found_here, inside_of

__all__ = ["do_drive", "do_warp", "drive_in_direction", "find_control", "vehicle_at_controls"]


def _get_obj_in_list_type(g: GameWorld, type_: ItemType, list_: IdList) -> Object | None:
    return next((i for i in g.objects_in(list_) if i.type_flag == type_), None)


def find_control(ch: Character) -> Object | None:
    """The controls ch can reach: in the room, carried, or worn."""
    g = ch.world
    room = ch.location.place
    controls = _get_obj_in_list_type(g, ItemType.CONTROL, room.contents if room is not None else IdList())
    if controls is None:
        for item in ch.inventory:
            if controls is not None:
                break
            if ch.can_see_object(item) and item.type_flag == ItemType.CONTROL:
                controls = item
    if controls is None:
        controls = next((eq for eq in ch.equipment if ch.can_see_object(eq) and eq.type_flag is ItemType.CONTROL), None)
    return controls


_ROAR = "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves."


def drive_in_direction(ch: Character, vehicle: Object, dir_: Direction) -> None:
    """The ship flown a room that way, burning fuel, if it can go."""
    g = ch.world
    ex = vehicle.exit(dir_)
    if ex is None or not ex.to_room:
        ch.send(f"@wApparently {dir_.label} doesn't exist there.\r\n")
    elif ExitFlag.CLOSED in ex.exit_info:
        # But the door is closed
        if ex.keyword:
            ch.send(f"@wThe {fname(ex.keyword)} seems to be closed.\r\n")
        else:
            ch.send("@wIt seems to be closed.\r\n")
    elif RoomFlag.VEHICLE not in ex.to_room.room_flags and RoomFlag.SPACE not in ex.to_room.room_flags:
        # But the vehicle can't go that way
        ch.send("@wThe ship can't fit there!\r\n")
    else:
        # But nothing!  Let's go that way!
        vehicle.location.send(
            f"{vehicle.short_description} @wflies {dir_.label}.\n\r",
        )

        was_in = vehicle.location
        vehicle.leave()
        vehicle.put_at(nn(was_in.exit(dir_)).to_room)
        controls = find_control(ch)
        if controls is not None:
            if controls.value[VAL_CONTROL_FUEL_TICKS] < 5:
                controls.value[VAL_CONTROL_FUEL_TICKS] += 1
            else:
                controls.value[VAL_CONTROL_FUEL_TICKS] = 0
                controls.value[VAL_CONTROL_FUEL] -= 1
                if controls.value[VAL_CONTROL_FUEL] < 0:
                    controls.value[VAL_CONTROL_FUEL] = 0

        for hatch in g.at(vehicle.value[VAL_VEHICLE_ROOM]).contents:
            if hatch.type_flag == ItemType.HATCH:
                hatch.value[VAL_HATCH_OUTSIDE] = raw_or_none(vehicle.location.vnum)

        is_in = vehicle.location

        if ch.desc is not None:
            act("@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.", ch)
        ch.send("@wThe ship flies onward:\r\n")
        look_at_room(is_in, ch, 0)
        if controls is not None:
            fuel = controls.value[VAL_CONTROL_FUEL]
            ch.send(f"@RFUEL@D: {'@G' if fuel >= 200 else '@Y' if fuel >= 100 else '@r'}{add_commas(fuel)}@n\r\n")
        for door in Direction:
            if ch.can_go(door):
                nn(ch.location.exit(door)).to_room.send(
                    "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.\r\n",
                )
        is_in.send(
            f"{vehicle.short_description} @wflies in from the {dir_.reverse().label}.\r\n",
        )


# What a ship sees from each planet's low orbit: (the room it orbits, the lines)
_SHIP_LOCATIONS = {
    50: (
        "@D------------------[ @GEarth@D ]------------------@c\n",
        "Nexus City, South Ocean, Nexus field, Cherry Blossom Mountain,\n",
        "Sandy Desert, Northern Plains, Korin's Tower, Kami's Lookout,\n",
        "Shadow Forest, Decrepit Area, West City, Hercule Beach, Satan City.\n",
        "@D---------------------------------------------@n\n",
    ),
    51: (
        "@D------------------[ @CFrigid@D ]------------------@c\n",
        "Ice Crown City, Ice Highway, Topica Snowfield, Glug's Volcano,\n",
        "Platonic Sea, Slave City, Acturian Woods, Desolate Demesne,\n",
        "Chateau Ishran, Wyrm Spine Mountain, Cloud Ruler Temple, Koltoan mine.\n",
        "@D---------------------------------------------@n\n",
    ),
    52: (
        "@D------------------[ @MKonack@D ]------------------@c\n",
        "Great Oroist Temple, Elzthuan Forest, Mazori Farm, Dres,\n",
        "Colvian Farm, St Alucia, Meridius Memorial, Desert of Illusion,\n",
        "Plains of Confusion, Turlon Fair, Wetlands, Kerberos,\n",
        "Shaeras Mansion, Slavinus Ravine, Furian Citadel.\n",
        "@D---------------------------------------------@n\n",
    ),
    53: (
        "@D------------------[ @YVegeta@D ]------------------@c\n",
        "Vegetos City, Blood Dunes, Ancestral Mountains, Destopa Swamp,\n",
        "Pride Forest, Pride tower, Ruby Cave.\n",
        "@D---------------------------------------------@n\n",
    ),
    198: (
        "@D------------------[ @MCerria@D ]------------------@c\n",
        "Cerria Colony, Fistarl Volcano, Crystalline Forest.\n",
        "@D---------------------------------------------@n\n",
    ),
    54: (
        "@D------------------[ @gNamek@D ]------------------@c\n",
        "Senzu Village, Guru's House, Crystalline Cave, Elder Village,\n",
        "Frieza's Ship, Kakureta Village.\n",
        "@D---------------------------------------------@n\n",
    ),
    55: (
        "@D------------------[ @BAether@D ]-----------------@c\n",
        "Haven City, Serenity Lake, Kaiju Forest, Ortusian Temple,\n",
        "Silent Glade.\n",
        "@D--------------------------------------------@n\n",
    ),
    56: (
        "@D-----------------[ @mYardrat@D ]-----------------@c\n",
        "Yardra City, Jade Forest, Jade Cliffs, Mount Valaria.\n",
        "@D-------------------------------------------@n\n",
    ),
    57: (
        "@D-----------------[ @CZennith@D ]-----------------@c\n",
        "Utatlan City, Zenith Jungle, Ancient Castle.\n",
        "@D-------------------------------------------@n\n",
    ),
    58: (
        "@D-----------------[ @CKanassa@D ]-----------------@c\n",
        "Aquis City, Yunkai Pirate Base.\n",
        "@D-------------------------------------------@n\n",
    ),
    59: (
        "@D------------------[ @MArlia@D ]------------------@c\n",
        "Janacre, Arlian Wasteland, Arlia Mine, Kemabra Wastes.\n",
        "@D---------------------------------------------@n\n",
    ),
}


def _disp_ship_locations(ch: Character, vehicle: Object) -> None:
    where = vehicle.location
    lines = _SHIP_LOCATIONS.get(raw_or_none(where.vnum))
    if lines is None:
        ch.send("You are not above a planet!\r\n")
        return
    for line in lines:
        ch.send(line)


# Where a ship lands: by the room it orbits, (the place's name, the room, and the range a random number added to it is
# in, if any); then what it says landing somewhere unknown, and where that is
_LANDINGS: dict[int, tuple[tuple[tuple[str, int, tuple[int, int] | None], ...], str, int]] = {
    50: (  # Above Earth
        (
            ("Nexus City", 300, (0, 63)),
            ("South Ocean", 800, (0, 99)),
            ("Nexus Field", 1150, (-16, 28)),
            ("Cherry Blossom Mountain", 1180, (0, 19)),
            ("Sandy Desert", 1287, (0, 64)),
            ("Northern Plains", 1428, (0, 55)),
            ("Korin's Tower", 1456, None),
            ("Kami's Lookout", 1506, (0, 30)),
            ("Shadow Forest", 1600, (0, 66)),
            ("Decrepit Area", 1710, None),
            ("West City", 19510, None),
            ("Hercule Beach", 2141, (0, 53)),
            ("Satan City", 1150, (-16, 28)),
        ),
        "You don't know where that made up place is, but decided to land anyway.",
        300,
    ),
    51: (  # Above Frigid
        (
            ("Ice Crown City", 4264, None),
            ("Ice Highway", 4300, None),
            ("Topica Snowfield", 4351, None),
            ("Glug's Volcano", 4400, None),
            ("Platonic Sea", 4600, None),
            ("Slave City", 4800, None),
            ("Acturian Woods", 5100, None),
            ("Desolate Demesne", 5150, None),
            ("Chateau Ishran", 5165, None),
            ("Wyrm Spine Mountain", 5200, None),
            ("Cloud Ruler Temple", 5500, None),
            ("Koltoan Mine", 4944, None),
        ),
        "You don't know where that made up place is, but decided to land anyway.",
        4264,
    ),
    52: (  # Above Konack
        (
            ("Tiranoc City", 8006, None),
            ("Great Oroist Temple", 8300, None),
            ("Elzthuan Forest", 8400, None),
            ("Mazori Farm", 8447, None),
            ("Dres", 8500, None),
            ("Colvian Farm", 8600, None),
            ("St Alucia", 8700, None),
            ("Meridius Memorial", 8800, None),
            ("Desert of Illusion", 8900, None),
            ("Plains of Confusion", 8954, None),
            ("Turlon Fair", 9200, None),
            ("Wetlands", 9700, None),
            ("Kerberos", 9855, None),
            ("Shaeras Mansion", 9864, None),
            ("Slavinus Ravine", 9900, None),
            ("Furian Citadel", 9949, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        8006,
    ),
    53: (  # Above Vegeta
        (
            ("Vegetos City", 2226, None),
            ("Blood Dunes", 2600, None),
            ("Ancestral Mountains", 2616, None),
            ("Destopa Swamp", 2709, None),
            ("Pride forest", 2800, None),
            ("Pride Tower", 2899, None),
            ("Ruby Cave", 2615, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        2226,
    ),
    54: (  # Above Namek
        (
            ("Senzu Village", 11600, None),
            ("Guru's House", 10182, None),
            ("Crystalline Cave", 10474, None),
            ("Elder Village", 13300, None),
            ("Frieza's Ship", 10203, None),
            ("Kakureta Village", 10922, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        11600,
    ),
    55: (  # Above Aether
        (
            ("Haven City", 12010, None),
            ("Serenity Lake", 12103, None),
            ("Kaiju Forest", 12300, None),
            ("Ortusian Temple", 12400, None),
            ("Silent Glade", 12480, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        12010,
    ),
    56: (  # Above Yardrat
        (
            ("Yardra City", 14008, None),
            ("Jade Forest", 14100, None),
            ("Jade Cliffs", 14200, None),
            ("Mount Valaria", 14300, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        14008,
    ),
    198: (  # Above Cerria
        (
            ("Cerria Colony", 17531, None),
            ("Crystalline Forest", 7950, None),
            ("Fistarl Volcano", 17420, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        17531,
    ),
    57: (  # Above Zennith
        (
            ("Utatlan City", 3412, None),
            ("Zenith Jungle", 3520, None),
            ("Ancient Castle", 19600, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        3412,
    ),
    58: (  # Above Kanassa
        (
            ("Aquis City", 14904, None),
            ("Yunkai Pirate Base", 15655, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        14904,
    ),
    59: (  # Above Arlia
        (
            ("Janacre", 16009, None),
            ("Arlian Wasteland", 16544, None),
            ("Arlia Mine", 16600, None),
            ("Kemabra Wastes", 16816, None),
        ),
        "you don't know where that made up place is, but decided to land anyway.",
        16009,
    ),
}


def _ship_land_location(ch: Character, vehicle: Object, arg: str) -> room_vnum | None:
    g = ch.world
    where = vehicle.location
    orbit = _LANDINGS.get(raw_or_none(where.vnum))
    if orbit is None:
        ch.send("You are not above a planet!\r\n")
        return None
    places, unknown, fallback = orbit
    for name, room, spread in places:
        if arg.lower() == name.lower():
            return room_vnum(room + rand_number(g, spread[0], spread[1])) if spread is not None else room_vnum(room)
    ch.send(unknown)
    return room_vnum(fallback)


# The landing pads: by the room the ship orbits, (what is typed, the pad's room), and whether coordinates it doesn't
# know abort the landing (where they don't, nothing is said)
_PADS: dict[int, tuple[tuple[tuple[str, int], ...], bool]] = {
    50: (
        (
            ("1", 409),
            ("2", 411),
            ("3", 412),
            ("4", 410),
            ("4365", 18904),
            ("6329", 18925),
            ("1983", 18995),
        ),
        True,
    ),
    57: ((("1983", 3508),), False),
    198: ((("1983", 17420),), False),
    58: ((("1983", 14904),), False),
    53: (
        (
            ("1", 2319),
            ("2", 2318),
            ("3", 2320),
            ("4", 2322),
            ("4126", 18212),
        ),
        True,
    ),
    56: (
        (
            ("1", 14003),
            ("2", 14004),
            ("3", 14005),
            ("4", 14006),
        ),
        True,
    ),
    55: (
        (
            ("1", 12003),
            ("2", 12004),
            ("3", 12006),
            ("4", 12005),
        ),
        True,
    ),
    59: (
        (
            ("1", 16065),
            ("2", 16066),
            ("3", 16067),
            ("4", 16068),
        ),
        True,
    ),
    51: (
        (
            ("1", 4264),
            ("2", 4263),
            ("3", 4261),
            ("4", 4262),
        ),
        True,
    ),
    54: (
        (
            ("1", 11628),
            ("2", 11629),
            ("3", 11630),
            ("4", 11627),
        ),
        True,
    ),
    52: (
        (
            ("1", 8195),
            ("2", 8196),
            ("3", 8197),
            ("4", 8198),
        ),
        True,
    ),
}


def _drive_into_vehicle(ch: Character, vehicle: Object, arg: str) -> None:
    g = ch.world
    if not arg:
        ch.send("@wDrive into what?\r\n")
        return
    vehicle_in_out = get_obj_in_list_vis(ch, SearchTarget(arg), vehicle.location.contents_ids)
    if vehicle_in_out is None:
        ch.send("@wNothing here by that name!\r\n")
    elif vehicle_in_out.type_flag != ItemType.VEHICLE:
        ch.send("@wThat's not a ship.\r\n")
    elif vehicle is vehicle_in_out:
        ch.send("@wMy, we are in a clever mood today, aren't we.\r\n")
    else:
        is_going_to = room_vnum(vehicle_in_out.value[VAL_VEHICLE_ROOM])
        if RoomFlag.VEHICLE not in g.at(is_going_to).room_flags:
            ch.send("@wThat ship can't carry other ships.")
        else:
            vehicle.location.send(f"{vehicle.short_description} @wenters {vehicle_in_out.short_description}.\n\r")
            vehicle.leave()
            vehicle.put_at(g.at(is_going_to))
            is_in = vehicle.location
            if ch.desc is not None:
                act("", ch)
            ch.send("@wThe ship flies onward:\r\n")
            look_at_room(vehicle.location, ch, 0)
            is_in.send(f"{vehicle.short_description} @wenters.\r\n")


def _drive_outof_vehicle(ch: Character, vehicle: Object) -> None:
    """Drive our vehicle out of another vehicle."""
    g = ch.world
    hatch = _get_obj_in_list_type(g, ItemType.HATCH, vehicle.location.contents_ids)
    if hatch is None:
        ch.send("@wNowhere to pilot out of.\r\n")
        return
    vehicle_in_out = g.vehicle(obj_vnum(hatch.value[VAL_HATCH_DEST]))
    if vehicle_in_out is None:
        ch.send("@wYou can't pilot out anywhere!\r\n")
        return
    vehicle.location.send(f"{vehicle.short_description} @wexits {vehicle_in_out.short_description}.\r\n")
    vehicle.leave()
    vehicle.put_at(vehicle_in_out.location)

    roar = "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves."
    if ch.desc is not None:
        act(roar, ch)
    ch.send("@wThe ship flies onward:\r\n")
    look_at_room(vehicle.location, ch, 0)
    for door in Direction:
        if ch.can_go(door):
            nn(ch.location.exit(door)).to_room.send(roar + "\r\n")
    vehicle.location.send(f"{vehicle.short_description} @wflies out of {vehicle_in_out.short_description}.\r\n")


# shipwarp's places: (the name typed, where it warps to, the orbit that also counts as already being there)
_WARPS = (
    ("earth", 40979, 50),
    ("namek", 42880, 54),
    ("frigid", 30889, 51),
    ("konack", 27065, 52),
    ("vegeta", 32365, 53),
    ("aether", 41959, 55),
)

_WARP_SYNTAX = "Syntax: shipwarp [ earth | vegeta | namek | konack | aether | frigid | buoy1 | buoy2 | buoy3 ]\r\n"


def _warp_to(ch: Character, vehicle: Object, to: Location) -> None:
    act(
        "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light "
        "disappears and you find your ship in a new location!@n",
        ch,
        to=To.ACTOR,
    )
    act(
        "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light "
        "disappears and you find the ship in a new location!@n",
        ch,
    )
    vehicle.location.send(
        f"{vehicle.short_description} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n",
    )
    vehicle.leave()
    vehicle.put_at(to)
    vehicle.location.send(
        f"@BSuddenly in a flash of blue light @n{vehicle.short_description} @B appears instantly!@n\r\n",
    )


def do_warp(ch: Character, argument: str) -> None:
    """Drive out vehicle in a certain direction."""
    g = ch.world
    arg, _ = take_arg(argument)
    if ch.is_npc():
        return
    if not ch.has_arms():
        ch.send("You have no arms!\r\n")
        return
    if not has_flag(ch, PlayerFlag.PILOTING):
        ch.send("@wYou need to be seated in the pilot's seat.\r\n[Enter: Pilot ready/unready]\r\n")
        return
    controls = find_control(ch)
    if controls is None:
        ch.send("@wYou have nothing to control here!\r\n")
        return
    vehicle = g.vehicle(obj_vnum(controls.value[VAL_CONTROL_VEHICLE]))
    if vehicle is None:
        ch.send("@wYou can't find anything to pilot.\r\n")
        return
    if not arg:
        ch.send(_WARP_SYNTAX)
        return
    places = ("earth", "vegeta", "namek", "konack", "frigid", "aether", "buoy1", "buoy2", "buoy3")
    if not any(arg.lower() == p.lower() for p in places):
        ch.send(_WARP_SYNTAX)
        return
    if RoomFlag.SPACE not in vehicle.location.room_flags:
        ch.send("Your ship needs to be in space to utilize its Instant Travel Warp Accelerator.\r\n")
        return
    if vehicle.item_number != obj_vnum(18400):
        ch.send("Your ship is not outfitted with an Instant Travel Warp Accelerator.\r\n")
        return

    for typed, to, orbit in _WARPS:
        if arg.lower() == typed.lower():
            if vehicle.location in (g.at(to), g.at(orbit)):
                ch.send("Your ship is already there!\r\n")
                return
            _warp_to(ch, vehicle, g.at(to))
            return
    for n, typed in enumerate(("buoy1", "buoy2", "buoy3"), 1):
        if arg.lower() == typed.lower():
            buoy = ch.buoy(n)
            if not buoy:
                ch.send("You have not launched that buoy!\r\n")
                return
            if vehicle.location == buoy:
                ch.send("Your ship is already there!\r\n")
                return
            _warp_to(ch, vehicle, buoy)
            return
    mud_log("ERROR: Ship Instant Warp Failure! Unknown argument!")
    ch.send("ERROR\r\n")


# drive's directions: (the words for it, the direction)
_DRIVE_DIRS = (
    (("north", "n"), Direction.NORTH),
    (("east", "e"), Direction.EAST),
    (("south", "s"), Direction.SOUTH),
    (("west", "w"), Direction.WEST),
    (("up", "u"), Direction.UP),
    (("down", "d"), Direction.DOWN),
    (("northwest", "nw", "northw"), Direction.NORTHWEST),
    (("northeast", "ne", "northe"), Direction.NORTHEAST),
    (("southeast", "se", "southe"), Direction.SOUTHEAST),
    (("southwest", "sw", "southw"), Direction.SOUTHWEST),
    (("inside",), Direction.INSIDE),
    (("outside",), Direction.OUTSIDE),
)

# the wait after a move, by the controls' speed (value 1)
_DRIVE_WAITS = {
    1: int(PULSE_2SEC * 1.5),
    2: PULSE_2SEC,
    3: int(PULSE_1SEC * 1.5),
    4: PULSE_1SEC,
    5: int(PULSE_1SEC * 0.5),
}

# what launching from a planet reaches: (how the room is told, the orbit)
_LAUNCHES = (
    (RoomFlag.EARTH, 50),
    (RoomFlag.FRIGID, 51),
    (RoomFlag.KONACK, 52),
    (RoomFlag.VEGETA, 53),
    (RoomFlag.NAMEK, 54),
    (RoomFlag.AETHER, 55),
    (RoomFlag.YARDRAT, 56),
    (None, 57),  # zenith, by on_zenith()
    (RoomFlag.CERRIA, 198),
    (RoomFlag.KANASSA, 58),
    (RoomFlag.ARLIA, 59),
)

_BUOY_NAMES = ("one", "two", "three")


def _drive_pilot(ch: Character, argument: str, controls: Object, vehicle: Object) -> None:
    arg, rest = take_word(argument)
    arg2 = skip_spaces(rest)

    if controls.value[VAL_CONTROL_FUEL] <= 0:
        ch.send("Your ship doesn't have enough fuel to move.\r\n")
        return

    if not arg:
        ch.send("@wPilot, yes, but where?\r\n")
        return
    if is_abbrev(arg, "into") or is_abbrev(arg, "onto"):  # Driving into another vehicle
        _drive_into_vehicle(ch, vehicle, arg2)
        return
    if is_abbrev(arg, "out") and vehicle.exit(Direction.OUTSIDE) is None:
        _drive_outof_vehicle(ch, vehicle)
        return
    if not has_flag(vehicle, ContainerFlag.CLOSED):
        ch.send("@wThe hatch is open, are you insane!?\r\n")
        return

    for words, dir_ in _DRIVE_DIRS:
        if any(arg.lower() == w.lower() for w in words):
            drive_in_direction(ch, vehicle, dir_)
            wait = _DRIVE_WAITS.get(controls.value[VAL_CONTROL_ENGINE])
            if wait is not None:
                ch.wait = wait
            return

    if arg.lower() == "land":
        _land(ch, vehicle, arg2)
    elif arg.lower() == "launch":
        _launch(ch, controls, vehicle)
    elif arg.lower() == "mark":
        if not arg2 or not any(arg2.lower() == n.lower() for n in ("1", "2", "3")):
            ch.send("@wWhich marker are you wanting to launch? 1, 2, or 3?\r\n")
            return
        if RoomFlag.SPACE not in vehicle.location.room_flags:
            ch.send("@wYou need to be in space to launch a marker buoy.\r\n")
            return
        for n in (1, 2, 3):
            if arg2.lower() == str(n).lower():
                if ch.buoy(n):
                    ch.send("@wYou need to 'deactivate' that marker.\r\n")
                    return
                act("@wYou enter a unique code and launch a marker buoy.@n\r\n", ch, to=To.ACTOR)
                act("@C$n@w manipulates the ship controls.@n\r\n", ch, hide_invisible=False)
                ch.set_buoy(n, vehicle.location)
    elif arg.lower() == "deactivate":
        if not arg2:
            ch.send("@wWhich marker are you wanting to launch? 1, 2, or 3?\r\n")
            return
        if not any(arg2.lower() == n.lower() for n in ("1", "2", "3")):
            ch.send("@wWhich marker are you wanting to deactivate? 1, 2, or 3?\r\n")
            return
        for n in (1, 2, 3):
            if arg2.lower() == str(n).lower():
                if not ch.buoy(n):
                    ch.send("@wYou haven't launched that buoy yet.\r\n")
                    return
                act(
                    f"@wYou enter buoy {_BUOY_NAMES[n - 1]}'s code and command it to deactivate.@n\r\n",
                    ch,
                    to=To.ACTOR,
                )
                act("@C$n@w manipulates the ship controls.@n\r\n", ch, hide_invisible=False)
                ch.set_buoy(n, NOWHERE)
    else:
        ch.send("@wThats not a valid direction.\r\n")
        ch.send("Try one of these.\r\n")
        ch.send("[ north/n  | south/s  | east/e  |  west/w  ]\r\n")
        ch.send("[ up/u | down/d | northeast/ne/northe | northwest/nw/northw]\r\n")
        ch.send("[  southeast/se/southe  |  southwest/sw/southw]\r\n")
        ch.send("[  into  |  onto  |  inside  |  outside  ]@n\r\n")
        ch.send("[ land | launch ]@n\r\n")


def _land(ch: Character, vehicle: Object, arg2: str) -> None:
    g = ch.world
    pads_typed = ("1", "2", "3", "4")
    if not arg2:
        if obj_vnum(46000) <= nn(vehicle.item_number) <= obj_vnum(46099):
            ch.send("@wLand on which pad? 1, 2, 3 or 4?\r\n")
            ch.send("@CSpecial Ship Ability@D: @wpilot land (area name)\n@GExample@D: @wpilot land Nexus City\r\n")
            _disp_ship_locations(ch, vehicle)
        else:
            ch.send("@wLand on which pad? 1, 2, 3 or 4?\r\n")
        return
    land_location: room_vnum | None = room_vnum(50)
    on_pad = any(arg2.lower() == p.lower() for p in pads_typed)
    if nn(vehicle.item_number) > obj_vnum(46099):
        if not on_pad:
            ch.send("@wLand on which pad? 1, 2, 3 or 4?\r\n")
            return
    elif not on_pad:
        land_location = _ship_land_location(ch, vehicle, arg2)

    # an empty optional is below everything, as the C++ compares it
    crashing = land_location is not None and land_location > room_vnum(50)

    # For Earth
    act("@wYou set the controls to descend.@n", ch, to=To.ACTOR)
    act("@C$n @wmanipulates the ship controls.@n", ch, hide_invisible=False)
    act("@RThe ship rocks and shakes as it descends through the atmosphere!@n", ch, to=To.ACTOR)
    act("@RThe ship rocks and shakes as it descends through the atmosphere!@n", ch, hide_invisible=False)
    if not crashing:
        act("@wThe ship has landed.@n", ch, to=To.ACTOR)
        act("@wThe ship has landed.@n", ch, hide_invisible=False)
    if crashing:
        act("@wThe ship slams into the ground and forms a small crater!@n", ch, to=To.ACTOR)
        act("@wThe ship slams into the ground and forms a small crater!@n", ch, hide_invisible=False)
        vehicle.leave()
        vehicle.put_at(g.at(land_location))
    else:
        where = vehicle.location
        orbit = _PADS.get(raw_or_none(where.vnum))
        if orbit is None:
            ch.send("@wYou are not where you can land, you need to be in a planet's low orbit.@n\r\n")
        else:
            pads, aborts = orbit
            pad = next((room for typed, room in pads if arg2.lower() == typed.lower()), None)
            if pad is not None:
                vehicle.leave()
                vehicle.put_at(g.at(pad))
            elif aborts:
                act("@wLanding sequence aborted, improper coordinates.@n", ch, to=To.ACTOR)
                act("@wLanding sequence aborted, improper coordinates.@n", ch, hide_invisible=False)
    if not crashing:
        buf3 = f"{vehicle.short_description} @wcomes in from above and slowly settles on the launch-pad.@n\r\n"
        look_at_room(vehicle.location, ch, 0)
        vehicle.location.send(buf3)
    else:
        buf3 = f"{vehicle.short_description} @wcomes in from above and slams into the ground!@n\r\n"
        if (r := vehicle.location.place) is not None:
            r.dmg = min(r.dmg + 1, 10)
        look_at_room(vehicle.location, ch, 0)
        vehicle.location.send(buf3)


def _launch(ch: Character, controls: Object, vehicle: Object) -> None:
    g = ch.world
    here = vehicle.location
    orbit = next(
        (o for flag, o in _LAUNCHES if (here.on_zenith() if flag is None else flag in here.room_flags)),
        None,
    )
    if orbit is None:
        ch.send("@wYou are not on a planet.@n\r\n")
        return
    act("@wYou set the controls to launch.@n", ch, to=To.ACTOR)
    act("@C$n @wmanipulates the ship controls.@n", ch, hide_invisible=False)
    act("@RThe ship shudders as it launches up into the sky!@n", ch, to=To.ACTOR)
    act("@RThe ship shudders as it launches up into the sky!@n", ch, hide_invisible=False)
    act("@wThe ship has reached low orbit.@n", ch, to=To.ACTOR)
    act("@wThe ship has reached low orbit.@n", ch, hide_invisible=False)
    vehicle.location.send(f"@R{vehicle.short_description} @Rshudders before blasting off into the sky!@n")
    if controls.value[VAL_CONTROL_FUEL_TICKS] < 5:
        controls.value[VAL_CONTROL_FUEL_TICKS] += 1
    else:
        controls.value[VAL_CONTROL_FUEL_TICKS] = 0
        controls.value[VAL_CONTROL_FUEL] -= 1
        if controls.value[VAL_CONTROL_FUEL] < 0:
            controls.value[VAL_CONTROL_FUEL] = 0
    vehicle.leave()
    vehicle.put_at(g.at(orbit))
    look_at_room(vehicle.location, ch, 0)
    fuel = controls.value[VAL_CONTROL_FUEL]
    ch.send(f"@RFUEL@D: {'@G' if fuel >= 200 else '@Y' if fuel >= 100 else '@r'}{add_commas(fuel)}@n\r\n")


# ---- Vehicles ----


def vehicle_at_controls(ch: Character) -> Structure | None:
    """The Vehicle whose controls tile ch is on, if they are."""
    where = ch.location
    if where.grid is None or where.grid.kind is not GridKind.VEHICLE or where.at is None:
        return None
    v = inside_of(where)
    layout = v.layout if v is not None else None
    return v if layout is not None and layout.controls == where.at else None


def _burn_fuel(v: Structure) -> None:
    """A unit of fuel every sixth move, as a ship's controls burn it."""
    if v.burned < 5:
        v.burned += 1
    else:
        v.burned = 0
        v.fuel = max(0, v.fuel - 1)


def _moved(ch: Character, v: Structure, saw: str) -> None:
    """After it moved: saved; those inside hear its engines, its pilot sees where it is, and those there see it come
    (saw: what they see)."""
    save_structure(ch.world, v)
    for tile in list(v.tiles.values()):
        for other in list(tile.occupants):
            if other is not ch:
                other.send(f"{_ROAR}\r\n")
    ch.send("@wThe ship flies onward:\r\n")
    look_at_room(v.standing, ch, 0)
    if v.layout is not None and v.layout.fuel:
        ch.send(f"@RFUEL@D: {'@G' if v.fuel >= 200 else '@Y' if v.fuel >= 100 else '@r'}{add_commas(v.fuel)}@n\r\n")
    v.standing.send(saw)


def _vehicle_in_direction(ch: Character, v: Structure, dir_: Direction) -> None:
    """The Vehicle driven a step that way, if the place there takes vehicles (a VEHICLE or SPACE room, or a tile of a
    space Area)."""
    was_in = v.standing
    ex = was_in.exit(dir_)
    if ex is None or not ex.to_room or not ex.to_room.exists():
        ch.send(f"@wApparently {dir_.label} doesn't exist there.\r\n")
    elif ExitFlag.CLOSED in ex.exit_info:
        ch.send(f"@wThe {fname(ex.keyword)} seems to be closed.\r\n" if ex.keyword else "@wIt seems to be closed.\r\n")
    elif not ex.to_room.room_flags & (RoomFlag.VEHICLE | RoomFlag.SPACE) or v.would_hold_itself(ex.to_room):
        ch.send("@wThe ship can't fit there!\r\n")
    else:
        to = ex.to_room
        name = v.short_description
        was_in.send(f"{name.capitalize()} @wflies {dir_.label}.\r\n")
        v.place_at(to)
        _burn_fuel(v)
        _moved(ch, v, f"{name.capitalize()} @wflies in from the {dir_.reverse().label}.\r\n")


def _vehicle_into(ch: Character, v: Structure, word: str) -> None:
    """Driven into a Vehicle standing where it is, one whose entrance takes vehicles."""
    if not word:
        ch.send("@wDrive into what?\r\n")
        return
    carrier = found_here(ch, word, v.standing)
    entrance = carrier.entrance() if carrier is not None else None
    if carrier is None:
        ch.send("@wNothing here by that name!\r\n")
    elif carrier is v:
        ch.send("@wMy, we are in a clever mood today, aren't we.\r\n")
    elif carrier.kind is not GridKind.VEHICLE:
        ch.send("@wThat's not a ship.\r\n")
    elif entrance is None or RoomFlag.VEHICLE not in entrance.location.room_flags:
        ch.send("@wThat ship can't carry other ships.\r\n")
    elif v.would_hold_itself(entrance.location):
        ch.send("@wMy, we are in a clever mood today, aren't we.\r\n")
    else:
        name, its = v.short_description, carrier.short_description
        v.standing.send(f"{name.capitalize()} @wenters {its}.\r\n")
        v.place_at(entrance.location)
        _moved(ch, v, f"{name.capitalize()} @wenters.\r\n")


def _vehicle_out(ch: Character, v: Structure, carrier: Structure) -> None:
    """Driven out of the one it's in, to where that stands."""
    name, its = v.short_description, carrier.short_description
    v.standing.send(f"{name.capitalize()} @wexits {its}.\r\n")
    v.place_at(carrier.standing)
    _moved(ch, v, f"{name.capitalize()} @wflies out of {its}.\r\n")


def _drive_vehicle(ch: Character, argument: str, v: Structure) -> None:
    arg, rest = take_word(argument)
    arg2 = skip_spaces(rest)
    if v.fuel <= 0:
        ch.send("Your ship doesn't have enough fuel to move.\r\n")
        return
    if not arg:
        ch.send("@wPilot, yes, but where?\r\n")
        return
    if is_abbrev(arg, "into") or is_abbrev(arg, "onto"):
        _vehicle_into(ch, v, arg2)
        return
    carrier = inside_of(v.standing)
    if is_abbrev(arg, "out") and carrier is not None:
        _vehicle_out(ch, v, carrier)
        return
    if v.hatch is Hatch.OPEN:
        ch.send("@wThe hatch is open, are you insane!?\r\n")
        return
    for words, dir_ in _DRIVE_DIRS:
        if any(arg.lower() == w.lower() for w in words):
            _vehicle_in_direction(ch, v, dir_)
            wait = _DRIVE_WAITS.get(v.layout.speed if v.layout is not None else 0)
            if wait is not None:
                ch.wait = wait
            return
    if arg.lower() in ("land", "launch", "mark", "deactivate"):
        ch.send("@wThis ship can't do that yet.\r\n")  # (they want room numbers: see the module's docstring)
        return
    ch.send("@wThats not a valid direction.\r\n")
    ch.send("Try one of these.\r\n")
    ch.send("[ north/n  | south/s  | east/e  |  west/w  ]\r\n")
    ch.send("[ up/u | down/d | northeast/ne/northe | northwest/nw/northw]\r\n")
    ch.send("[  southeast/se/southe  |  southwest/sw/southw]\r\n")
    ch.send("[  into  |  onto  |  inside  |  outside  |  out  ]@n\r\n")


def do_drive(ch: Character, argument: str) -> None:
    g = ch.world
    arg3, _ = take_arg(argument)

    if not ch.has_arms():
        ch.send("You have no arms!\r\n")
        return

    if arg3.lower() == "unready" and not ch.is_npc():
        if not has_flag(ch, PlayerFlag.PILOTING):
            ch.send("You are already not flying the ship!\r\n")
            return
        act("@w$n stands up and stops piloting the ship.", ch)
        ch.send("@wYou stand up from the pilot's seat.\r\n")
        ch.position = Position.STANDING
        set_flag(ch, PlayerFlag.PILOTING, False)
        return
    if arg3.lower() == "ready" and not ch.is_npc():
        if find_control(ch) is None and vehicle_at_controls(ch) is None:
            ch.send("@wYou have nothing to control here!\r\n")
            return
        if has_flag(ch, PlayerFlag.PILOTING):
            ch.send("@wYou are already piloting the ship, try [pilot unready].\r\n")
            return
        if ch.carried_character() is not None:
            ch.send("@wYou are busy carrying someone.\r\n")
            return
        if ch.drag is not None:
            ch.send("@wYou are busy dragging someone.\r\n")
            return
        for d in g.each_connection():
            if not desc_is_playing(d):
                continue
            other = nn(d.character)
            if other is ch:
                continue
            if has_flag(other, PlayerFlag.PILOTING) and other.location == ch.location:
                ch.send(f"@w{other.display_name()} is already piloting the ship!\r\n")
                return
        set_flag(ch, PlayerFlag.PILOTING, True)
        act("@w$n sits down and begins piloting the ship.", ch)
        ch.position = Position.SITTING
        ch.send("@wYou take a seat in the pilot's chair.\r\n")
        return

    if not has_flag(ch, PlayerFlag.PILOTING):
        ch.send("@wYou need to be seated in the pilot's seat.\r\n[Enter: Pilot ready/unready]\r\n")
        return
    if ch.position < Position.SLEEPING:
        ch.send("@wYou can't see anything but stars!\r\n")
        return
    if has_flag(ch, AffFlag.BLIND):
        ch.send("@wYou can't see a damned thing, you're blind!\r\n")
        return
    if ch.location.is_dark() and not ch.can_see_in_dark():
        ch.send("@wIt is pitch black...\r\n")
        return
    driven = vehicle_at_controls(ch)
    if driven is not None:
        _drive_vehicle(ch, argument, driven)
        return
    controls = find_control(ch)
    if controls is None:
        ch.send("@wYou have nothing to control here!\r\n")
        return
    if controls.forbids_alignment_of(ch) or invalid_class(ch, controls) or invalid_race(ch, controls):
        act("@wYou are zapped by $p@w and instantly step away from it.", ch, controls, to=To.ACTOR)
        act("@w$n@w is zapped by $p@w and instantly steps away from it.", ch, controls, hide_invisible=False)
        return
    vehicle = g.vehicle(obj_vnum(controls.value[VAL_CONTROL_VEHICLE]))
    if vehicle is None:
        ch.send("@wYou can't find anything to pilot.\r\n")
        return
    _drive_pilot(ch, argument, controls, vehicle)
