"""Vehicles, as libs/dbat/src/systems/vehicles.cpp: so far finding a ship's controls."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    ITEM_CONTROL,
    ITEM_HATCH,
    ITEM_VEHICLE,
    NUM_OF_DIRS,
    NUM_WEARS,
    OUTDIR,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    PULSE_1SEC,
    PULSE_2SEC,
    act_to,
    aff_flag,
    container_flag,
    dirs,
    exit_flag,
    player_flag,
    rev_dir,
    room_flag,
)
from dbat.entities.accessors import (
    char_get_desc,
    char_get_drag,
    char_get_in_room,
    char_get_position,
    char_get_radar1,
    char_get_radar2,
    char_get_radar3,
    char_set_position,
    char_set_radar1,
    char_set_radar2,
    char_set_radar3,
    char_set_wait,
    exit_keyword,
    obj_get_in_room,
    obj_get_short_description,
    obj_get_type_flag,
    obj_get_value,
    obj_set_value,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_can_go,
    char_can_see_in_dark,
    char_can_see_obj,
    char_get_carrying,
    char_get_name,
    char_has_arms,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    room_planet_zenith,
    send_to_char,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.iterate import char_inventory, each_desc, obj_list, room_contents
from dbat.entities.object_utils import obj_val_flagged
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import find_vehicle_by_vnum, invalid_align, obj_from_room, obj_get_exit, obj_to_room
from dbat.entities.room_utils import (
    room_contents_slot,
    room_flagged,
    room_get_dir_option,
    room_get_dmg,
    room_is_dark,
    room_of,
    room_set_dmg,
)
from dbat.net.messages import act, act_target, send_to_room
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, obj_data, obj_vnum, room_vnum
from dbat.systems.class_ import invalid_class
from dbat.systems.races import invalid_race
from dbat.systems.search import get_obj_in_list_vis, search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas, fname, is_abbrev, str_eq_nocase
from dbat.vnum import raw_or_none

__all__ = ["do_drive", "do_warp", "drive_in_direction", "find_control"]


def _get_obj_in_list_type(g: GameWorld, type_: int, list_: id_list) -> obj_data | None:
    return next((i for i in obj_list(g, list_) if i.type_flag == type_), None)


def find_control(g: GameWorld, ch: char_data) -> obj_data | None:
    """The controls ch can reach: in the room, carried, or worn."""
    room = room_of(g, ch.in_room)
    controls = _get_obj_in_list_type(g, ITEM_CONTROL, room.contents if room is not None else id_list())
    if controls is None:
        for item in char_inventory(g, ch):
            if controls is not None:
                break
            if char_can_see_obj(g, ch, item) and item.type_flag == ITEM_CONTROL:
                controls = item
    if controls is None:
        j = 0
        while j < NUM_WEARS and controls is None:
            eq = ch.equipment[j]
            if eq is not None and char_can_see_obj(g, ch, eq) and eq.type_flag == ITEM_CONTROL:
                controls = eq
            j += 1
    return controls


def drive_in_direction(g: GameWorld, ch: char_data, vehicle: obj_data, dir_: int) -> None:
    """The ship flown a room that way, burning fuel, if it can go."""
    ex = obj_get_exit(g, vehicle, dir_)
    if ex is None or ex.to_room is None:
        send_to_char(g, ch, "@wApparently {} doesn't exist there.\r\n", dirs[dir_])
    elif ex.exit_info.test(exit_flag.closed):
        # But the door is closed
        if exit_keyword(ex):
            send_to_char(g, ch, "@wThe {} seems to be closed.\r\n", fname(exit_keyword(ex)))
        else:
            send_to_char(g, ch, "@wIt seems to be closed.\r\n")
    elif not room_flagged(g, ex.to_room, room_flag.vehicle) and not room_flagged(g, ex.to_room, room_flag.space):
        # But the vehicle can't go that way
        send_to_char(g, ch, "@wThe ship can't fit there!\r\n")
    else:
        # But nothing!  Let's go that way!
        send_to_room(
            g,
            obj_get_in_room(vehicle),
            str_format("{} @wflies {}.\n\r", obj_get_short_description(vehicle), dirs[dir_]),
        )

        was_in = obj_get_in_room(vehicle)
        obj_from_room(g, vehicle)
        obj_to_room(g, vehicle, nn(room_get_dir_option(g, was_in, dir_)).to_room)
        controls = find_control(g, ch)
        if controls is not None:
            if obj_get_value(controls, 3) < 5:
                obj_set_value(controls, 3, obj_get_value(controls, 3) + 1)
            else:
                obj_set_value(controls, 3, 0)
                obj_set_value(controls, 2, obj_get_value(controls, 2) - 1)
                if obj_get_value(controls, 2) < 0:
                    obj_set_value(controls, 2, 0)

        for hatch in room_contents(g, room_vnum(obj_get_value(vehicle, 0))):
            if obj_get_type_flag(hatch) == ITEM_HATCH:
                obj_set_value(hatch, 3, raw_or_none(obj_get_in_room(vehicle)))

        is_in = obj_get_in_room(vehicle)

        if char_get_desc(ch) is not None:
            act(
                g,
                "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        send_to_char(g, ch, "@wThe ship flies onward:\r\n")
        look_at_room(g, is_in, ch, 0)
        if controls is not None:
            fuel = obj_get_value(controls, 2)
            send_to_char(
                g, ch, "@RFUEL@D: {}{}@n\r\n", "@G" if fuel >= 200 else "@Y" if fuel >= 100 else "@r", add_commas(fuel)
            )
        for door in range(NUM_OF_DIRS):
            if char_can_go(g, ch, door):
                send_to_room(
                    g,
                    nn(room_get_dir_option(g, ch.in_room, door)).to_room,
                    "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.\r\n",
                )
        send_to_room(
            g,
            is_in,
            str_format("{} @wflies in from the {}.\r\n", obj_get_short_description(vehicle), dirs[rev_dir[dir_]]),
        )


# What a ship sees from each planet's low orbit: (the room it orbits, the lines)
_SHIP_LOCATIONS = {
    50: ("@D------------------[ @GEarth@D ]------------------@c\n",
         "Nexus City, South Ocean, Nexus field, Cherry Blossom Mountain,\n",
         "Sandy Desert, Northern Plains, Korin's Tower, Kami's Lookout,\n",
         "Shadow Forest, Decrepit Area, West City, Hercule Beach, Satan City.\n",
         "@D---------------------------------------------@n\n"),
    51: ("@D------------------[ @CFrigid@D ]------------------@c\n",
         "Ice Crown City, Ice Highway, Topica Snowfield, Glug's Volcano,\n",
         "Platonic Sea, Slave City, Acturian Woods, Desolate Demesne,\n",
         "Chateau Ishran, Wyrm Spine Mountain, Cloud Ruler Temple, Koltoan mine.\n",
         "@D---------------------------------------------@n\n"),
    52: ("@D------------------[ @MKonack@D ]------------------@c\n",
         "Great Oroist Temple, Elzthuan Forest, Mazori Farm, Dres,\n",
         "Colvian Farm, St Alucia, Meridius Memorial, Desert of Illusion,\n",
         "Plains of Confusion, Turlon Fair, Wetlands, Kerberos,\n",
         "Shaeras Mansion, Slavinus Ravine, Furian Citadel.\n",
         "@D---------------------------------------------@n\n"),
    53: ("@D------------------[ @YVegeta@D ]------------------@c\n",
         "Vegetos City, Blood Dunes, Ancestral Mountains, Destopa Swamp,\n",
         "Pride Forest, Pride tower, Ruby Cave.\n",
         "@D---------------------------------------------@n\n"),
    198: ("@D------------------[ @MCerria@D ]------------------@c\n",
          "Cerria Colony, Fistarl Volcano, Crystalline Forest.\n",
          "@D---------------------------------------------@n\n"),
    54: ("@D------------------[ @gNamek@D ]------------------@c\n",
         "Senzu Village, Guru's House, Crystalline Cave, Elder Village,\n",
         "Frieza's Ship, Kakureta Village.\n",
         "@D---------------------------------------------@n\n"),
    55: ("@D------------------[ @BAether@D ]-----------------@c\n",  # quirk: shown twice
         "Haven City, Serenity Lake, Kaiju Forest, Ortusian Temple,\n",
         "Silent Glade.\n",
         "@D--------------------------------------------@n\n",
         "@D------------------[ @BAether@D ]-----------------@c\n",
         "Haven City, Serenity Lake, Kaiju Forest, Ortusian Temple,\n",
         "Silent Glade.\n",
         "@D--------------------------------------------@n\n"),
    56: ("@D-----------------[ @mYardrat@D ]-----------------@c\n",
         "Yardra City, Jade Forest, Jade Cliffs, Mount Valaria.\n",
         "@D-------------------------------------------@n\n"),
    57: ("@D-----------------[ @CZennith@D ]-----------------@c\n",
         "Utatlan City, Zenith Jungle, Ancient Castle.\n",
         "@D-------------------------------------------@n\n"),
    58: ("@D-----------------[ @CKanassa@D ]-----------------@c\n",
         "Aquis City, Yunkai Pirate Base.\n",
         "@D-------------------------------------------@n\n"),
    59: ("@D------------------[ @MArlia@D ]------------------@c\n",
         "Janacre, Arlian Wasteland, Arlia Mine, Kemabra Wastes.\n",
         "@D---------------------------------------------@n\n"),
}  # fmt: skip


def _disp_ship_locations(g: GameWorld, ch: char_data, vehicle: obj_data) -> None:
    where = obj_get_in_room(vehicle)
    lines = _SHIP_LOCATIONS.get(where.value) if where is not None else None
    if lines is None:
        send_to_char(g, ch, "You are not above a planet!\r\n")
        return
    for line in lines:
        send_to_char(g, ch, line)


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


def _ship_land_location(g: GameWorld, ch: char_data, vehicle: obj_data, arg: str) -> room_vnum | None:
    where = obj_get_in_room(vehicle)
    orbit = _LANDINGS.get(where.value) if where is not None else None
    if orbit is None:
        send_to_char(g, ch, "You are not above a planet!\r\n")
        return None
    places, unknown, fallback = orbit
    for name, room, spread in places:
        if str_eq_nocase(arg, name):
            return room_vnum(room + rand_number(g, spread[0], spread[1])) if spread is not None else room_vnum(room)
    send_to_char(g, ch, unknown)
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


def _drive_into_vehicle(g: GameWorld, ch: char_data, vehicle: obj_data, arg: str) -> None:
    if not arg:
        send_to_char(g, ch, "@wDrive into what?\r\n")
        return
    vehicle_in_out = get_obj_in_list_vis(g, ch, search_target(arg),
                                         room_contents_slot(g, obj_get_in_room(vehicle)) or id_list())  # fmt: skip
    if vehicle_in_out is None:
        send_to_char(g, ch, "@wNothing here by that name!\r\n")
    elif obj_get_type_flag(vehicle_in_out) != ITEM_VEHICLE:
        send_to_char(g, ch, "@wThat's not a ship.\r\n")
    elif vehicle is vehicle_in_out:
        send_to_char(g, ch, "@wMy, we are in a clever mood today, aren't we.\r\n")
    else:
        is_going_to = room_vnum(obj_get_value(vehicle_in_out, 0))
        if not room_flagged(g, is_going_to, room_flag.vehicle):
            send_to_char(g, ch, "@wThat ship can't carry other ships.")
        else:
            send_to_room(g, obj_get_in_room(vehicle), str_format("{} @wenters {}.\n\r", obj_get_short_description(vehicle),
                                                                 obj_get_short_description(vehicle_in_out)))  # fmt: skip
            obj_from_room(g, vehicle)
            obj_to_room(g, vehicle, is_going_to)
            is_in = obj_get_in_room(vehicle)
            if char_get_desc(ch) is not None:
                act(g, "", True, ch, None, None, act_target(act_to.room))
            send_to_char(g, ch, "@wThe ship flies onward:\r\n")
            look_at_room(g, obj_get_in_room(vehicle), ch, 0)
            send_to_room(g, is_in, str_format("{} @wenters.\r\n", obj_get_short_description(vehicle)))


def _drive_outof_vehicle(g: GameWorld, ch: char_data, vehicle: obj_data) -> None:
    """Drive our vehicle out of another vehicle."""
    hatch = _get_obj_in_list_type(g, ITEM_HATCH, room_contents_slot(g, obj_get_in_room(vehicle)) or id_list())
    if hatch is None:
        send_to_char(g, ch, "@wNowhere to pilot out of.\r\n")
        return
    vehicle_in_out = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(hatch, 0)))
    if vehicle_in_out is None:
        send_to_char(g, ch, "@wYou can't pilot out anywhere!\r\n")
        return
    send_to_room(g, obj_get_in_room(vehicle), str_format("{} @wexits {}.\r\n", obj_get_short_description(vehicle),
                                                         obj_get_short_description(vehicle_in_out)))  # fmt: skip
    obj_from_room(g, vehicle)
    obj_to_room(g, vehicle, obj_get_in_room(vehicle_in_out))

    roar = "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves."
    if char_get_desc(ch) is not None:
        act(g, roar, True, ch, None, None, act_target(act_to.room))
    send_to_char(g, ch, "@wThe ship flies onward:\r\n")
    look_at_room(g, obj_get_in_room(vehicle), ch, 0)
    for door in range(NUM_OF_DIRS):
        if char_can_go(g, ch, door):
            send_to_room(g, nn(room_get_dir_option(g, char_get_in_room(ch), door)).to_room, roar + "\r\n")
    send_to_room(g, obj_get_in_room(vehicle), str_format("{} @wflies out of {}.\r\n", obj_get_short_description(vehicle),
                                                         obj_get_short_description(vehicle_in_out)))  # fmt: skip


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


def _warp_to(g: GameWorld, ch: char_data, vehicle: obj_data, to: room_vnum | None) -> None:
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n",
        True, ch, None, None, act_target(act_to.actor))  # fmt: skip
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n",
        True, ch, None, None, act_target(act_to.room))  # fmt: skip
    send_to_room(g, obj_get_in_room(vehicle), str_format(
        "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle)))  # fmt: skip
    obj_from_room(g, vehicle)
    obj_to_room(g, vehicle, to)
    send_to_room(g, obj_get_in_room(vehicle), str_format(
        "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle)))  # fmt: skip


def do_warp(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Drive out vehicle in a certain direction."""
    arg, _ = take_arg(argument)
    if char_is_npc(ch):
        return
    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no arms!\r\n")
        return
    if not char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "@wYou need to be seated in the pilot's seat.\r\n[Enter: Pilot ready/unready]\r\n")
        return
    controls = find_control(g, ch)
    if controls is None:
        send_to_char(g, ch, "@wYou have nothing to control here!\r\n")
        return
    vehicle = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(controls, 0)))
    if vehicle is None:
        send_to_char(g, ch, "@wYou can't find anything to pilot.\r\n")
        return
    if not arg:
        send_to_char(g, ch, _WARP_SYNTAX)
        return
    places = ("earth", "vegeta", "namek", "konack", "frigid", "aether", "buoy1", "buoy2", "buoy3")
    if not any(str_eq_nocase(arg, p) for p in places):
        send_to_char(g, ch, _WARP_SYNTAX)
        return
    # quirk: asks of room 1 or room 0, the negation of where the ship is
    if room_flagged(g, room_vnum(1 if obj_get_in_room(vehicle) == room_vnum(0) else 0), room_flag.space):
        send_to_char(g, ch, "Your ship needs to be in space to utilize its Instant Travel Warp Accelerator.\r\n")
        return
    if obj_get_vnum(g, vehicle) != obj_vnum(18400):
        send_to_char(g, ch, "Your ship is not outfitted with an Instant Travel Warp Accelerator.\r\n")
        return

    for typed, to, orbit in _WARPS:
        if str_eq_nocase(arg, typed):
            if obj_get_in_room(vehicle) in (room_vnum(to), room_vnum(orbit)):
                send_to_char(g, ch, "Your ship is already there!\r\n")
                return
            _warp_to(g, ch, vehicle, room_vnum(to))
            return
    for n, typed in enumerate(("buoy1", "buoy2", "buoy3"), 1):
        if str_eq_nocase(arg, typed):
            buoy = _buoy(ch, n)
            if buoy is None or buoy <= room_vnum(0):
                send_to_char(g, ch, "You have not launched that buoy!\r\n")
                return
            if obj_get_in_room(vehicle) == buoy:
                send_to_char(g, ch, "Your ship is already there!\r\n")
                return
            _warp_to(g, ch, vehicle, buoy)
            return
    mud_log("ERROR: Ship Instant Warp Failure! Unknown argument!")
    send_to_char(g, ch, "ERROR\r\n")


def _buoy(ch: char_data, n: int) -> room_vnum | None:
    return char_get_radar1(ch) if n == 1 else char_get_radar2(ch) if n == 2 else char_get_radar3(ch)


def _set_buoy(ch: char_data, n: int, v: room_vnum | None) -> None:
    if n == 1:
        char_set_radar1(ch, v)
    elif n == 2:
        char_set_radar2(ch, v)
    else:
        char_set_radar3(ch, v)


def _launched(buoy: room_vnum | None) -> bool:
    """Whether a buoy's room is past 0 (none counts as below everything, as an empty optional does)."""
    return buoy is not None and buoy > room_vnum(0)


# drive's directions: (the words for it, the direction)
_DRIVE_DIRS = (
    (("north", "n"), 0),
    (("east", "e"), 1),
    (("south", "s"), 2),
    (("west", "w"), 3),
    (("up", "u"), 4),
    (("down", "d"), 5),
    (("northwest", "nw", "northw"), 6),
    (("northeast", "ne", "northe"), 7),
    (("southeast", "se", "southe"), 8),
    (("southwest", "sw", "southw"), 9),
    (("inside",), 10),
    (("outside",), 11),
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
    (room_flag.earth, 50),
    (room_flag.frigid, 51),
    (room_flag.konack, 52),
    (room_flag.vegeta, 53),
    (room_flag.namek, 54),
    (room_flag.aether, 55),
    (room_flag.yardrat, 56),
    (None, 57),  # zenith, by room_planet_zenith()
    (room_flag.cerria, 198),
    (room_flag.kanassa, 58),
    (room_flag.arlia, 59),
)

_BUOY_NAMES = ("one", "two", "three")


def _drive_pilot(g: GameWorld, ch: char_data, argument: str, controls: obj_data, vehicle: obj_data) -> None:
    arg, rest = take_word(argument)
    arg2 = skip_spaces(rest)

    if obj_get_value(controls, 2) <= 0:
        send_to_char(g, ch, "Your ship doesn't have enough fuel to move.\r\n")
        return

    if not arg:
        send_to_char(g, ch, "@wPilot, yes, but where?\r\n")
        return
    if is_abbrev(arg, "into") or is_abbrev(arg, "onto"):  # Driving into another vehicle
        _drive_into_vehicle(g, ch, vehicle, arg2)
        return
    if is_abbrev(arg, "out") and obj_get_exit(g, vehicle, OUTDIR) is None:
        _drive_outof_vehicle(g, ch, vehicle)
        return
    if not obj_val_flagged(vehicle, container_flag.closed):
        send_to_char(g, ch, "@wThe hatch is open, are you insane!?\r\n")
        return

    for words, dir_ in _DRIVE_DIRS:
        if any(str_eq_nocase(arg, w) for w in words):
            drive_in_direction(g, ch, vehicle, dir_)
            wait = _DRIVE_WAITS.get(obj_get_value(controls, 1))
            if wait is not None:
                char_set_wait(ch, wait)
            return

    if str_eq_nocase(arg, "land"):
        _land(g, ch, vehicle, arg2)
    elif str_eq_nocase(arg, "launch"):
        _launch(g, ch, controls, vehicle)
    elif str_eq_nocase(arg, "mark"):
        if not arg2 or not any(str_eq_nocase(arg2, n) for n in ("1", "2", "3")):
            send_to_char(g, ch, "@wWhich marker are you wanting to launch? 1, 2, or 3?\r\n")
            return
        if not room_flagged(g, obj_get_in_room(vehicle), room_flag.space):
            send_to_char(g, ch, "@wYou need to be in space to launch a marker buoy.\r\n")
            return
        for n in (1, 2, 3):
            if str_eq_nocase(arg2, str(n)):
                if _launched(_buoy(ch, n)):
                    send_to_char(g, ch, "@wYou need to 'deactivate' that marker.\r\n")
                    return
                act(g, "@wYou enter a unique code and launch a marker buoy.@n\r\n", False, ch, None, None,
                    act_target(act_to.actor))  # fmt: skip
                act(g, "@C$n@w manipulates the ship controls.@n\r\n", False, ch, None, None, act_target(act_to.room))
                _set_buoy(ch, n, obj_get_in_room(vehicle))
    elif str_eq_nocase(arg, "deactivate"):
        if not arg2:
            send_to_char(g, ch, "@wWhich marker are you wanting to launch? 1, 2, or 3?\r\n")
            return
        if not any(str_eq_nocase(arg2, n) for n in ("1", "2", "3")):
            send_to_char(g, ch, "@wWhich marker are you wanting to deactivate? 1, 2, or 3?\r\n")
            return
        for n in (1, 2, 3):
            if str_eq_nocase(arg2, str(n)):
                if not _launched(_buoy(ch, n)):
                    send_to_char(g, ch, "@wYou haven't launched that buoy yet.\r\n")
                    return
                act(g, str_format("@wYou enter buoy {}'s code and command it to deactivate.@n\r\n", _BUOY_NAMES[n - 1]),
                    False, ch, None, None, act_target(act_to.actor))  # fmt: skip
                act(g, "@C$n@w manipulates the ship controls.@n\r\n", False, ch, None, None, act_target(act_to.room))
                _set_buoy(ch, n, room_vnum(0))
    else:
        send_to_char(g, ch, "@wThats not a valid direction.\r\n")
        send_to_char(g, ch, "Try one of these.\r\n")
        send_to_char(g, ch, "[ north/n  | south/s  | east/e  |  west/w  ]\r\n")
        send_to_char(g, ch, "[ up/u | down/d | northeast/ne/northe | northwest/nw/northw]\r\n")
        send_to_char(g, ch, "[  southeast/se/southe  |  southwest/sw/southw]\r\n")
        send_to_char(g, ch, "[  into  |  onto  |  inside  |  outside  ]@n\r\n")
        send_to_char(g, ch, "[ land | launch ]@n\r\n")


def _land(g: GameWorld, ch: char_data, vehicle: obj_data, arg2: str) -> None:
    pads_typed = ("1", "2", "3", "4")
    if not arg2:
        if obj_vnum(46000) <= nn(obj_get_vnum(g, vehicle)) <= obj_vnum(46099):
            send_to_char(g, ch, "@wLand on which pad? 1, 2, 3 or 4?\r\n")
            send_to_char(g, ch, "@CSpecial Ship Ability@D: @wpilot land (area name)\n@GExample@D: @wpilot land Nexus City\r\n")  # fmt: skip
            _disp_ship_locations(g, ch, vehicle)
        else:
            send_to_char(g, ch, "@wLand on which pad? 1, 2, 3 or 4?\r\n")
        return
    land_location: room_vnum | None = room_vnum(50)
    on_pad = any(str_eq_nocase(arg2, p) for p in pads_typed)
    if nn(obj_get_vnum(g, vehicle)) > obj_vnum(46099):
        if not on_pad:
            send_to_char(g, ch, "@wLand on which pad? 1, 2, 3 or 4?\r\n")
            return
    elif not on_pad:
        land_location = _ship_land_location(g, ch, vehicle, arg2)

    # an empty optional is below everything, as the C++ compares it
    crashing = land_location is not None and land_location > room_vnum(50)

    # For Earth
    act(g, "@wYou set the controls to descend.@n", False, ch, None, None, act_target(act_to.actor))
    act(g, "@C$n @wmanipulates the ship controls.@n", False, ch, None, None, act_target(act_to.room))
    act(g, "@RThe ship rocks and shakes as it descends through the atmosphere!@n", False, ch, None, None,
        act_target(act_to.actor))  # fmt: skip
    act(g, "@RThe ship rocks and shakes as it descends through the atmosphere!@n", False, ch, None, None,
        act_target(act_to.room))  # fmt: skip
    if not crashing:
        act(g, "@wThe ship has landed.@n", False, ch, None, None, act_target(act_to.actor))
        act(g, "@wThe ship has landed.@n", False, ch, None, None, act_target(act_to.room))
    if crashing:
        act(g, "@wThe ship slams into the ground and forms a small crater!@n", False, ch, None, None,
            act_target(act_to.actor))  # fmt: skip
        act(g, "@wThe ship slams into the ground and forms a small crater!@n", False, ch, None, None,
            act_target(act_to.room))  # fmt: skip
        obj_from_room(g, vehicle)
        obj_to_room(g, vehicle, land_location)
    else:
        where = obj_get_in_room(vehicle)
        orbit = _PADS.get(where.value) if where is not None else None
        if orbit is None:
            send_to_char(g, ch, "@wYou are not where you can land, you need to be in a planet's low orbit.@n\r\n")
        else:
            pads, aborts = orbit
            pad = next((room for typed, room in pads if str_eq_nocase(arg2, typed)), None)
            if pad is not None:
                obj_from_room(g, vehicle)
                obj_to_room(g, vehicle, room_vnum(pad))
            elif aborts:
                act(g, "@wLanding sequence aborted, improper coordinates.@n", False, ch, None, None,
                    act_target(act_to.actor))  # fmt: skip
                act(g, "@wLanding sequence aborted, improper coordinates.@n", False, ch, None, None,
                    act_target(act_to.room))  # fmt: skip
    if not crashing:
        buf3 = str_format("{} @wcomes in from above and slowly settles on the launch-pad.@n\r\n",
                          obj_get_short_description(vehicle))  # fmt: skip
        look_at_room(g, obj_get_in_room(vehicle), ch, 0)
        send_to_room(g, obj_get_in_room(vehicle), buf3)
    else:
        buf3 = str_format(
            "{} @wcomes in from above and slams into the ground!@n\r\n", obj_get_short_description(vehicle)
        )
        room_set_dmg(g, obj_get_in_room(vehicle), room_get_dmg(g, obj_get_in_room(vehicle)) + 1)
        if room_get_dmg(g, obj_get_in_room(vehicle)) >= 10:
            room_set_dmg(g, obj_get_in_room(vehicle), 10)
        look_at_room(g, obj_get_in_room(vehicle), ch, 0)
        send_to_room(g, obj_get_in_room(vehicle), buf3)


def _launch(g: GameWorld, ch: char_data, controls: obj_data, vehicle: obj_data) -> None:
    here = obj_get_in_room(vehicle)
    orbit = next(
        (o for flag, o in _LAUNCHES if (room_planet_zenith(g, here) if flag is None else room_flagged(g, here, flag))),
        None,
    )
    if orbit is None:
        send_to_char(g, ch, "@wYou are not on a planet.@n\r\n")
        return
    act(g, "@wYou set the controls to launch.@n", False, ch, None, None, act_target(act_to.actor))
    act(g, "@C$n @wmanipulates the ship controls.@n", False, ch, None, None, act_target(act_to.room))
    act(g, "@RThe ship shudders as it launches up into the sky!@n", False, ch, None, None, act_target(act_to.actor))
    act(g, "@RThe ship shudders as it launches up into the sky!@n", False, ch, None, None, act_target(act_to.room))
    act(g, "@wThe ship has reached low orbit.@n", False, ch, None, None, act_target(act_to.actor))
    act(g, "@wThe ship has reached low orbit.@n", False, ch, None, None, act_target(act_to.room))
    send_to_room(g, obj_get_in_room(vehicle), str_format("@R{} @Rshudders before blasting off into the sky!@n",
                                                         obj_get_short_description(vehicle)))  # fmt: skip
    if obj_get_value(controls, 3) < 5:
        obj_set_value(controls, 3, obj_get_value(controls, 3) + 1)
    else:
        obj_set_value(controls, 3, 0)
        obj_set_value(controls, 2, obj_get_value(controls, 2) - 1)
        if obj_get_value(controls, 2) < 0:
            obj_set_value(controls, 2, 0)
    obj_from_room(g, vehicle)
    obj_to_room(g, vehicle, room_vnum(orbit))
    look_at_room(g, obj_get_in_room(vehicle), ch, 0)
    fuel = obj_get_value(controls, 2)
    send_to_char(
        g, ch, "@RFUEL@D: {}{}@n\r\n", "@G" if fuel >= 200 else "@Y" if fuel >= 100 else "@r", add_commas(fuel)
    )


def do_drive(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg3, _ = take_arg(argument)

    if not char_has_arms(g, ch):
        send_to_char(g, ch, "You have no arms!\r\n")
        return

    if str_eq_nocase(arg3, "unready") and not char_is_npc(ch):
        if not char_plr_flagged(ch, player_flag.piloting):
            send_to_char(g, ch, "You are already not flying the ship!\r\n")
            return
        act(g, "@w$n stands up and stops piloting the ship.", True, ch, None, None, act_target(act_to.room))
        send_to_char(g, ch, "@wYou stand up from the pilot's seat.\r\n")
        char_set_position(ch, POS_STANDING)
        char_plr_set(ch, player_flag.piloting, False)
        return
    if str_eq_nocase(arg3, "ready") and not char_is_npc(ch):
        if find_control(g, ch) is None:
            send_to_char(g, ch, "@wYou have nothing to control here!\r\n")
            return
        if char_plr_flagged(ch, player_flag.piloting):
            send_to_char(g, ch, "@wYou are already piloting the ship, try [pilot unready].\r\n")
            return
        if char_get_carrying(g, ch) is not None:
            send_to_char(g, ch, "@wYou are busy carrying someone.\r\n")
            return
        if char_get_drag(g, ch) is not None:
            send_to_char(g, ch, "@wYou are busy dragging someone.\r\n")
            return
        for d in each_desc(g):
            if not desc_is_playing(d):
                continue
            other = nn(d.character)
            if other is ch:
                continue
            if char_plr_flagged(other, player_flag.piloting) and char_get_in_room(other) == char_get_in_room(ch):
                send_to_char(g, ch, "@w{} is already piloting the ship!\r\n", char_get_name(other))
                return
        char_plr_set(ch, player_flag.piloting, True)
        act(g, "@w$n sits down and begins piloting the ship.", True, ch, None, None, act_target(act_to.room))
        char_set_position(ch, POS_SITTING)
        send_to_char(g, ch, "@wYou take a seat in the pilot's chair.\r\n")
        return

    if not char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "@wYou need to be seated in the pilot's seat.\r\n[Enter: Pilot ready/unready]\r\n")
        return
    if char_get_position(ch) < POS_SLEEPING:
        send_to_char(g, ch, "@wYou can't see anything but stars!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.blind):
        send_to_char(g, ch, "@wYou can't see a damned thing, you're blind!\r\n")
        return
    if room_is_dark(g, char_get_in_room(ch)) and not char_can_see_in_dark(g, ch):
        send_to_char(g, ch, "@wIt is pitch black...\r\n")
        return
    controls = find_control(g, ch)
    if controls is None:
        send_to_char(g, ch, "@wYou have nothing to control here!\r\n")
        return
    if invalid_align(ch, controls) or invalid_class(ch, controls) or invalid_race(ch, controls):
        act(g, "@wYou are zapped by $p@w and instantly step away from it.", False, ch, controls, None,
            act_target(act_to.actor))  # fmt: skip
        act(g, "@w$n@w is zapped by $p@w and instantly steps away from it.", False, ch, controls, None,
            act_target(act_to.room))  # fmt: skip
        return
    vehicle = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(controls, 0)))
    if vehicle is None:
        send_to_char(g, ch, "@wYou can't find anything to pilot.\r\n")
        return
    _drive_pilot(g, ch, argument, controls, vehicle)
