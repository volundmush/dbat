"""Vehicles, as libs/dbat/src/systems/vehicles.cpp: ships (a VEHICLE object, the rooms it leads to, and their controls
object) piloted, flown, warped, landed and launched; and Vehicles (entities/structures.py) driven from their controls
tile: a direction, into a Vehicle that carries them and out of the one they're in, burning their own fuel. Both land,
launch, warp and launch marker buoys by the same rules (_piloted, do_warp): a Vehicle's prototype says whether it
warps and whether it may land anywhere by name, as the ship object's number did."""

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
from dbat.systems import landing
from dbat.systems.class_ import invalid_class
from dbat.systems.races import invalid_race
from dbat.systems.search import SearchTarget, get_obj_in_list_vis
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.stringutils import add_commas, fname, is_abbrev
from dbat.vnum import raw_or_none
lazy from dbat.storage.structures import save_structure
lazy from dbat.systems.structures import found_here, inside_of

__all__ = ["do_drive", "do_warp", "drive_in_direction", "find_control", "vehicle_at_controls"]

_WARPING_SHIP = obj_vnum(18400)  # the one ship object with an Instant Travel Warp Accelerator
_LAST_NAME_LANDER = obj_vnum(46099)  # ship objects up to it may crash down at a site by name
_FIRST_ADVERTISED = obj_vnum(46000)  # and from it on they are told so


# ---- what's piloted: a ship object (with its controls) or a Vehicle ----

Ship = Object | Structure


def _where(ship: Ship) -> Location:
    return ship.standing if isinstance(ship, Structure) else ship.location


def _move(ship: Ship, to: Location) -> None:
    """The ship put there (a Vehicle saved at once, as a drive saves it)."""
    if isinstance(ship, Structure):
        ship.place_at(to)
        save_structure(ship.world, ship)
    else:
        ship.leave()
        ship.put_at(to)


def _warps(ship: Ship) -> bool:
    """Whether it has an Instant Travel Warp Accelerator."""
    if isinstance(ship, Structure):
        return ship.layout is not None and ship.layout.warps
    return ship.item_number == _WARPING_SHIP


def _lands_by_name(ship: Ship) -> tuple[bool, bool]:
    """Whether it may crash down at a site by name, and whether its pilot is told so."""
    if isinstance(ship, Structure):
        named = ship.layout is not None and ship.layout.lands_by_name
        return named, named
    number = nn(ship.item_number)
    return number <= _LAST_NAME_LANDER, number >= _FIRST_ADVERTISED  # (below 46000 too, though only those are told so)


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


def _warp_to(ch: Character, vehicle: Ship, to: Location) -> None:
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
    _where(vehicle).send(
        f"{vehicle.short_description} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n",
    )
    _move(vehicle, to)
    _where(vehicle).send(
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
    vehicle: Ship | None = vehicle_at_controls(ch)
    if vehicle is None:
        controls = find_control(ch)
        if controls is None:
            ch.send("@wYou have nothing to control here!\r\n")
            return
        vehicle = g.vehicle(obj_vnum(controls.value[VAL_CONTROL_VEHICLE]))
        if vehicle is None:
            ch.send("@wYou can't find anything to pilot.\r\n")
            return
    warps = [p for p in landing.planets(g) if p.warp_point]
    syntax = f"Syntax: shipwarp [ {' | '.join([*(nn(p.planet) for p in warps), 'buoy1', 'buoy2', 'buoy3'])} ]\r\n"
    if not arg:
        ch.send(syntax)
        return
    planet = next((p for p in warps if arg.lower() == nn(p.planet).lower()), None)
    if planet is None and arg.lower() not in ("buoy1", "buoy2", "buoy3"):
        ch.send(syntax)
        return
    where = _where(vehicle)
    if RoomFlag.SPACE not in where.room_flags:
        ch.send("Your ship needs to be in space to utilize its Instant Travel Warp Accelerator.\r\n")
        return
    if not _warps(vehicle):
        ch.send("Your ship is not outfitted with an Instant Travel Warp Accelerator.\r\n")
        return

    if planet is not None:
        if where in (planet.warp_point, planet.orbit):
            ch.send("Your ship is already there!\r\n")
            return
        _warp_to(ch, vehicle, planet.warp_point)
        return
    for n, typed in enumerate(("buoy1", "buoy2", "buoy3"), 1):
        if arg.lower() == typed.lower():
            buoy = ch.buoy(n)
            if not buoy:
                ch.send("You have not launched that buoy!\r\n")
                return
            if where == buoy:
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

_BUOY_NAMES = ("one", "two", "three")

_YOU_GUESS = "You don't know where that made up place is, but decided to land anyway.\r\n"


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

    if not _piloted(ch, vehicle, arg, arg2, controls):
        ch.send("@wThats not a valid direction.\r\n")
        ch.send("Try one of these.\r\n")
        ch.send("[ north/n  | south/s  | east/e  |  west/w  ]\r\n")
        ch.send("[ up/u | down/d | northeast/ne/northe | northwest/nw/northw]\r\n")
        ch.send("[  southeast/se/southe  |  southwest/sw/southw]\r\n")
        ch.send("[  into  |  onto  |  inside  |  outside  ]@n\r\n")
        ch.send("[ land | launch ]@n\r\n")


def _piloted(ch: Character, ship: Ship, arg: str, arg2: str, controls: Object | None) -> bool:
    """pilot land, launch, mark or deactivate, whichever arg is; False if it is none of them."""
    word = arg.lower()
    if word == "land":
        _land(ch, ship, arg2)
    elif word == "launch":
        _launch(ch, ship, controls)
    elif word == "mark":
        _mark(ch, ship, arg2)
    elif word == "deactivate":
        _deactivate(ch, arg2)
    else:
        return False
    return True


def _mark(ch: Character, ship: Ship, arg2: str) -> None:
    """A marker buoy launched where the ship is (shipwarp and the radar find it)."""
    if not arg2 or not any(arg2.lower() == n.lower() for n in ("1", "2", "3")):
        ch.send("@wWhich marker are you wanting to launch? 1, 2, or 3?\r\n")
        return
    if RoomFlag.SPACE not in _where(ship).room_flags:
        ch.send("@wYou need to be in space to launch a marker buoy.\r\n")
        return
    for n in (1, 2, 3):
        if arg2.lower() == str(n).lower():
            if ch.buoy(n):
                ch.send("@wYou need to 'deactivate' that marker.\r\n")
                return
            act("@wYou enter a unique code and launch a marker buoy.@n\r\n", ch, to=To.ACTOR)
            act("@C$n@w manipulates the ship controls.@n\r\n", ch, hide_invisible=False)
            ch.set_buoy(n, _where(ship))


def _deactivate(ch: Character, arg2: str) -> None:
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


def _land(ch: Character, vehicle: Ship, arg2: str) -> None:
    """pilot land: on one of the planet's pads by its code, or (a ship of 46000-46099) crashing down at a site by its
    name; a code that is no pad there aborts."""
    planet = landing.orbited(_where(vehicle))
    named_ok, told = _lands_by_name(vehicle)
    if not arg2:
        ch.send("@wLand on which pad? 1, 2, 3 or 4?\r\n")
        if told:
            ch.send("@CSpecial Ship Ability@D: @wpilot land (area name)\n@GExample@D: @wpilot land Nexus City\r\n")
            if planet is None:
                ch.send("You are not above a planet!\r\n")
            else:
                ch.send(landing.landing_menu(planet, landing.sites_on(planet, ships=True)))
        return
    if planet is None:
        ch.send("@wYou are not where you can land, you need to be in a planet's low orbit.@n\r\n")
        return

    pad = landing.pad_on(planet, arg2)
    crash_at: Location | None = None
    if pad is None and not arg2.isdigit():
        if not named_ok:
            ch.send("@wLand on which pad? 1, 2, 3 or 4?\r\n")
            return
        sites = landing.sites_on(planet, ships=True)
        site = landing.site_named(sites, arg2)
        if site is None:
            if not sites:
                ch.send("There is nowhere to land down there.\r\n")
                return
            ch.send(_YOU_GUESS)
            site = sites[0]
        crash_at = site.at

    act("@wYou set the controls to descend.@n", ch, to=To.ACTOR)
    act("@C$n @wmanipulates the ship controls.@n", ch, hide_invisible=False)
    act("@RThe ship rocks and shakes as it descends through the atmosphere!@n", ch, to=To.ACTOR)
    act("@RThe ship rocks and shakes as it descends through the atmosphere!@n", ch, hide_invisible=False)
    if crash_at is not None:
        act("@wThe ship slams into the ground and forms a small crater!@n", ch, to=To.ACTOR)
        act("@wThe ship slams into the ground and forms a small crater!@n", ch, hide_invisible=False)
        _move(vehicle, crash_at)
        if (r := _where(vehicle).place) is not None:
            r.dmg = min(r.dmg + 1, 10)
        look_at_room(_where(vehicle), ch, 0)
        _where(vehicle).send(f"{vehicle.short_description} @wcomes in from above and slams into the ground!@n\r\n")
        return
    if pad is None:
        act("@wLanding sequence aborted, improper coordinates.@n", ch, to=To.ACTOR)
        act("@wLanding sequence aborted, improper coordinates.@n", ch, hide_invisible=False)
        return
    act("@wThe ship has landed.@n", ch, to=To.ACTOR)
    act("@wThe ship has landed.@n", ch, hide_invisible=False)
    _move(vehicle, pad.at)
    look_at_room(_where(vehicle), ch, 0)
    _where(vehicle).send(
        f"{vehicle.short_description} @wcomes in from above and slowly settles on the launch-pad.@n\r\n"
    )


def _launch(ch: Character, vehicle: Ship, controls: Object | None) -> None:
    """pilot launch: to the orbit of the planet it's on, burning fuel as a move does (a ship's controls hold it)."""
    planet = landing.planet_of(_where(vehicle))
    if planet is None or not planet.orbit:
        ch.send("@wYou are not on a planet.@n\r\n")
        return
    act("@wYou set the controls to launch.@n", ch, to=To.ACTOR)
    act("@C$n @wmanipulates the ship controls.@n", ch, hide_invisible=False)
    act("@RThe ship shudders as it launches up into the sky!@n", ch, to=To.ACTOR)
    act("@RThe ship shudders as it launches up into the sky!@n", ch, hide_invisible=False)
    act("@wThe ship has reached low orbit.@n", ch, to=To.ACTOR)
    act("@wThe ship has reached low orbit.@n", ch, hide_invisible=False)
    _where(vehicle).send(f"@R{vehicle.short_description} @Rshudders before blasting off into the sky!@n")
    if isinstance(vehicle, Structure):
        _burn_fuel(vehicle)
        fuel = vehicle.fuel
    else:
        c = nn(controls)
        if c.value[VAL_CONTROL_FUEL_TICKS] < 5:
            c.value[VAL_CONTROL_FUEL_TICKS] += 1
        else:
            c.value[VAL_CONTROL_FUEL_TICKS] = 0
            c.value[VAL_CONTROL_FUEL] -= 1
            if c.value[VAL_CONTROL_FUEL] < 0:
                c.value[VAL_CONTROL_FUEL] = 0
        fuel = c.value[VAL_CONTROL_FUEL]
    _move(vehicle, planet.orbit)
    look_at_room(_where(vehicle), ch, 0)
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
    if _piloted(ch, v, arg, arg2, None):
        return
    ch.send("@wThats not a valid direction.\r\n")
    ch.send("Try one of these.\r\n")
    ch.send("[ north/n  | south/s  | east/e  |  west/w  ]\r\n")
    ch.send("[ up/u | down/d | northeast/ne/northe | northwest/nw/northw]\r\n")
    ch.send("[  southeast/se/southe  |  southwest/sw/southw]\r\n")
    ch.send("[  into  |  onto  |  inside  |  outside  |  out  ]@n\r\n")
    ch.send("[ land | launch ]@n\r\n")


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
