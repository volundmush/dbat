"""Movement, as libs/dbat/src/commands/act.movement.cpp (CircleMUD): walking and its checks, doors, entering and
leaving, flying and landing, carrying, and sitting, resting, sleeping, waking and following.

What fighting does on the way (dying, being pursued, a mob dragged waking to fight, fleeing) raises until fighting is
ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import Enum, IntEnum, auto
from typing import ClassVar

from dbat.combat.death import death_cry, die
from dbat.combat.groups import leader_sensei
from dbat.commands.base import Command, Name
from dbat.commands.informative.look import look_at_room
from dbat.commands.interpreter import special
from dbat.commands.objects import find_eq_pos
from dbat.consts import (
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    PULSE_5SEC,
    PULSE_6SEC,
    VAL_DOOR_DCLOCK,
    VAL_HATCH_DEST,
    VAL_KEY_KEYCODE,
    VAL_PORTAL_DEST,
    AdminFlag,
    AdminLevel,
    AffFlag,
    BonusTrait,
    Condition,
    ContainerFlag,
    Direction,
    ExitFlag,
    ExtraFlag,
    FindFlag,
    ItemType,
    Limb,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sector,
    WearFlag,
    WearSlot,
    ZoneFlag,
    act_to,
)
from dbat.db.house import House_can_enter
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    roll_pursue,
    room_planet_zenith,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import (
    char_to_room,
    find_vehicle_by_vnum,
    obj_to_room,
)
from dbat.entities.room_utils import (
    num_pc_in_room,
    room_contents_slot,
    room_get_dir_option,
    room_get_geffect,
    room_get_gravity,
    room_get_zone,
    room_of,
    room_sect,
    room_sunken,
)
from dbat.flags import GameFlag
from dbat.name_table import name_table
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_room
from dbat.olc.genolc import can_edit_zone
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.oasis_copy import buildwalk
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, id_list, obj_vnum, room_direction_data, room_vnum
from dbat.systems.broadcast import fly_zone, send_to_scouter, send_to_sense
from dbat.systems.fight import set_fighting
from dbat.systems.guild import slot_count
from dbat.systems.local_limits import timed_dt
from dbat.systems.races import get_size
from dbat.systems.search import (
    generic_find,
    get_char_vis,
    get_obj_in_equip_vis,
    get_obj_in_list_vis,
    is_name,
    isname,
    search_target,
)
from dbat.systems.spells import roll_skill
from dbat.systems.vehicles import drive_in_direction, find_control
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.ctype import upper
from dbat.util.formatting import str_format
from dbat.util.log import log_death_trap, mud_log
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import AN, add_commas, fname, str_eq_nocase, until_nul
from dbat.vnum import opt_gt, vnum_or_none
lazy from dbat.commands.offense.general import CmdFlee
lazy from dbat.dg import events

__all__ = [
    "CmdCarry",
    "CmdClose",
    "CmdDown",
    "CmdEast",
    "CmdEnter",
    "CmdFly",
    "CmdFollow",
    "CmdInside",
    "CmdLand",
    "CmdLeave",
    "CmdLock",
    "CmdNorth",
    "CmdNortheast",
    "CmdNorthwest",
    "CmdOpen",
    "CmdOutside",
    "CmdPick",
    "CmdRest",
    "CmdSit",
    "CmdSleep",
    "CmdSouth",
    "CmdSoutheast",
    "CmdSouthwest",
    "CmdStand",
    "CmdUnlock",
    "CmdUp",
    "CmdWake",
    "CmdWest",
    "DoorCommand",
    "Move",
    "carry_drop",
    "do_simple_move",
    "handle_teleport",
    "has_o2",
    "perform_move",
]


def _tell_both(g: GameWorld, ch: Character, to_char: str, to_room: str, obj: Object | None = None) -> None:
    """A message to ch and one to the rest of the room."""
    act_triple(g, act_msgs(to_char, "", to_room, True), ch, obj, None)


def _last_of(things: Iterable[Object], pick: Callable[[Object], bool]) -> Object | None:
    """The last of things that pick chooses."""
    found = None
    for obj in things:
        if pick(obj):
            found = obj
    return found


def _stop_dragging(g: GameWorld, ch: Character) -> None:
    """ch lets go of whomever they drag."""
    drag = ch.drag
    act(g, "@WYou stop dragging @C$N@W!@n", True, ch, None, drag, act_target(act_to.actor))
    act(g, "@C$n@W stops dragging @c$N@W!@n", True, ch, None, drag, act_target(act_to.room))
    nn(drag).dragged = None
    ch.drag = None


def _put_down(g: GameWorld, carrier: Character) -> None:
    """carrier puts down whomever they carry, gently if good."""
    carry_drop(g, carrier, 0 if carrier.alignment > 50 else 1)


def _feels_moved(g: GameWorld, body: Character) -> bool:
    """Whether a body dragged or carried along feels it; quirk: the roll can't fail, but it's made."""
    return not has_flag(body, AffFlag.KNOCKED) and not has_flag(body, AffFlag.SLEEP) and bool(rand_number(g, 1, 3))


def _bring(g: GameWorld, ch: Character, held: Character) -> None:
    """ch, arrived, brings along someone held so, with their seat if they're on one."""
    held.leave()
    char_to_room(g, held, ch.in_room)
    seat = held.sits
    if seat is not None:
        seat.leave()
        obj_to_room(g, seat, ch.in_room)


def handle_teleport(g: GameWorld, ch: Character, tar: Character | None, location: room_vnum) -> None:
    """This handles teleporting players with instant transmission or skills like it."""
    if location == room_vnum(0) and tar is None:
        mud_log("ERROR: handle_teleport called without a destination.")
        return
    ch.leave()
    char_to_room(g, ch, location if location != room_vnum(0) else nn(tar).in_room)

    act(g, "@w$n@w appears in an instant out of nowhere!@n", True, ch, None, None, act_target(act_to.room))

    # Players held come along; mobs are let go of
    def follows(held: Character, how: str) -> None:
        held.leave()
        char_to_room(g, held, ch.in_room)
        act(g, how, True, held, None, ch, act_target(act_to.notvict))

    drag = ch.drag
    if drag is not None and not drag.is_npc():
        follows(drag, "@w$n@w appears in an instant out of nowhere being dragged by $N!@n")
    grappling = ch.grappling
    if grappling is not None and not grappling.is_npc():
        follows(grappling, "@w$n@w appears in an instant out of nowhere being grappled by $N!@n")
    carrying = ch.carried_character()
    if carrying is not None:
        follows(carrying, "@w$n@w appears in an instant out of nowhere being carried by $N!@n")
    grappled = ch.grappled
    if grappled is not None and not grappled.is_npc():
        follows(grappled, "@w$n@w appears in an instant out of nowhere being grappled by $N!@n")
    drag = ch.drag
    if drag is not None and drag.is_npc():
        _stop_dragging(g, ch)
    grappling = ch.grappling
    if grappling is not None and grappling.is_npc():
        grappling.grap = -1
        grappling.grappled = None
        ch.grappling = None
        ch.grap = -1
    grappled = ch.grappled
    if grappled is not None and grappled.is_npc():
        grappled.grap = -1
        grappled.grappling = None
        ch.grappled = None
        ch.grap = -1


class CmdCarry(Command):
    """Let's carry someone! Why not? - Iovan"""

    names = (Name("carry", "carr"),)
    priority = 10
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return
        if ch.drag is not None:
            ch.send("You are busy dragging someone at the moment.\r\n")
            return
        if has_flag(ch, PlayerFlag.PILOTING):
            ch.send("You are busy piloting a ship!\r\n")
            return
        if ch.carried_character() is not None:  # Already carrying someone. Put them down. Simple and clean.
            _put_down(g, ch)
            return

        arg, _ = take_arg(argument)
        if not arg:
            ch.send("You want to carry who?\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "That person isn't here.\r\n")
        if self.reject(vict):
            return
        if vict.is_npc():
            ch.send("There's no point in carrying them.\r\n")
            return
        if vict.carrier() is not None:
            ch.send("Someone is already carrying them!\r\n")
            return
        if vict.position > Position.SLEEPING:
            ch.send("They are not unconcious.\r\n")
            return
        if vict.pc_weight() + vict.carry_weight > ch.maximum_carry_weight():
            act_triple(
                g,
                act_msgs(
                    "@WYou try to pick up @C$N@W but have to put them down. They are too heavy for you at the moment.@n",
                    "",
                    "@C$n@W tries to pick up @c$N@W. After struggling for a moment $e has to put $M down.@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            ch.wait = PULSE_1SEC
            return
        act_triple(
            g,
            act_msgs(
                "@WYou pick up @C$N@W and put $M over your shoulder.@n",
                "",
                "@C$n@W picks up $c$N@W and puts $M over $s shoulder.@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        chair = vict.sits
        if chair is not None:
            chair.sitting = None
            vict.sits = None
        ch.set_carried_character(vict)
        vict.set_carrier(ch)
        ch.wait = PULSE_1SEC


# By how one is put down: gently, hastily, knocked loose by a hit, or as the one carried leaves the game
_CARRY_DROPS = (
    act_msgs(
        "@WYou gently set @C$N@W down on the ground.@n",
        "@C$n @Wgently sets you down on the ground.@n",
        "@C$n @Wgently sets @c$N@W down on the ground.@n",
        True,
    ),
    act_msgs(
        "@WYou set @C$N@W hastily onto the ground.@n",
        "@C$n @Wsets you hastily onto the ground.@n",
        "@C$n @Wsets @c$N@W hastily onto the ground.@n",
        True,
    ),
    act_msgs(
        "@WYou have @C$N@W knocked out of your arms and onto the ground!@n",
        "@WYou are knocked out of @C$n's@W arms and onto the ground!@n",
        "@C$n @Whas @c$N@W knocked out of $s arms and onto the ground!@n",
        True,
    ),
    act_msgs(
        "@WYou stop carrying @C$N@W for some reason.@n",
        "@C$n @Wstops carrying you for some reason.@n",
        "@C$n @Wstops carrying @c$N@W for some reason.@n",
        True,
    ),
)


def carry_drop(g: GameWorld, ch: Character, type_: int) -> None:
    """Handles dropping someone you are carrying."""
    vict = ch.carried_character()
    if 0 <= type_ < len(_CARRY_DROPS):
        act_triple(g, _CARRY_DROPS[type_], ch, None, vict)
    ch.set_carried_character(None)
    nn(vict).set_carrier(None)


@dataclass(frozen=True, slots=True)
class _orbit:
    """A planet's sky: the room above it, where it can be landed at (and where, if the place named is unknown), and
    the list of places shown."""

    above: room_vnum
    places: tuple[tuple[str, int], ...]
    otherwise: room_vnum
    unknown: str  # quirk: some say "You", others "you"
    shown: str


_EARTH = (("Nexus City", 300), ("South Ocean", 800), ("Nexus Field", 1150), ("Cherry Blossom Mountain", 1180), ("Sandy Desert", 1287),
          ("Northern Plains", 1428), ("Korin's Tower", 1456), ("Kami's Lookout", 1506), ("Shadow Forest", 1636), ("Decrepit Area", 1710),
          ("West City", 19510), ("Hercule Beach", 2141), ("Satan City", 13020))  # fmt: skip
_FRIGID = (("Ice Crown City", 4264), ("Ice Highway", 4300), ("Topica Snowfield", 4351), ("Glug's Volcano", 4400), ("Platonic Sea", 4600),
           ("Slave City", 4800), ("Acturian Woods", 5100), ("Desolate Demesne", 5150), ("Chateau Ishran", 5165), ("Wyrm Spine Mountain", 5200),
           ("Cloud Ruler Temple", 5500), ("Koltoan Mine", 4944))  # fmt: skip
_KONACK = (("Tiranoc City", 8006), ("Great Oroist Temple", 8300), ("Elzthuan Forest", 8400), ("Mazori Farm", 8447), ("Dres", 8500),
           ("Colvian Farm", 8600), ("St Alucia", 8700), ("Meridius Memorial", 8800), ("Desert of Illusion", 8900), ("Plains of Confusion", 8954),
           ("Turlon Fair", 9200), ("Wetlands", 9700), ("Kerberos", 9855), ("Shaeras Mansion", 9864), ("Slavinus Ravine", 9900),
           ("Furian Citadel", 9949))  # fmt: skip
_VEGETA = (("Vegetos City", 2226), ("Blood Dunes", 2600), ("Ancestral Mountains", 2616), ("Destopa Swamp", 2709), ("Pride forest", 2800),
           ("Pride Tower", 2899), ("Ruby Cave", 2615))  # fmt: skip
_NAMEK = (("Senzu Village", 11600), ("Guru's House", 10182), ("Crystalline Cave", 10474), ("Elder Village", 13300), ("Frieza's Ship", 10203),
          ("Kakureta Village", 10922))  # fmt: skip
_AETHER = (
    ("Haven City", 12010),
    ("Serenity Lake", 12103),
    ("Kaiju Forest", 12300),
    ("Ortusian Temple", 12400),
    ("Silent Glade", 12480),
)
_YARDRAT = (("Yardra City", 14008), ("Jade Forest", 14100), ("Jade Cliffs", 14200), ("Mount Valaria", 14300))
_CERRIA = (("Cerria Colony", 17531), ("Crystalline Forest", 7950), ("Fistarl Volcano", 17420))
_ZENNITH = (("Utatlan City", 3412), ("Zenith Jungle", 3520), ("Ancient Castle", 19600))
_KANASSA = (("Aquis City", 14904), ("Yunkai Pirate Base", 15655))
_ARLIA = (("Janacre", 16009), ("Arlian Wasteland", 16544), ("Arlia Mine", 16600))

_YOU_GUESS = "You don't know where that made up place is, but decided to land anyway."
_you_guess = "you don't know where that made up place is, but decided to land anyway."

_ORBITS = (
    _orbit(room_vnum(50), _EARTH, room_vnum(300), _YOU_GUESS,
           "@D------------------[ @GEarth@D ]------------------@c\n"
           "Nexus City, South Ocean, Nexus field, Cherry Blossom Mountain,\n"
           "Sandy Desert, Northern Plains, Korin's Tower, Kami's Lookout,\n"
           "Shadow Forest, Decrepit Area, West City, Hercule Beach, Satan City.\n"
           "@D---------------------------------------------@n\n"),
    _orbit(room_vnum(51), _FRIGID, room_vnum(4264), _YOU_GUESS,
           "@D------------------[ @CFrigid@D ]------------------@c\n"
           "Ice Crown City, Ice Highway, Topica Snowfield, Glug's Volcano,\n"
           "Platonic Sea, Slave City, Acturian Woods, Desolate Demesne,\n"
           "Chateau Ishran, Wyrm Spine Mountain, Cloud Ruler Temple, Koltoan mine.\n"
           "@D---------------------------------------------@n\n"),
    _orbit(room_vnum(52), _KONACK, room_vnum(8006), _you_guess,
           "@D------------------[ @MKonack@D ]------------------@c\n"
           "Great Oroist Temple, Elzthuan Forest, Mazori Farm, Dres,\n"
           "Colvian Farm, St Alucia, Meridius Memorial, Desert of Illusion,\n"
           "Plains of Confusion, Turlon Fair, Wetlands, Kerberos,\n"
           "Shaeras Mansion, Slavinus Ravine, Furian Citadel.\n"
           "@D---------------------------------------------@n\n"),
    _orbit(room_vnum(53), _VEGETA, room_vnum(2226), _you_guess,
           "@D------------------[ @YVegeta@D ]------------------@c\n"
           "Vegetos City, Blood Dunes, Ancestral Mountains, Destopa Swamp,\n"
           "Pride Forest, Pride tower, Ruby Cave.\n"
           "@D---------------------------------------------@n\n"),
    _orbit(room_vnum(54), _NAMEK, room_vnum(11600), _you_guess,
           "@D------------------[ @gNamek@D ]------------------@c\n"
           "Senzu Village, Guru's House, Crystalline Cave, Elder Village,\n"
           "Frieza's Ship, Kakureta Village.\n"
           "@D---------------------------------------------@n\n"),
    _orbit(room_vnum(55), _AETHER, room_vnum(12010), _you_guess,
           "@D------------------[ @BAether@D ]-----------------@c\n"
           "Haven City, Serenity Lake, Kaiju Forest, Ortusian Temple,\n"
           "Silent Glade.\n"
           "@D--------------------------------------------@n\n"),
    _orbit(room_vnum(56), _YARDRAT, room_vnum(14008), _you_guess,
           "@D-----------------[ @mYardrat@D ]-----------------@c\n"
           "Yardra City, Jade Forest, Jade Cliffs, Mount Valaria.\n"
           "@D-------------------------------------------@n\n"),
    _orbit(room_vnum(198), _CERRIA, room_vnum(17531), _you_guess,
           "@D------------------[ @MCerria@D ]------------------@c\n"
           "Cerria Colony, Fistarl Volcano, Crystalline Forest.\n"
           "@D---------------------------------------------@n\n"),
    _orbit(room_vnum(57), _ZENNITH, room_vnum(3412), _you_guess,
           "@D-----------------[ @CZennith@D ]-----------------@c\n"
           "Utatlan City, Zenith Jungle, Ancient Castle.\n"
           "@D-------------------------------------------@n\n"),
    _orbit(room_vnum(58), _KANASSA, room_vnum(14904), _you_guess,
           "@D-----------------[ @CKanassa@D ]-----------------@c\n"
           "Aquis City, Yunkai Pirate Base.\n"
           "@D-------------------------------------------@n\n"),
    _orbit(room_vnum(59), _ARLIA, room_vnum(16009), _you_guess,
           "@D------------------[ @MArlia@D ]------------------@c\n"
           "Janacre, Arlian Wasteland, Arlia Mine.\n"
           "@D---------------------------------------------@n\n"),
)  # fmt: skip


def _orbit_at(room: room_vnum | None) -> _orbit | None:
    return next((o for o in _ORBITS if o.above == room), None)


def _land_location(g: GameWorld, ch: Character, o: _orbit, arg: str) -> room_vnum:
    """Where ch lands from this orbit, for the place named."""
    place = next((room for name, room in o.places if str_eq_nocase(arg, name)), None)
    if place is not None:
        return room_vnum(place)
    ch.send(o.unknown)
    return o.otherwise


class CmdLand(Command):
    names = (Name("land", "lan"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        argument = skip_spaces(argument)
        o = _orbit_at(ch.in_room)

        if not argument:
            if o is None:
                ch.send("You are not even in the lower atmosphere of a planet!\r\n")
                return
            ch.send("Land where?\n")
            ch.send(o.shown)
            return
        if o is None:
            ch.send("You are not above a planet!\r\n")
            return

        landing = _land_location(g, ch, o, argument)
        was_in = ch.in_room
        ch.send(
            "You descend through the upper atmosphere, and coming down through the clouds you land quickly on the ground below.\r\n"
        )
        # Where it will be, as sensed from there, told to those it leaves
        ch.leave()
        char_to_room(g, ch, landing)
        where = ch.sense_location()
        ch.leave()
        char_to_room(g, ch, was_in)
        act(
            g,
            str_format("@C$n@Y flies down through the atmosphere toward @G{}@Y!@n", where),
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.leave()
        char_to_room(g, ch, landing)
        zone = find_zone_by_thing(g, ch.in_room)
        if zone is not None:
            fly_zone(g, zone, "can be seen landing from space nearby!@n\r\n", ch)
        send_to_sense(g, 1, "landing on the planet", ch)
        send_to_scouter(g, "A powerlevel signal has been detected landing on the planet", ch, 0, 1)
        act(
            g,
            "$n comes down from high above in the sky and quickly lands on the ground.",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )


def _walk_cost(g: GameWorld, ch: Character) -> int:
    """The stamina a step takes: more in heavy gravity, but nothing for beginners."""
    gravity = room_get_gravity(g, ch.in_room)
    if ch.total_level() <= 1:
        return 0
    if gravity > 10 or (gravity == 10 and ch.sensei is not Sensei.BARDOCK and not ch.is_npc()):
        return (1 + gravity) * gravity
    return 1


def _has_flight(g: GameWorld, ch: Character) -> bool:
    """simple function to determine if char can fly"""
    if has_flag(ch, AdminFlag.WALKANYWHERE):
        return True
    if has_flag(ch, AffFlag.FLYING):
        if ch.race is Race.ANDROID or ch.is_npc():
            return True
        if ch.current_ki() >= ch.total_level() + ch.maximum_ki() // (ch.total_level() * 30):
            return True
        _tell_both(g, ch, "@WYou crash to the ground, too tired to fly anymore!@n", "@W$n@W crashes to the ground!@n")
        set_flag(ch, AffFlag.FLYING, False)
        _handle_fall(g, ch)
        return False
    # non-wearable flying items in inventory will do it
    return any(has_flag(obj, AffFlag.FLYING) and find_eq_pos(g, ch, obj, "") is None for obj in ch.inventory)


def has_o2(ch: Character) -> bool:
    """simple function to determine if char can breathe non-o2"""
    if has_flag(ch, AdminFlag.WALKANYWHERE):
        return True
    if has_flag(ch, AffFlag.WATERBREATH):
        return True
    return ch.race is Race.KANASSAN or ch.race is Race.ANDROID or ch.race is Race.ICER or ch.race is Race.MAJIN


# The names the specials are told a move was made by. quirk: they were told the old table's row dir + 1, and the rows
# past the seventh were others (nw, northeast, ne, ...), so a move northeast reached them as "nw".
_MOVED_AS = ("north", "east", "south", "west", "up", "down", "northwest", "nw", "northeast", "ne", "southeast", "se")


def do_simple_move(g: GameWorld, ch: Character, dir_: Direction, need_specials_check: bool) -> bool:
    """ch moved one room that way, if every check allows. Assumes that there is no master and no followers, and that
    the direction exists."""
    was_in = ch.in_room

    # Check for special routines. Note -- only check if following; this avoids 'double spec-proc' bug
    if need_specials_check and special(g, ch, g.commands.match(_MOVED_AS[dir_.id]), ""):
        return False

    # blocked by a leave trigger ? (and prevent teleport crashes)
    if not events.leave(ch, dir_, was_in):
        return False
    # charmed?
    master = ch.master
    if has_flag(ch, AffFlag.CHARM) and master is not None and ch.in_room == master.in_room:
        ch.send("The thought of leaving your master makes you weep.\r\n")
        act(g, "$n bursts into tears.", False, ch, None, None, act_target(act_to.room))
        return False

    def to_room() -> room_vnum | None:
        return nn(ch.exit(dir_)).to_room

    willfall = False
    # if this room or the one we're going to needs flight, check for it
    if (room_sect(g, ch.in_room) == Sector.FLYING or room_sect(g, to_room()) == Sector.FLYING) and not _has_flight(
        g, ch
    ):
        if dir_ is not Direction.UP:
            willfall = True
        else:
            ch.send("You need to fly to go there!\r\n")
            return False

    if (
        (room_sect(g, ch.in_room) == Sector.WATER or room_sect(g, to_room()) == Sector.WATER)
        and ch.is_humanoid()
        and not _has_flight(g, ch)
    ):
        if ch.race is Race.KANASSAN or ch.race is Race.ICER:
            _tell_both(g, ch, "@CYou swim swiftly.@n", "@c$n@C swims swiftly.@n")
        else:
            if not _check_swim(g, ch):
                return False
            _tell_both(g, ch, "@CYou swim through the cold water.@n", "@c$n@C swim through the cold water.@n")
            ch.wait = PULSE_1SEC

    if has_flag(room_of(g, ch.in_room), RoomFlag.SPACE) and ch.race is not Race.ANDROID and not _check_swim(g, ch):
        return False

    if room_get_geffect(g, to_room()) == 6 and not ch.is_humanoid() and ch.is_npc():
        return False

    if ch.is_npc() and has_flag(room_of(g, to_room()), RoomFlag.NOMOB) and ch.master is None:
        return False

    if room_sunken(g, ch.in_room) or room_sunken(g, to_room()):
        # Breath is held with ki, longer in a group with the bonus for it
        breath = ch.maximum_ki() // (800 if leader_sensei(ch) is Sensei.TSUNA else 200)
        if not has_o2(ch) and ch.current_ki() < breath:
            if ch.current_power_level() >= ch.effective_maximum_power_level() // 20:
                ch.send("@RYou struggle to breath!@n\r\n")
                ch.lose_health(ch.maximum_power_level() // 20, 0)
            if ch.current_power_level() < ch.effective_maximum_power_level() // 20:
                ch.send("@rYou drown!@n\r\n")
                die(ch, None)
                return False
        elif not has_o2(ch):
            ch.send("@CYou hold your breath!@n\r\n")
            ch.lose_ki(breath, 0)

    # move points needed is avg. move loss for src and destination sect type
    need_movement = _walk_cost(g, ch)
    # Stealth increases your move cost, less if you are good at it
    if has_flag(ch, AffFlag.HIDE):
        need_movement = need_movement * (2 if roll_skill(g, ch, Skill.HIDE) > 15 else 4)
    if has_flag(ch, AffFlag.SNEAK):
        need_movement = int(need_movement * (1.2 if roll_skill(g, ch, Skill.MOVE_SILENTLY) > 15 else 2))

    flight_cost = 0
    if has_flag(ch, AffFlag.FLYING) and ch.race is not Race.ANDROID:
        concentration = ch.skill(Skill.CONCENTRATION)
        focus = ch.skill(Skill.FOCUS)
        if not concentration and not focus:
            flight_cost = ch.maximum_ki() // 100
        elif concentration and not focus:
            flight_cost = ch.maximum_ki() // (concentration * 2)
        elif not concentration and focus:
            flight_cost = ch.maximum_ki() // (focus * 3)
        else:
            flight_cost = ch.maximum_ki() // ((concentration * 2) + (focus * 3))
        flight_cost = flight_cost

    if has_flag(ch, AffFlag.FLYING) and ch.current_ki() < flight_cost and ch.race is not Race.ANDROID:
        ch.lose_ki(flight_cost, 0)
        _tell_both(g, ch, "@WYou crash to the ground, too tired to fly anymore!@n", "@W$n@W crashes to the ground!@n")
        set_flag(ch, AffFlag.FLYING, False)
    elif has_flag(ch, AffFlag.FLYING) and ch.race is not Race.ANDROID:
        ch.lose_ki(flight_cost, 0)

    if ch.current_stamina() < need_movement and not has_flag(ch, AffFlag.FLYING) and not ch.is_npc():
        if need_specials_check and ch.master is not None:
            ch.send("You are too exhausted to follow.\r\n")
        else:
            ch.send("You are too exhausted.\r\n")
        return False

    # Check if the character needs a skill check to go that way.
    ex = nn(ch.exit(dir_))
    if ex.dcskill is not None:
        if ex.dcmove > roll_skill(g, ch, ex.dcskill):
            ch.send("Your skill in {} isn't enough to move that way!\r\n", ex.dcskill.label)
            # A failed skill check still spends the movement points!
            if not has_flag(ch, AdminFlag.WALKANYWHERE) and not ch.is_npc() and not has_flag(ch, AffFlag.FLYING):
                ch.lose_stamina(need_movement, 0)
            return False
        ch.send("Your skill in {} aids in your movement.\r\n", ex.dcskill.label)

    if has_flag(room_of(g, ch.in_room), RoomFlag.ATRIUM) and not House_can_enter(g, ch, to_room()):
        ch.send("That's private property -- no trespassing!\r\n")
        return False
    if (
        has_flag(room_of(g, to_room()), RoomFlag.TUNNEL)
        and num_pc_in_room(g, room_of(g, to_room())) >= g.config_info.play.tunnel_size
    ):
        if g.config_info.play.tunnel_size > 1:
            ch.send("There isn't enough room for you to go there!\r\n")
        else:
            ch.send("There isn't enough room there for more than one person!\r\n")
        return False
    # Mortals and low level gods cannot enter greater god rooms.
    if has_flag(room_of(g, to_room()), RoomFlag.GODROOM) and ch.admlevel < AdminLevel.GREATER_GOD:
        ch.send("You aren't godly enough to use that room!\r\n")
        return False

    # Zone flag checks
    zone = nn(nn(room_of(g, to_room())).zone)

    if (
        not ch.is_npc()
        and ch.admlevel < AdminLevel.IMMORTAL
        and ch.total_level() < zone.min_level
        and zone.min_level > 0
    ):
        ch.send("Sorry, you are too low a level to enter this zone.\r\n")
        return False
    if ch.admlevel < AdminLevel.IMMORTAL and ch.total_level() > zone.max_level and zone.max_level > 0:
        ch.send("Sorry, you are too high a level to enter this zone.\r\n")
        return False
    if ch.admlevel < AdminLevel.IMMORTAL and has_flag(zone, ZoneFlag.CLOSED):
        ch.send("This zone is currently closed to mortals.\r\n")
        return False
    if AdminLevel.IMMORTAL <= ch.admlevel < AdminLevel.GREATER_GOD and has_flag(zone, ZoneFlag.NOIMMORT):
        ch.send("This zone is closed to all.\r\n")
        return False
    # No low level immortal scouting
    if (
        AdminLevel.IMMORTAL <= ch.admlevel < AdminLevel.GOD
        and not can_edit_zone(g, ch, zone)
        and has_flag(zone, ZoneFlag.QUEST)
    ):
        ch.send("This is a Quest zone.\r\n")
        return False

    # Now we know we're allowed to go into the room.
    if not has_flag(ch, AdminFlag.WALKANYWHERE) and not ch.is_npc() and not has_flag(ch, AffFlag.FLYING):
        ch.lose_stamina(need_movement, 0)

    if has_flag(ch, AffFlag.SNEAK) and not ch.is_npc():
        buf2 = str_format("$n sneaks {}.", dir_.label)
        if ch.skill(Skill.MOVE_SILENTLY):
            ch.improve_skill(Skill.MOVE_SILENTLY, 0)
        elif slot_count(ch) + 1 > ch.skill_slots:
            ch.send("@RYour skill slots are full. You can not learn Move Silently.\r\n")
            set_flag(ch, AffFlag.SNEAK, False)
        else:
            ch.send("@GYou learn the very basics of moving silently.@n\r\n")
            ch.set_skill_base(Skill.MOVE_SILENTLY, rand_number(g, 5, 10))
            act(g, buf2, True, ch, None, None, act_target(act_to.room, sneak_resist=True))
            if ch.aff_abils.dex < rand_number(g, 1, 30):
                ch.wait = PULSE_1SEC

    if not has_flag(ch, AffFlag.SNEAK) and not has_flag(ch, AffFlag.FLYING):
        act(g, str_format("$n leaves {}.", dir_.label), True, ch, None, None, act_target(act_to.room))
    if not has_flag(ch, AffFlag.SNEAK) and has_flag(ch, AffFlag.FLYING):
        act(g, str_format("$n flies {}.", dir_.label), True, ch, None, None, act_target(act_to.room))

    was_in = ch.in_room
    if ch.drag is not None:
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, ch.drag, act_target(act_to.room))
    if ch.carried_character() is not None:
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, ch.carried_character(), act_target(act_to.room))
    set_flag(ch, AffFlag.PURSUIT, True)
    ch.leave()
    char_to_room(g, ch, nn(room_get_dir_option(g, was_in, dir_)).to_room)
    if room_get_zone(g, ch.in_room) is not room_get_zone(g, was_in) and not ch.is_npc() and ch.race is not Race.ANDROID:
        send_to_sense(g, 0, "You sense someone", ch)
        buf3 = str_format(
            "@D[@GBlip@D]@Y {}\r\n@RSomeone has entered your scouter detection range@n.",
            add_commas(ch.current_power_level()),
        )
        send_to_scouter(g, buf3, ch, 0, 0)
    # move them first, then move them back if they aren't allowed to go.
    # see if an entry trigger disallows the move
    if not events.entry(ch) or not events.enter(nn(room_of(g, ch.in_room)), ch, dir_):
        ch.leave()
        char_to_room(g, ch, was_in)
        set_flag(ch, AffFlag.PURSUIT, False)
        return False

    from_where = str_format(
        "{}{}",
        "" if dir_ in (Direction.UP, Direction.DOWN) else "the ",
        "below" if dir_ is Direction.UP else "above" if dir_ is Direction.DOWN else dir_.reverse().label,
    )
    act(g, "$n arrives from $T.", True, ch, None, from_where, act_target(act_to.room, sneak_resist=True))
    fighting = ch.fighting
    if fighting is not None:
        there = nn(room_get_dir_option(g, was_in, dir_)).to_room
        if (
            room_sect(g, there) != Sector.FLYING
            and room_sect(g, there) != Sector.WATER
            and room_get_geffect(g, there) == 0
        ):
            roll_pursue(g, fighting, ch)
        set_flag(ch, AffFlag.PURSUIT, False)
    drag = ch.drag
    if drag is not None:
        act(g, "@wYou drag @C$N@w with you.@n", True, ch, None, drag, act_target(act_to.actor))
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, drag, act_target(act_to.room))
        _bring(g, ch, drag)
        if _feels_moved(g, drag):
            drag.send("You feel your sleeping body being moved.\r\n")
            if drag.is_npc() and drag.fighting is None:
                set_fighting(g, drag, ch)
    carrying = ch.carried_character()
    if carrying is not None:
        act(g, "@wYou carry @C$N@w with you.@n", True, ch, None, carrying, act_target(act_to.actor))
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, carrying, act_target(act_to.room))
        carrying.leave()
        char_to_room(g, carrying, ch.in_room)
        if _feels_moved(g, carrying):
            carrying.send("You feel your sleeping body being moved.\r\n")

    if ch.desc is not None:
        look_at_room(g, ch.in_room, ch, 0)
        if (
            has_flag(ch, AffFlag.SNEAK)
            and not ch.is_npc()
            and ch.skill(Skill.MOVE_SILENTLY)
            and ch.skill(Skill.MOVE_SILENTLY) < rand_number(g, 1, 101)
        ):
            ch.send("@wYou make a noise as you arrive and are no longer sneaking!@n\r\n")
            act(
                g,
                "@c$n@w makes a noise revealing $s sneaking!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room, sneak_resist=True),
            )
            ch.reveal_hiding(0)
            set_flag(ch, AffFlag.SNEAK, False)

    if room_get_geffect(g, ch.in_room) == 6 or room_get_geffect(g, was_in) == 6:
        if ch.race is not Race.DEMON and not has_flag(ch, AffFlag.FLYING) and leader_sensei(ch) is not Sensei.DABURA:
            act(g, "@rYour legs are burned by the lava!@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@R$n@r's legs are burned by the lava!@n", True, ch, None, None, act_target(act_to.room))
            if ch.is_npc() and ch.is_humanoid() and rand_number(g, 1, 2) == 2:
                CmdFly.run(ch)
            ch.lose_health(ch.effective_maximum_power_level() // 20, 0)
            if ch.current_power_level() <= 0:
                act(g, "@rYou have burned to death!@n", True, ch, None, None, act_target(act_to.actor))
                act(g, "@R$n@r has burned to death!@n", True, ch, None, None, act_target(act_to.room))
                die(ch, None)
        drag = ch.drag
        if drag is not None and drag.race is not Race.DEMON:
            act(g, "@R$N@r gets burned!@n", True, ch, None, drag, act_target(act_to.actor))
            act(g, "@R$N@r gets burned!@n", True, ch, None, drag, act_target(act_to.room))
            drag.lose_health(drag.effective_maximum_power_level() // 20, 0)
            if drag.current_power_level() < 0:
                act(g, "@rYou have burned to death!@n", True, drag, None, None, act_target(act_to.actor))
                act(g, "@R$n@r has burned to death!@n", True, drag, None, None, act_target(act_to.room))
                die(drag, None)

    if has_flag(room_of(g, ch.in_room), RoomFlag.TIMED_DT) and not has_flag(ch, AdminFlag.WALKANYWHERE):
        timed_dt(g, None)

    if has_flag(room_of(g, ch.in_room), RoomFlag.DEATH) and not has_flag(ch, AdminFlag.WALKANYWHERE):
        log_death_trap(g, ch)
        death_cry(ch)
        ch.extract()
        return False

    events.entry_remembered(ch)
    if not events.greet(ch, dir_):
        ch.leave()
        char_to_room(g, ch, was_in)
        look_at_room(g, ch.in_room, ch, 0)
    else:
        events.greet_remembered(ch)
    if willfall:
        _handle_fall(g, ch)
        drag = ch.drag
        if drag is not None:
            _handle_fall(g, drag)
    return True


def perform_move(g: GameWorld, ch: Character, dir_: Direction, need_specials_check: bool) -> bool:
    """ch moved that way, with their followers, if the way is open."""
    if ch.grappling is not None or ch.grappled is not None:
        ch.send("You are grappling with someone!\r\n")
        return False
    if ch.absorbing is not None or ch.absorbby is not None:
        ch.send("You are struggling with someone!\r\n")
        return False

    if not has_flag(ch, AffFlag.SNEAK) or (
        has_flag(ch, AffFlag.SNEAK) and ch.skill(Skill.MOVE_SILENTLY) < axion_dice(g, 0)
    ):
        ch.reveal_hiding(0)

    ex = ch.exit(dir_)
    if (
        (ex is None and not buildwalk(g, ch, dir_))
        or (ex := ch.exit(dir_)) is None
        or ex.to_room is None
        or (has_flag(ex, ExitFlag.SECRET) and has_flag(ex, ExitFlag.CLOSED))
    ):
        ch.send("Alas, you cannot go that way...\r\n")
    elif has_flag(ex, ExitFlag.CLOSED):
        if ex.keyword:
            ch.send("The {} seems to be closed.\r\n", fname(ex.keyword))
        else:
            ch.send("It seems to be closed.\r\n")
    elif ex.to_room in (room_vnum(0), room_vnum(1)):
        ch.send("Report this direction, it is illegal.\r\n")
    else:
        for wall in room_contents(g, ch.in_room):
            if obj_get_vnum(g, wall) == obj_vnum(79) and wall.cost == dir_.id:
                ch.send("That direction has a glacial wall blocking it.\r\n")
                return False

        if not ch.follower_ids:
            return do_simple_move(g, ch, dir_, need_specials_check)

        was_in = ch.in_room
        if not do_simple_move(g, ch, dir_, need_specials_check):
            return False

        for fol in ch.followers:
            if fol.in_room != was_in or fol.position < Position.STANDING:
                continue
            if not has_flag(ch, AffFlag.ZANZOKEN) or (has_flag(ch, AffFlag.GROUP) and has_flag(fol, AffFlag.GROUP)):
                act(g, "You follow $N.\r\n", False, fol, None, ch, act_target(act_to.actor))
                perform_move(g, fol, dir_, True)
            elif (
                has_flag(ch, AffFlag.ZANZOKEN)
                and has_flag(fol, AffFlag.ZANZOKEN)
                and (not has_flag(ch, AffFlag.GROUP) or not has_flag(fol, AffFlag.GROUP))
            ):
                act(
                    g,
                    "$N tries to zanzoken and escape, but your zanzoken matches $S!\r\n",
                    False,
                    fol,
                    None,
                    ch,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "$N tries to zanzoken and escape, but $n's zanzoken matches $S!\r\n",
                    False,
                    fol,
                    None,
                    ch,
                    act_target(act_to.notvict),
                )
                act(
                    g,
                    "You zanzoken to try and escape, but $n's zanzoken matches yours!\r\n",
                    False,
                    fol,
                    None,
                    ch,
                    act_target(act_to.vict),
                )
                set_flag(ch, AffFlag.ZANZOKEN, False)
                set_flag(fol, AffFlag.ZANZOKEN, False)
                perform_move(g, fol, dir_, True)
            elif has_flag(ch, AffFlag.ZANZOKEN) and not has_flag(fol, AffFlag.ZANZOKEN):
                act(
                    g,
                    "You try to follow $N, but $E disappears in a flash of movement!\r\n",
                    False,
                    fol,
                    None,
                    ch,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "$n tries to follow $N, but $E disappears in a flash of movement!\r\n",
                    False,
                    fol,
                    None,
                    ch,
                    act_target(act_to.notvict),
                )
                act(
                    g,
                    "$n tries to follow you, but you manage to zanzoken away!\r\n",
                    False,
                    fol,
                    None,
                    ch,
                    act_target(act_to.vict),
                )
                set_flag(ch, AffFlag.ZANZOKEN, False)
        return True
    return False


# Charged ki that keeps one from traveling: from a share of one's ki, below another (or none), unless concentration
# is this good
_CHARGE_LIMITS: tuple[tuple[float, float, int], ...] = (
    (0.51, -1, 2147483647),
    (0.5, 0.51, 100),
    (0.4, 0.5, 80),
    (0.3, 0.4, 70),
    (0.2, 0.3, 60),
)


def _overcharged(g: GameWorld, ch: Character) -> bool:
    charge, ki = ch.charge, ch.maximum_ki()
    return any(
        charge >= ki * frm and (below < 0 or charge < ki * below) and ch.skill(Skill.CONCENTRATION) < concentration
        for frm, below, concentration in _CHARGE_LIMITS
    )


# Gravity that slows those of no more than so much power by so long; bardock's don't feel the least of it
_HEAVY_GRAVITIES: tuple[tuple[int, int, int], ...] = (
    (10, 10000, PULSE_1SEC),
    (20, 30000, PULSE_2SEC),
    (30, 100000, PULSE_3SEC),
    (40, 200000, PULSE_3SEC),
    (50, 300000, PULSE_3SEC),
    (100, 500000, PULSE_3SEC),
    (200, 1000000, PULSE_3SEC),
    (300, 8000000, PULSE_3SEC),
    (400, 15000000, PULSE_3SEC),
    (500, 25000000, PULSE_4SEC),
    (1000, 35000000, PULSE_5SEC),
    (5000, 100000000, PULSE_5SEC),
    (10000, 200000000, PULSE_5SEC),
)


def _slowed_by_gravity(g: GameWorld, ch: Character) -> None:
    gravity = room_get_gravity(g, ch.in_room)
    heavy = next((h for h in _HEAVY_GRAVITIES if h[0] == gravity), None)
    if (
        heavy is None
        or ch.effective_maximum_power_level() > heavy[1]
        or (gravity == 10 and ch.sensei is Sensei.BARDOCK)
    ):
        return
    ch.send("The gravity slows you down some.\r\n")
    ch.wait = heavy[2]


def _strain(g: GameWorld, ch: Character, limb: Limb, falls: Limb, name: str) -> None:
    """A limb worn by being used for walking, and maybe falling apart, as `falls` says."""
    if ch.limb(limb) >= 50:
        return
    ch.send("@RYour {} is damaged by the forced use!@n\r\n", name)
    ch.set_limb(limb, ch.limb(limb) - rand_number(g, 1, 5))
    if ch.limb(falls) <= 0:
        _tell_both(g, ch, str_format("@RYour {} falls apart!@n", name), str_format("@r$n's@R {} falls apart!@n", name))


def _get_off_seat(g: GameWorld, ch: Character) -> None:
    chair = ch.sits
    if chair is not None:
        chair.sitting = None
        ch.sits = None


class Move(Command):
    """Walking (or piloting, or fleeing) one of the ways out of a room."""

    priority = 100  # over every other command
    min_position = Position.RESTING
    dir: ClassVar[Direction]

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            perform_move(g, ch, self.dir, False)
            return
        if has_flag(ch, PlayerFlag.SELFD):
            ch.send("You are preparing to blow up!\r\n")
            return
        if has_flag(ch, AffFlag.LIQUEFIED):
            ch.send("You are liquefied right now!\r\n")
            return
        if _overcharged(g, ch):
            ch.send(
                "You have too much ki charged. You can't concentrate on keeping it charged while also traveling.\r\n"
            )
            return

        if ch.condition(Condition.DRUNK) > 4 and (rand_number(g, 1, 9) + ch.condition(Condition.DRUNK)) >= rand_number(
            g, 14, 20
        ):
            ch.send("You wobble around and then fall on your ass.\r\n")
            act(g, "@C$n@W wobbles around before falling on $s ass@n.", True, ch, None, None, act_target(act_to.room))
            ch.position = Position.SITTING
            return

        if ch.fighting is not None and not ch.is_npc():
            CmdFlee.run(ch, str_format("{}", self.dir.label))
            return

        if has_flag(ch, PlayerFlag.PILOTING):
            vehicle: Object | None = None
            controls = find_control(g, ch)
            noship = False
            if controls is None and ch.admlevel < AdminLevel.IMMORTAL:
                noship = True
            else:
                vehicle = find_vehicle_by_vnum(g, obj_vnum(nn(controls).value[(0)]))
                if vehicle is None:
                    noship = True
            if noship:
                ch.send("Your ship controls are not here or your ship was not found, report to Iovan!\r\n")
                return
            if controls is not None and vehicle is not None:
                if controls.value[(2)] <= 0:
                    ch.send("The ship is out of fuel!\r\n")
                    return
                drive_in_direction(g, ch, vehicle, self.dir)
                if controls.value[(1)] == 1:
                    ch.wait = PULSE_2SEC
                elif controls.value[(1)] == 2:
                    ch.wait = PULSE_1SEC
            return
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return
        if not ch.is_npc():
            busy = False
            for obj in room_contents(g, ch.in_room):
                if obj.kicharge > 0 and obj.user is ch:
                    busy = True
            if busy:
                ch.send("You are too busy controlling your attack!\r\n")
                return

        limbs = [ch.limb(i) for i in Limb]
        if not ch.is_npc() and all(c <= 0 for c in limbs) and not has_flag(ch, AffFlag.FLYING):
            ch.send("Unless you fly, you can't get far with no limbs.\r\n")
            return
        if ch.grappling is not None or ch.grappled is not None:
            ch.send("You are grappling with someone!\r\n")
            return
        absorbing = ch.absorbing
        if absorbing is not None:
            ch.send("You are busy absorbing from {}!\r\n", absorbing.display_name())
            return
        absorbby = ch.absorbby
        if absorbby is not None:
            if axion_dice(g, 0) < absorbby.skill(Skill.ABSORB):
                ch.send("You are being held by {}, they are absorbing you!\r\n", absorbby.display_name())
                absorbby.send("{} struggles in your grasp!\r\n", ch.display_name())
                ch.wait = PULSE_2SEC
                return
            act(
                g,
                "@c$N@W manages to break loose of @C$n's@W hold!@n",
                True,
                absorbby,
                None,
                ch,
                act_target(act_to.notvict),
            )
            act(g, "@WYou manage to break loose of @C$n's@W hold!@n", True, absorbby, None, ch, act_target(act_to.vict))
            act(g, "@c$N@W manages to break loose of your hold!@n", True, absorbby, None, ch, act_target(act_to.actor))
            absorbby.absorbing = None
            ch.absorbby = None
        if not ch.gets_past_blockers():
            return
        if opt_gt(ch.listenroom, room_vnum(0)):
            ch.send("You stop eavesdropping.\r\n")
            ch.listenroom = room_vnum(0)
        if not ch.is_npc():
            if has_flag(ch, PrefFlag.ARENAWATCH):
                set_flag(ch, PrefFlag.ARENAWATCH, False)
                ch.arenawatch = -1
            if ch.in_room is not None and ch.in_room not in (room_vnum(0), room_vnum(1)):
                ch.load_room = ch.in_room
            _slowed_by_gravity(g, ch)
            flying = has_flag(ch, AffFlag.FLYING)
            if has_flag(room_of(g, ch.in_room), RoomFlag.SPACE) and ch.admlevel < AdminLevel.IMMORTAL:
                ch.send("You struggle to cross the vast distance.\r\n")
                ch.wait = PULSE_6SEC
            elif (
                ch.limb(Limb.RIGHT_LEG) <= 0
                and ch.limb(Limb.LEFT_LEG) <= 0
                and ch.limb(Limb.RIGHT_ARM) <= 0
                and not flying
            ):
                _tell_both(
                    g,
                    ch,
                    "@wYou slowly pull yourself along with your arm...@n",
                    "@C$n@w slowly pulls $mself along with one arm...@n",
                )
                _strain(
                    g, ch, Limb.LEFT_ARM, Limb.RIGHT_ARM, "left arm"
                )  # quirk: whether it falls apart is the right arm's state
                ch.wait = PULSE_5SEC
            elif (
                ch.limb(Limb.RIGHT_LEG) <= 0
                and ch.limb(Limb.LEFT_LEG) <= 0
                and ch.limb(Limb.LEFT_ARM) <= 0
                and not flying
            ):
                _tell_both(
                    g,
                    ch,
                    "@wYou slowly pull yourself along with your arm...@n",
                    "@C$n@w slowly pulls $mself along with one arm...@n",
                )
                _strain(g, ch, Limb.RIGHT_ARM, Limb.RIGHT_ARM, "right arm")
                ch.wait = PULSE_5SEC
            elif ch.limb(Limb.RIGHT_LEG) <= 0 and ch.limb(Limb.LEFT_LEG) <= 0 and not flying:
                _tell_both(
                    g,
                    ch,
                    "@wYou slowly pull yourself along with your arms...@n",
                    "@C$n@w slowly pulls $mself along with one arms...@n",
                )
                _strain(g, ch, Limb.LEFT_ARM, Limb.LEFT_ARM, "left arm")
                _strain(g, ch, Limb.RIGHT_ARM, Limb.RIGHT_ARM, "right arm")
                ch.wait = PULSE_3SEC
            elif ch.limb(Limb.RIGHT_LEG) <= 0 and not flying:
                _tell_both(g, ch, "@wYou hop on one leg...@n", "@C$n@w hops on one leg...@n")
                _strain(g, ch, Limb.LEFT_LEG, Limb.LEFT_LEG, "left leg")
                ch.wait = PULSE_2SEC
            elif ch.limb(Limb.LEFT_LEG) <= 0 and not flying:
                _tell_both(g, ch, "@wYou hop on one leg...@n", "@C$n@w hops on one leg...@n")
                _strain(g, ch, Limb.RIGHT_LEG, Limb.RIGHT_LEG, "right leg")
                ch.wait = PULSE_2SEC
            elif ch.position == Position.RESTING:
                _tell_both(g, ch, "@wYou crawl on your hands and knees.@n", "@C$n@w crawls on $s hands and knees.@n")
                _get_off_seat(g, ch)
                ch.wait = PULSE_3SEC
            elif ch.position == Position.SITTING:
                _tell_both(
                    g, ch, "@wYou shuffle on your hands and knees.@n", "@C$n@w shuffles on $s hands and knees.@n"
                )
                _get_off_seat(g, ch)
                ch.wait = PULSE_2SEC
            elif ch.position < Position.RESTING:
                ch.send("You are in no condition to move! Try standing...\r\n")
                return
        perform_move(g, ch, self.dir, False)
        if ch.rdisplay and ch.rdisplay != "Empty":
            ch.rdisplay = "Empty"


class Cardinal(Move):
    """The directions that win over the diagonals: n is north, not ne."""

    priority = 105


class CmdNorth(Cardinal):
    names = (Name("north", "n"),)
    dir = Direction.NORTH


class CmdEast(Cardinal):
    names = (Name("east", "e"),)
    dir = Direction.EAST


class CmdSouth(Cardinal):
    names = (Name("south", "s"),)
    dir = Direction.SOUTH


class CmdWest(Cardinal):
    names = (Name("west", "w"),)
    dir = Direction.WEST


class CmdUp(Cardinal):
    names = (Name("up", "u"),)
    dir = Direction.UP


class CmdDown(Cardinal):
    names = (Name("down", "d"),)
    dir = Direction.DOWN


class CmdNorthwest(Move):
    names = (Name("northwest", "northw"), "nw")
    dir = Direction.NORTHWEST


class CmdNortheast(Move):
    names = (Name("northeast", "northe"), "ne")
    dir = Direction.NORTHEAST


class CmdSoutheast(Move):
    names = (Name("southeast", "southe"), "se")
    dir = Direction.SOUTHEAST


class CmdSouthwest(Move):
    names = (Name("southwest", "southw"), "sw")
    dir = Direction.SOUTHWEST


class CmdInside(Move):
    names = (Name("inside", "in"),)
    dir = Direction.INSIDE


class CmdOutside(Move):
    names = (Name("outside", "out"),)
    dir = Direction.OUTSIDE


def _find_door(g: GameWorld, ch: Character, type_: str, dir_: str, cmdname: str) -> Direction | None:
    """The door ch means, by direction or keyword; None, having said why, for none."""
    if dir_:  # a direction was specified
        door = Direction.find(dir_)
        if door is None:
            ch.send("That's not a direction.\r\n")
            return None
        ex = ch.exit(door)
        if ex is not None:
            if ex.keyword:
                if is_name(type_, ex.keyword):
                    return door
                ch.send("I see no {} there.\r\n", type_)
                return None
            return door
        ch.send("I really don't see how you can {} anything there.\r\n", cmdname)
        return None
    # try to locate the keyword
    if not type_:
        ch.send("What is it you want to {}?\r\n", cmdname)
        return None
    for door in Direction:
        ex = ch.exit(door)
        if ex is not None and ex.keyword and is_name(type_, ex.keyword):
            return door
    ch.send("There doesn't seem to be {} {} that could be manipulated in that way here.\r\n", AN(type_), type_)
    return None


def _has_key(g: GameWorld, ch: Character, key: obj_vnum | None) -> bool:
    if key == obj_vnum(1):
        return True
    if any(obj_get_vnum(g, o) == key for o in ch.inventory):
        return True
    return any((eq := ch.equipment[i]) is not None and obj_get_vnum(g, eq) == key for i in WearSlot)


@dataclass(frozen=True, slots=True)
class _door_needs:
    """What a door command needs the door to be."""

    open: bool = False
    closed: bool = False
    unlocked: bool = False
    locked: bool = False


class door_act(IntEnum):
    """What a door command does, in the order the tables below have them."""

    OPEN = 0
    CLOSE = 1
    UNLOCK = 2
    LOCK = 3
    PICK = 4


_CMD_DOOR = name_table(("open", "close", "unlock", "lock", "pick"))  # by door_act

_FLAGS_DOOR = (
    _door_needs(closed=True, unlocked=True),  # open
    _door_needs(open=True),  # close
    _door_needs(closed=True, locked=True),  # unlock
    _door_needs(closed=True, unlocked=True),  # lock
    _door_needs(closed=True, locked=True),  # pick
)


class _change(Enum):
    set = auto()
    clear = auto()
    toggle = auto()


def _change_flag[E: GameFlag](flags: E, how: _change, flag: E) -> E:
    """The flags with flag set, cleared or toggled."""
    if how is _change.set:
        return flags | flag
    if how is _change.clear:
        return flags & ~flag
    return flags ^ flag


def _change_door(
    g: GameWorld,
    room: room_vnum | None,
    obj: Object | None,
    door: Direction | None,
    how: _change,
    cont_bit: ContainerFlag,
    ex_bit: ExitFlag,
) -> None:
    """A container's flag, or the door's, in that room that way, changed."""
    if obj is not None:
        obj.set_container_flags(_change_flag(obj.container_flags(), how, cont_bit))
        return
    exit_ = nn(room_get_dir_option(g, room, nn(door)))
    exit_.exit_info = _change_flag(exit_.exit_info, how, ex_bit)


@dataclass(frozen=True, slots=True)
class _door_change:
    """What open, close, unlock and lock do, and what's said of a ship's hatch opened or closed: from inside (seen
    inside, then outside, then of space), and as the ship from outside (the same); else, the words for a door and what
    the other side hears."""

    how: _change
    cont_bit: ContainerFlag
    ex_bit: ExitFlag
    always_say_obj: bool
    inside_ship: tuple[str, str, str] = ("", "", "")
    outside_ship: tuple[str, str, str] = ("", "", "")
    you: str = ""  # none for a ship's hatch
    they: str = ""
    inside_heard: str = ""
    outside_heard: str = ""


_DOOR_CHANGES = (
    _door_change(_change.clear, ContainerFlag.CLOSED, ExitFlag.CLOSED, False,
                 ("@wThe ship hatch opens slowly and settles onto the ground outside.\r\n", "@wThe ship hatch opens slowly and settles onto the ground.\r\n", "@wA great vortex forms as air begins to get sucked out into the void!\r\n"),
                 ("@wThe ship hatch opens slowly and settles onto the ground.\r\n", "@wThe ship hatch opens slowly.\r\n", "@wThe air starts getting sucked out into space as the hatch opens!\r\n"),
                 "@wYou open @c$p@w.", "@C$n@w opens @c$p@w.", "@wThe door to {}@w is opened from the other side.\r\n", "@wThe door is opened from the other side.\r\n"),
    _door_change(_change.set, ContainerFlag.CLOSED, ExitFlag.CLOSED, False,
                 ("@wThe ship hatch slowly closes, sealing the ship from the outside.\r\n", "@wThe ship hatch slowly closes, sealing the ship.\r\n", "@wThe air stops getting sucked out into space as the hatch seals!\r\n"),
                 ("@wThe ship hatch slowly closes, sealing the ship.\r\n", "@wThe ship hatch slowly closes, sealing the ship from the outside.\r\n", "@wAir stops getting sucked out into space as the hatch seals!\r\n"),
                 "@wYou close @c$p@w.", "@C$n@w closes @c$p@w.", "@wThe door to {}@w is closed from the other side.\r\n", "@wThe door to {}@w is closed from the other side.\r\n"),
    _door_change(_change.clear, ContainerFlag.LOCKED, ExitFlag.LOCKED, True),
    _door_change(_change.set, ContainerFlag.LOCKED, ExitFlag.LOCKED, True),
)  # fmt: skip


def _send_to_room_of(g: GameWorld, room: room_vnum | None, fmt: str, about: Object) -> None:
    send_to_room(g, room, str_format(fmt, about.short_description))


def _do_doorcmd(g: GameWorld, ch: Character, obj: Object | None, door: Direction | None, scmd: door_act) -> None:
    num: room_vnum | None = room_vnum(0)
    other_room: room_vnum | None = None
    back: room_direction_data | None = None
    hatch: Object | None = None
    vehicle: Object | None = None

    # A hatch's ship, or a ship's hatch, which ch goes in to find
    if obj is not None and obj.type_flag == ItemType.HATCH:
        vehicle = find_vehicle_by_vnum(g, obj_vnum(obj.value[VAL_HATCH_DEST]))
    elif obj is not None and obj.type_flag == ItemType.VEHICLE:
        if room_of(g, room_vnum(obj.value[VAL_PORTAL_DEST])) is not None:
            num = ch.in_room
            ch.leave()
            char_to_room(g, ch, room_vnum(obj.value[VAL_PORTAL_DEST]))
        hatch = _last_of(room_contents(g, ch.in_room), lambda item: item.type_flag == ItemType.HATCH)

    if not events.door(ch, scmd, door):
        return

    buf = str_format("$n {}s ", _CMD_DOOR[scmd])
    if obj is None:
        other_room = nn(ch.exit(nn(door))).to_room
        if other_room is not None:
            back = room_get_dir_option(g, other_room, nn(door).reverse())
            if back is not None and back.to_room != ch.in_room:
                back = None

    if scmd == door_act.PICK:
        _change_door(g, ch.in_room, obj, door, _change.toggle, ContainerFlag.LOCKED, ExitFlag.LOCKED)
        if back is not None:
            _change_door(g, other_room, obj, nn(door).reverse(), _change.toggle, ContainerFlag.LOCKED, ExitFlag.LOCKED)
        ch.send("The lock quickly yields to your skills.\r\n")
        buf = "$n skillfully picks the lock on "
    else:
        d = _DOOR_CHANGES[scmd]

        def to(room: room_vnum | None, o: Object | None) -> None:
            _change_door(g, room, o, door, d.how, d.cont_bit, d.ex_bit)

        if obj is not None and obj.type_flag == ItemType.HATCH and vehicle is not None:
            to(ch.in_room, vehicle)
            if not d.you:
                pass  # locks are silent
            elif opt_gt(obj_get_vnum(g, obj), obj_vnum(19199)):
                send_to_room(g, ch.in_room, d.inside_ship[0])
                send_to_room(g, vehicle.in_room, d.inside_ship[1])
                if has_flag(room_of(g, vehicle.in_room), RoomFlag.SPACE):
                    send_to_room(g, ch.in_room, d.inside_ship[2])
            else:
                _tell_both(g, ch, d.you, d.they, obj)
                _send_to_room_of(g, vehicle.in_room, d.inside_heard, vehicle)
            vehicle = None
        if obj is not None and obj.type_flag == ItemType.VEHICLE and hatch is not None:
            to(ch.in_room, hatch)
            ch.leave()
            char_to_room(g, ch, num)
            if not d.you:
                pass  # locks are silent
            elif opt_gt(obj_get_vnum(g, obj), obj_vnum(19199)):
                send_to_room(g, num, d.outside_ship[0])
                send_to_room(g, hatch.in_room, d.outside_ship[1])
                if obj.in_room is not None and has_flag(room_of(g, obj.in_room), RoomFlag.SPACE):
                    send_to_room(g, num, d.outside_ship[2])
            else:
                _tell_both(g, ch, d.you, d.they, obj)
                _send_to_room_of(g, hatch.in_room, d.outside_heard, hatch)
            hatch = None
        to(ch.in_room, obj)
        if back is not None:
            _change_door(g, other_room, obj, nn(door).reverse(), d.how, d.cont_bit, d.ex_bit)
        if obj is None:
            ch.send(
                "You {} the {} that leads {}.\r\n",
                _CMD_DOOR[scmd],
                nn(ch.exit(nn(door))).keyword or "door",
                nn(door).label,
            )
        elif d.always_say_obj or (obj.type_flag != ItemType.VEHICLE and obj.type_flag != ItemType.HATCH):
            ch.send("You {} {}.\r\n", _CMD_DOOR[scmd], obj.short_description)

    # Notify the room.
    dbuf = "" if obj is not None else nn(door).label
    keyword = "" if obj is not None else until_nul(nn(ch.exit(nn(door))).keyword)  # NUL-ended: a std::string field
    buf += str_format(
        "{}{}{}{}.",
        "" if obj is not None else "the ",
        "$p" if obj is not None else "$F" if keyword else "door",
        "" if obj is not None else " that leads ",
        dbuf,
    )
    if obj is None or obj.in_room is not None:
        act(g, buf, False, ch, obj, keyword or None, act_target(act_to.room))

    # Notify the other room
    if back is not None and scmd in (door_act.OPEN, door_act.CLOSE):
        send_to_room(
            g,
            nn(ch.exit(nn(door))).to_room,
            str_format(
                "The {} that leads {} is {}{} from the other side.\r\n",
                "door" if not back.keyword else fname(back.keyword),
                dbuf,
                _CMD_DOOR[scmd],
                "d" if scmd == door_act.CLOSE else "ed",
            ),
        )
    elif back is not None and scmd in (door_act.LOCK, door_act.UNLOCK):
        send_to_room(
            g,
            nn(ch.exit(nn(door))).to_room,
            str_format(
                "The {} that leads {} is {}ed from the other side.\r\n",
                "door" if not back.keyword else fname(back.keyword),
                dbuf,
                _CMD_DOOR[scmd],
            ),
        )


def _ok_pick(
    g: GameWorld,
    ch: Character,
    keynum: obj_vnum | None,
    pickproof: bool,
    dclock: int,
    scmd: door_act,
    hatch: Object | None,
) -> bool:
    if scmd != door_act.PICK:
        return True
    # PICKING_LOCKS is not an untrained skill
    if not ch.skill(Skill.OPEN_LOCK):
        ch.send("You have no idea how!\r\n")
        return False
    if not any(
        obj_get_vnum(g, obj) == obj_vnum(18)
        and not has_flag(obj, ExtraFlag.BROKEN)
        and not has_flag(obj, ExtraFlag.FORGED)
        for obj in ch.inventory
    ):
        ch.send("You need a lock picking kit.\r\n")
        return False
    if hatch is not None and hatch.type_flag in (ItemType.HATCH, ItemType.VEHICLE):
        ch.send("No picking ship hatches.\r\n")
        return False
    skill_lvl = roll_skill(g, ch, Skill.OPEN_LOCK)
    if dclock == 0:
        dclock = rand_number(g, 1, 101)

    if keynum is None:
        ch.send("Odd - you can't seem to find a keyhole.\r\n")
    elif pickproof:
        ch.send("It resists your attempts to pick it.\r\n")
        act(g, "@c$n@w puts a set of lockpick tools away.@n", True, ch, None, None, act_target(act_to.room))
    elif ch.current_stamina() < ch.maximum_stamina() // 30:
        ch.send("You don't have the stamina to try, it takes percision to pick locks.Not shaking tired hands.\r\n")
    elif dclock > skill_lvl - 2:
        ch.send("You failed to pick the lock...\r\n")
        act(g, "@c$n@w puts a set of lockpick tools away.@n", True, ch, None, None, act_target(act_to.room))
        ch.lose_stamina(ch.current_stamina() // 30, 0)
    else:
        ch.lose_stamina(ch.current_stamina() // 30, 0)
        return True
    return False


def _door_flagged(
    g: GameWorld, ch: Character, obj: Object | None, door: Direction | None, cont_flag: ContainerFlag, ex_flag: ExitFlag
) -> bool:
    """Whether obj, or else the door, has a flag: the container's, or the exit's."""
    if obj is not None:
        return has_flag(obj, cont_flag)
    return has_flag(nn(ch.exit(nn(door))), ex_flag)


def _door_openable(g: GameWorld, ch: Character, obj: Object | None, door: Direction | None) -> bool:
    if obj is None:
        return has_flag(nn(ch.exit(nn(door))), ExitFlag.ISDOOR)
    return obj.type_flag in (
        ItemType.CONTAINER,
        ItemType.VEHICLE,
        ItemType.HATCH,
        ItemType.WINDOW,
        ItemType.PORTAL,
    ) and has_flag(obj, ContainerFlag.CLOSEABLE)


class DoorCommand(Command):
    """Opens, closes, unlocks, locks or picks a door, or a container."""

    priority = 10
    min_position = Position.SITTING
    act: ClassVar[door_act]

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        door: Direction | None = None
        argument = skip_spaces(argument)
        if not argument:
            word = _CMD_DOOR[self.act]
            ch.send("{}{} what?\r\n", upper(word[0]), word[1:])
            return
        type_, rest = take_arg(argument)
        dir_, rest = take_arg(rest)
        found, _, obj = generic_find(g, type_, FindFlag.OBJ_INV | FindFlag.OBJ_ROOM, ch)
        if found is None:
            door = _find_door(g, ch, type_, dir_, _CMD_DOOR[self.act])
        if obj is not None and obj.type_flag not in (ItemType.CONTAINER, ItemType.VEHICLE, ItemType.HATCH):
            obj = None
            door = _find_door(g, ch, type_, dir_, _CMD_DOOR[self.act])
        if obj is None and door is None:
            return

        keynum = vnum_or_none(obj_vnum, obj.value[VAL_KEY_KEYCODE]) if obj is not None else nn(ch.exit(nn(door))).key
        if not (obj.value[VAL_DOOR_DCLOCK] if obj is not None else nn(ch.exit(nn(door))).dclock):
            if obj is not None:
                obj.value[VAL_DOOR_DCLOCK] = 20
            else:
                nn(ch.exit(nn(door))).dclock = 20
        closed = _door_flagged(g, ch, obj, door, ContainerFlag.CLOSED, ExitFlag.CLOSED)
        locked = _door_flagged(g, ch, obj, door, ContainerFlag.LOCKED, ExitFlag.LOCKED)
        needs = _FLAGS_DOOR[self.act]

        if not _door_openable(g, ch, obj, door):
            act(g, "You can't $F that!", False, ch, None, _CMD_DOOR[self.act], act_target(act_to.actor))
        elif closed and needs.open:
            ch.send("But it's already closed!\r\n")
        elif not closed and needs.closed:
            ch.send("But it's currently open!\r\n")
        elif not locked and needs.locked:
            ch.send("Oh.. it wasn't locked, after all..\r\n")
        elif locked and needs.unlocked:
            ch.send("It seems to be locked.\r\n")
        elif (
            not _has_key(g, ch, keynum)
            and not has_flag(ch, AdminFlag.NOKEYS)
            and self.act in (door_act.LOCK, door_act.UNLOCK)
        ):
            ch.send("You don't seem to have the proper key.\r\n")
        else:
            pickproof = _door_flagged(g, ch, obj, door, ContainerFlag.PICKPROOF, ExitFlag.PICKPROOF)
            dclock = obj.value[VAL_DOOR_DCLOCK] if obj is not None else nn(ch.exit(nn(door))).dclock
            if _ok_pick(g, ch, keynum, pickproof, dclock, self.act, obj):
                _do_doorcmd(g, ch, obj, door, self.act)
            elif obj is None:  # quirk: a door that fails to be picked is tried again, to no end
                _ok_pick(g, ch, keynum, pickproof, dclock, self.act, None)


class CmdOpen(DoorCommand):
    names = (Name("open", "ope"),)
    act = door_act.OPEN


class CmdClose(DoorCommand):
    names = (Name("close", "cl"),)
    act = door_act.CLOSE


class CmdUnlock(DoorCommand):
    names = ("unlock",)
    act = door_act.UNLOCK


class CmdLock(DoorCommand):
    names = (Name("lock", "loc"),)
    act = door_act.LOCK


class CmdPick(DoorCommand):
    names = (Name("pick", "pi"),)
    min_position = Position.STANDING
    min_level = 1
    act = door_act.PICK


def _portal_move_cost(g: GameWorld, ch: Character, dest_room: room_vnum | None, need_specials_check: bool) -> int:
    """The checks entering and leaving an object share. Returns the movement points it costs, or -1 (after telling ch
    why) when ch can't go."""
    master = ch.master
    # charmed?
    if has_flag(ch, AffFlag.CHARM) and master is not None and ch.in_room == master.in_room:
        ch.send("The thought of leaving your master makes you weep.\r\n")
        act(g, "$n bursts into tears.", False, ch, None, None, act_target(act_to.room))
        return -1

    # move points needed is avg. move loss for src and destination sect type
    need_movement = _walk_cost(g, ch)
    if ch.current_stamina() < need_movement and not has_flag(ch, AffFlag.FLYING) and not ch.is_npc():
        if need_specials_check and master is not None:
            ch.send("You are too exhausted to follow.\r\n")
        else:
            ch.send("You are too exhausted.\r\n")
        return -1
    if has_flag(room_of(g, ch.in_room), RoomFlag.ATRIUM) and not House_can_enter(g, ch, dest_room):
        ch.send("That's private property -- no trespassing!\r\n")
        return -1
    if (
        has_flag(room_of(g, dest_room), RoomFlag.TUNNEL)
        and num_pc_in_room(g, room_of(g, dest_room)) >= g.config_info.play.tunnel_size
    ):
        if g.config_info.play.tunnel_size > 1:
            ch.send("There isn't enough room for you to go there!\r\n")
        else:
            ch.send("There isn't enough room there for more than one person!\r\n")
        return -1
    return need_movement


def _bring_held(g: GameWorld, ch: Character, drag_wakes_first: bool) -> None:
    """Whomever ch drags or carries, brought along into the room ch has come to (with their seat): told of it before
    being moved when entering, after when leaving."""
    drag = ch.drag
    if drag is not None:
        act(g, "@wYou drag @C$N@w with you.@n", True, ch, None, drag, act_target(act_to.actor))
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, drag, act_target(act_to.room))

        def wakes() -> None:
            if _feels_moved(g, drag):
                drag.send("You feel your sleeping body being moved.\r\n")
                if drag.is_npc() and drag.fighting is None:
                    set_fighting(g, drag, ch)

        if drag_wakes_first:
            wakes()
        _bring(g, ch, drag)
        if not drag_wakes_first:
            wakes()
    carrying = ch.carried_character()
    if carrying is not None:
        act(g, "@wYou carry @C$N@w with you.@n", True, ch, None, carrying, act_target(act_to.actor))
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, carrying, act_target(act_to.room))
        if drag_wakes_first and _feels_moved(g, carrying):
            carrying.send("You feel your sleeping body being moved.\r\n")
        _bring(g, ch, carrying)
        if not drag_wakes_first and _feels_moved(g, carrying):
            carrying.send("You feel your sleeping body being moved.\r\n")


def _do_simple_enter(g: GameWorld, ch: Character, obj: Object, need_specials_check: bool) -> bool:
    dest_room = room_vnum(obj.value[VAL_PORTAL_DEST])
    was_in = ch.in_room

    need_movement = _portal_move_cost(g, ch, dest_room, need_specials_check)
    if need_movement < 0:
        return False
    # Mortals and low level gods cannot enter greater god rooms.
    if has_flag(room_of(g, dest_room), RoomFlag.GODROOM) and ch.admlevel < AdminLevel.GREATER_GOD:
        ch.send("You aren't godly enough to use that room!\r\n")
        return False
    # Now we know we're allowed to go into the room.
    if not (ch.is_npc() or has_flag(ch, AdminFlag.WALKANYWHERE)) and not has_flag(ch, AffFlag.FLYING):
        ch.lose_stamina(need_movement, 0)

    act(g, "$n enters $p.", True, ch, obj, None, act_target(act_to.room, sneak_resist=True))

    if ch.drag is not None:
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, ch.drag, act_target(act_to.room))
    if ch.carried_character() is not None:
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, ch.carried_character(), act_target(act_to.room))
    ch.leave()
    char_to_room(g, ch, dest_room)

    # move them first, then move them back if they aren't allowed to go. see if an entry trigger disallows the move
    if not events.entry(ch):
        ch.leave()
        char_to_room(g, ch, was_in)
        return False

    if obj.type_flag == ItemType.PORTAL:
        act(g, "$n arrives from $p.", False, ch, obj, None, act_target(act_to.room, sneak_resist=True))
    else:
        act(g, "$n arrives from outside.", False, ch, None, None, act_target(act_to.room, sneak_resist=True))
    _bring_held(g, ch, True)

    if ch.desc is not None:
        look_at_room(g, ch.in_room, ch, 0)

    if has_flag(room_of(g, ch.in_room), RoomFlag.DEATH) and not has_flag(ch, AdminFlag.WALKANYWHERE):
        log_death_trap(g, ch)
        death_cry(ch)
        ch.extract()
        return False

    events.entry_remembered(ch)
    events.greet_remembered(ch)
    return True


def _perform_enter_obj(g: GameWorld, ch: Character, obj: Object, need_specials_check: bool) -> bool:
    was_in = ch.in_room
    could_move = False

    if ch.grappling is not None or ch.grappled is not None:
        ch.send("You are grappling with someone!\r\n")
        return False

    if obj.type_flag in (ItemType.VEHICLE, ItemType.PORTAL):
        dest = obj.value[VAL_PORTAL_DEST]
        if has_flag(obj, ContainerFlag.CLOSED):
            ch.send("But it's closed!\r\n")
        elif vnum_or_none(room_vnum, dest) is not None and room_of(g, room_vnum(dest)) is not None:
            if 45000 <= dest <= 45099 and any(True for _ in room_people(g, room_vnum(dest))):
                ch.send("Only one person can fit in there at a time.\r\n")
                return False
            could_move = _do_simple_enter(g, ch, obj, need_specials_check)
            if could_move:
                for fol in ch.followers:
                    if fol.in_room == was_in and fol.position >= Position.STANDING:
                        act(g, "You follow $N.\r\n", False, fol, None, ch, act_target(act_to.actor))
                        _perform_enter_obj(g, fol, obj, True)
        else:
            ch.send("It doesn't look like you can enter it at the moment.\r\n")
    else:
        ch.send("You can't enter that!\r\n")
    return could_move


class CmdEnter(Command):
    names = (Name("enter", "ent"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        move_dir: Direction | None = None
        buf, _ = take_arg(argument)

        if buf:  # an argument was supplied, search for door keyword
            t = search_target(buf)
            # Is the object in the room? In the character's inventory? Is the character carrying (wearing) it?
            obj = get_obj_in_list_vis(g, ch, t, room_contents_slot(g, ch.in_room) or id_list())
            if obj is None:
                t.number = None
                obj = get_obj_in_list_vis(g, ch, t, ch.carrying)
            if obj is None:
                t.number = None
                obj = get_obj_in_equip_vis(g, ch, t, ch.equipment)
            if obj is not None:  # We have an object to enter
                _perform_enter_obj(g, ch, obj, False)
            else:  # Is there a door to enter?
                for door in Direction:
                    ex = ch.exit(door)
                    if ex is not None and ex.keyword and isname(buf, ex.keyword):
                        move_dir = door
                # Did we find what they wanted to enter.
                if move_dir is not None:
                    perform_move(g, ch, move_dir, True)
                else:
                    ch.send("There is no {} here.\r\n", buf)
        elif has_flag(room_of(g, ch.in_room), RoomFlag.INDOORS):
            ch.send("You are already indoors.\r\n")
        else:
            # try to locate an entrance
            for door in Direction:
                ex = ch.exit(door)
                if (
                    ex is not None
                    and ex.to_room is not None
                    and not has_flag(ex, ExitFlag.CLOSED)
                    and has_flag(room_of(g, ex.to_room), RoomFlag.INDOORS)
                ):
                    move_dir = door
            if move_dir is not None:
                perform_move(g, ch, move_dir, True)
            else:
                ch.send("You can't seem to find anything to enter.\r\n")


def _do_simple_leave(g: GameWorld, ch: Character, obj: Object, need_specials_check: bool) -> bool:
    was_in = ch.in_room
    dest_room: room_vnum | None = None
    vehicle: Object | None = None

    if obj.type_flag != ItemType.PORTAL:
        vehicle = find_vehicle_by_vnum(g, obj_vnum(obj.value[VAL_HATCH_DEST]))

    if vehicle is None and obj.type_flag != ItemType.PORTAL:
        ch.send("That doesn't appear to lead anywhere.\r\n")
        return False
    if obj.type_flag == ItemType.PORTAL and has_flag(obj, ContainerFlag.CLOSED):
        ch.send("But it's closed!\r\n")
        return False
    if vehicle is not None:
        dest_room = vehicle.in_room
        if dest_room is None:
            ch.send("That doesn't appear to lead anywhere.\r\n")
            return False
    else:
        dest_room = room_vnum(obj.value[VAL_PORTAL_DEST])
        if room_of(g, dest_room) is None:
            ch.send("That doesn't appear to lead anywhere.\r\n")
            return False

    need_movement = _portal_move_cost(g, ch, dest_room, need_specials_check)
    if need_movement < 0:
        return False
    # Now we know we're allowed to go into the room.
    if not (ch.is_npc() or has_flag(ch, AdminFlag.WALKANYWHERE)) and not has_flag(ch, AffFlag.FLYING):
        ch.lose_stamina(need_movement, 0)

    act(g, "$n leaves $p.", True, ch, vehicle, None, act_target(act_to.room, sneak_resist=True))

    if ch.drag is not None:
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, ch.drag, act_target(act_to.room))
    if ch.carried_character() is not None:
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, ch.carried_character(), act_target(act_to.room))
    ch.leave()
    char_to_room(g, ch, dest_room)

    # move them first, then move them back if they aren't allowed to go. see if an entry trigger disallows the move
    if not events.entry(ch):
        ch.leave()
        char_to_room(g, ch, was_in)
        return False

    if vehicle is not None:
        act(g, "$n arrives from inside $p.", True, ch, vehicle, None, act_target(act_to.room, sneak_resist=True))
    else:
        act(g, "$n arrives from inside", True, ch, None, None, act_target(act_to.room, sneak_resist=True))
    _bring_held(g, ch, False)

    send_to_sense(g, 0, "You sense someone ", ch)
    buf3 = str_format(
        "@D[@GBlip@D]@Y {}\r\n@RSomeone has entered your scouter detection range.@n",
        add_commas(ch.current_power_level()),
    )
    send_to_scouter(g, buf3, ch, 0, 0)

    if ch.desc is not None:
        act(g, obj.action_description, True, ch, obj, None, act_target(act_to.actor))  # empty sends nothing
        look_at_room(g, ch.in_room, ch, 0)

    if has_flag(room_of(g, ch.in_room), RoomFlag.DEATH) and not has_flag(ch, AdminFlag.WALKANYWHERE):
        log_death_trap(g, ch)
        death_cry(ch)
        ch.extract()
        return False

    events.entry_remembered(ch)
    events.greet_remembered(ch)
    return True


def _perform_leave_obj(g: GameWorld, ch: Character, obj: Object, need_specials_check: bool) -> bool:
    was_in = ch.in_room
    could_move = False

    if ch.grappling is not None or ch.grappled is not None:
        ch.send("You are grappling with someone!\r\n")
        return False

    if has_flag(obj, ContainerFlag.CLOSED):
        ch.send("But the way out is closed.\r\n")
    elif vnum_or_none(room_vnum, obj.value[VAL_HATCH_DEST]) is not None:
        could_move = _do_simple_leave(g, ch, obj, need_specials_check)
        if could_move:
            for fol in ch.followers:
                if fol.in_room == was_in and fol.position >= Position.STANDING:
                    act(g, "You follow $N.\r\n", False, fol, None, ch, act_target(act_to.actor))
                    _perform_leave_obj(g, fol, obj, True)
    return could_move


class CmdLeave(Command):
    names = (Name("leave", "lea"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return

        for obj in room_contents(g, ch.in_room):
            if ch.can_see_object(obj) and obj.type_flag in (ItemType.HATCH, ItemType.PORTAL):
                _perform_leave_obj(g, ch, obj, False)
                return

        if ch.is_outside():
            ch.send("You are outside.. where do you want to go?\r\n")
            return
        for door in Direction:
            ex = ch.exit(door)
            if (
                ex is not None
                and ex.to_room is not None
                and not has_flag(ex, ExitFlag.CLOSED)
                and not has_flag(room_of(g, ex.to_room), RoomFlag.INDOORS)
            ):
                perform_move(g, ch, door, True)
                return
        ch.send("I see no obvious exits to the outside.\r\n")


def _handle_fall(g: GameWorld, ch: Character) -> None:
    """ch falling down through the sky to the ground below, and swimming or drowning if it's deep water."""
    while (down := ch.exit(Direction.DOWN)) is not None and room_sect(g, ch.in_room) == Sector.FLYING:
        room = down.to_room
        ch.leave()
        char_to_room(g, ch, room)
        carrying = ch.carried_character()
        if carrying is not None:
            carrying.leave()
            char_to_room(g, carrying, room)
        if ch.exit(Direction.DOWN) is None or room_sect(g, ch.in_room) != Sector.FLYING:
            act(g, "@r$n slams into the ground!@n", True, ch, None, None, act_target(act_to.room))
            ch.lose_health(ch.effective_maximum_power_level() // 20, 1)
            act(g, "@rYou slam into the ground!@n", True, ch, None, None, act_target(act_to.actor))
            look_at_room(g, ch.in_room, ch, 0)
        else:
            act(g, "@r$n pummets down toward the ground below!@n", True, ch, None, None, act_target(act_to.room))
    if (
        room_sect(g, ch.in_room) == Sector.WATER
        and ch.carrier() is None
        and ch.race is not Race.KANASSAN
        and ch.current_stamina() >= ch.carried_weight()
    ):
        act(g, "@bYou swim in place.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@C$n@b swims in place.@n", True, ch, None, None, act_target(act_to.room))
        ch.lose_stamina(ch.carried_weight(), 0)
        act(g, "@RYou are drowning!@n", True, ch, None, None, act_target(act_to.actor))
        act(
            g,
            "@C$n@b gulps water as $e struggles to stay above the water line.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        if ch.current_power_level() - ch.effective_maximum_power_level() // 3 <= 0:
            act(g, "@rYou drown!@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@R$n@r drowns!@n", True, ch, None, None, act_target(act_to.room))
            die(ch, None)
            ch.lose_health_percent(1, 1)
        else:
            ch.lose_health_percent(0.33, 0)


def _check_swim(g: GameWorld, ch: Character) -> bool:
    """Whether ch can swim on (or fly through space), paying for it either way."""
    if has_flag(room_of(g, ch.in_room), RoomFlag.SPACE):
        space_cost = ch.maximum_ki() // 1000 + ch.carried_weight() // 2
        can = ch.current_ki() >= space_cost
        ch.lose_ki(space_cost, 0)
        if not can:
            ch.send("You do not have enough ki to fly through space. You are drifting helplessly.\r\n")
        return can
    swim_cost = ch.carried_weight() - 1
    can = ch.current_stamina() >= swim_cost
    ch.lose_stamina(swim_cost, 0)
    if not can:
        ch.send("You are too tired to swim!\r\n")
    return can


def _fly_to_space(g: GameWorld, ch: Character, space: room_vnum) -> None:
    """Takes off from the planet into the space room."""
    ch.reveal_hiding(0)
    ch.altitude = 2
    set_flag(ch, AffFlag.FLYING, True)
    if not ch.gets_past_blockers():
        return
    ch.altitude = 0
    set_flag(ch, AffFlag.FLYING, False)
    zone = find_zone_by_thing(g, ch.in_room)
    if zone is not None:
        fly_zone(g, zone, "can be seen blasting off into space!@n\r\n", ch)
    send_to_sense(g, 1, "leaving the planet", ch)
    send_to_scouter(g, "A powerlevel signal has left the planet", ch, 0, 2)
    _tell_both(
        g,
        ch,
        "@CYou blast off from the ground and rocket through the air. Your speed increases until you manage to reach the brink of space!@n",
        "@C$n blasts off from the ground and rockets through the air. You quickly lose sight of $m as $e continues upward!@n",
    )
    ch.leave()
    char_to_room(g, ch, space)
    act(
        g,
        "@C$n blasts up from the atmosphere below and then comes to a stop.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    ch.send("@mOOC: Use the command 'land' to return to the planet from here.@n\r\n")
    if ch.race is not Race.ANDROID:
        ch.lose_ki(ch.maximum_ki() // 10, 0)
    ch.wait = PULSE_3SEC


# By the planet's flag, the space above it, and the one room it can be left from if there is one
_LAUNCHES: tuple[tuple[RoomFlag, room_vnum, room_vnum | None], ...] = (
    (RoomFlag.EARTH, room_vnum(50), None),
    (RoomFlag.CERRIA, room_vnum(198), None),
    (RoomFlag.VEGETA, room_vnum(53), None),
    (RoomFlag.KANASSA, room_vnum(58), room_vnum(14904)),
    (RoomFlag.FRIGID, room_vnum(51), None),
    (RoomFlag.KONACK, room_vnum(52), None),
    (RoomFlag.NAMEK, room_vnum(54), None),
    (RoomFlag.AETHER, room_vnum(55), None),
    (RoomFlag.YARDRAT, room_vnum(56), None),
    (RoomFlag.ARLIA, room_vnum(59), None),
)


def _fly_space(g: GameWorld, ch: Character) -> None:
    if not ch.is_outside():
        ch.send("You are not outside!")
        return
    if ch.current_ki() < ch.maximum_ki() // 10 and ch.race is not Race.ANDROID:
        ch.send("You do not have the ki to fly to space.")
        return
    if ch.fighting is not None:
        ch.send("You are too busy fighting!")
        return
    here = ch.in_room
    launch = next((row for row in _LAUNCHES if has_flag(room_of(g, here), row[0])), None)
    if launch is not None:
        _, space, only_from = launch
        if only_from is not None and here != only_from:
            ch.send("You can only fly off the planet from the launchpad of Aquis.\r\n")
        else:
            _fly_to_space(g, ch, space)
        return
    if room_planet_zenith(g, here):
        _fly_to_space(g, ch, room_vnum(57))
        return
    ch.send("You are not on a planet.\r\n")


def _take_off(g: GameWorld, ch: Character, altitude: int, to_char: str, to_room: str) -> None:
    """Taking off, to this altitude."""
    if ch.current_ki() < ch.maximum_ki() // 100 and ch.race is not Race.ANDROID:
        ch.send("You do not have the ki to fly.")
        return
    ch.reveal_hiding(0)
    _tell_both(g, ch, to_char, to_room)
    seat = ch.sits
    if seat is not None:
        seat.sitting = None
        ch.sits = None
    if ch.position < Position.STANDING:
        ch.position = Position.STANDING
    set_flag(ch, AffFlag.FLYING, True)
    ch.altitude = altitude
    ch.lose_ki(ch.maximum_ki() // 100, 0)


def _stop_flying(ch: Character) -> None:
    set_flag(ch, AffFlag.FLYING, False)
    ch.altitude = 0


class CmdFly(Command):
    names = ("fly",)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.absorbing is not None or ch.absorbby is not None or ch.grappling is not None or ch.grappled is not None:
            ch.send("You can't fly, you are struggling with someone right now!")
            return
        if not ch.is_npc() and has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return
        if not ch.is_npc() and has_flag(ch, PlayerFlag.PILOTING):
            ch.send("You are busy piloting a ship!\r\n")
            return
        if not ch.is_npc() and ch.skill(Skill.FOCUS) < 30 and ch.race is not Race.ANDROID:
            ch.send("You do not have enough focus to hold yourself aloft.\r\n")
            ch.send("@wOOC@D: @WYou need the skill Focus at @m30@W.@n\r\n")
            return

        if not arg:
            sect = room_sect(g, ch.in_room)
            if has_flag(ch, AffFlag.FLYING) and sect == Sector.FLYING:
                _tell_both(
                    g, ch, "@WYou begin to plummet to the ground!@n", "@W$n starts to pummet to the ground below!@n"
                )
                _stop_flying(ch)
                _handle_fall(g, ch)
                return
            if has_flag(ch, AffFlag.FLYING):
                if sect == Sector.SPACE:
                    _tell_both(
                        g, ch, "@WYou let yourself drift aimlessly through space.@n", "@W$n starts to drift slowly.!@n"
                    )
                else:
                    _tell_both(
                        g, ch, "@WYou slowly settle down to the ground.@n", "@W$n slowly settles down to the ground.@n"
                    )
                _stop_flying(ch)
                return
            _take_off(g, ch, 1, "@WYou slowly take off into the sky.@n", "@W$n slowly takes off into the sky.@n")
            return
        # quirk: any other word does nothing
        if str_eq_nocase("high", arg):
            _take_off(g, ch, 2, "@WYou rocket high into the sky.@n", "@W$n rockets high into the sky.@n")
        elif str_eq_nocase("space", arg):
            _fly_space(g, ch)


def _leave_seat(g: GameWorld, ch: Character, but_chairs: bool) -> None:
    """ch getting up, taking along what they sat on if it can be carried (and isn't a chair, if `but_chairs`)."""
    seat = ch.sits
    if seat is None:
        return
    if (
        has_flag(seat, WearFlag.TAKE)
        and not (but_chairs and seat.type_flag == ItemType.CHAIR)
        and ch.carry_weight + seat.weight <= ch.maximum_carry_weight()
    ):
        seat.leave()
        ch.inventory.add(seat)
        act_triple(g, act_msgs("You pick up $p.", "", "$n picks up $p.", True), ch, seat, None)
    seat.sitting = None
    ch.sits = None


def _seat_named(g: GameWorld, ch: Character, arg: str, chairs_too: bool, not_that: str) -> Object | None:
    """The seat named to sit, rest or sleep on, or None having said why not: a bed, or a chair too if allowed."""
    if ch.sits is not None:
        ch.send("You are already on something!\r\n")
        return None
    seat = get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, ch.in_room) or id_list())
    if seat is None:
        ch.send("That isn't here.\r\n")
        return None
    if obj_get_vnum(g, seat) == obj_vnum(65):
        ch.send("You can't get on that!\r\n")
        return None
    if seat.sitting is not None:
        ch.send("Someone is already on that one!\r\n")
        return None
    if seat.type_flag != ItemType.BED and not (chairs_too and seat.type_flag == ItemType.CHAIR):
        ch.send(not_that)
        return None
    if seat.size.id + 1 < get_size(ch).id:
        ch.send("You are too large for it!\r\n")
        return None
    return seat


def _sit_on(ch: Character, seat: Object, position: Position) -> None:
    ch.position = position
    ch.sits = seat
    seat.sitting = ch


def _can_settle(g: GameWorld, ch: Character) -> bool:
    """What sit, rest and sleep check first: whether ch can, letting go of whomever they drag and settling if
    flying."""
    if ch.drag is not None:
        _stop_dragging(g, ch)
    if ch.carried_character() is not None:
        return False
    if has_flag(ch, AffFlag.FLYING):
        CmdFly.run(ch)
    return True


def _fury_subsides(g: GameWorld, ch: Character) -> None:
    if not has_flag(ch, PlayerFlag.FURY):
        return
    ch.send("Your fury subsides for now. Next time try to take advantage of it before you calm down.\r\n")
    set_flag(ch, PlayerFlag.FURY, False)


class CmdStand(Command):
    names = (Name("stand", "st"),)
    priority = 10
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if has_flag(ch, AffFlag.KNOCKED):
            ch.send("You are knocked out cold for right now!\r\n")
            return
        if not ch.is_npc() and ch.limb(Limb.RIGHT_LEG) <= 0 and ch.limb(Limb.LEFT_LEG) <= 0:
            ch.send("With what legs will you be standing up on?\r\n")
            return
        if has_flag(ch, PlayerFlag.PILOTING):
            ch.send("You are busy piloting a ship!\r\n")
            return
        match ch.position:
            case Position.STANDING:
                ch.send("You are already standing.\r\n")
            case Position.SITTING:
                ch.reveal_hiding(0)
                ch.send("You stand up.\r\n")
                act(g, "$n clambers to $s feet.", True, ch, None, None, act_target(act_to.room))
                _leave_seat(g, ch, True)
                # May be sitting for some reason and may still be fighting.
                ch.position = Position.FIGHTING if ch.fighting is not None else Position.STANDING
            case Position.RESTING:
                ch.send("You stop resting, and stand up.\r\n")
                act(g, "$n stops resting, and clambers to $s feet.", True, ch, None, None, act_target(act_to.room))
                _leave_seat(g, ch, False)  # quirk: a chair rested on is picked up, one sat on isn't
                ch.position = Position.STANDING
            case Position.SLEEPING:
                ch.send("You have to wake up first!\r\n")
            case _:
                ch.send("You stop floating around, and put your feet on the ground.\r\n")
                act(
                    g,
                    "$n stops floating around, and puts $s feet on the ground.",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
                ch.position = Position.STANDING


class CmdSit(Command):
    names = ("sit",)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if has_flag(ch, PlayerFlag.PILOTING):
            ch.send("You are busy piloting a ship!\r\n")
            return
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return
        if not _can_settle(g, ch):
            ch.send("You are busy carrying someone!\r\n")
            return

        chair: Object | None = None
        if arg:
            chair = _seat_named(g, ch, arg, True, "You can't sit on that!\r\n")
            if chair is None:
                return
        match ch.position:
            case Position.STANDING:
                ch.reveal_hiding(0)
                if chair is not None:
                    act_triple(g, act_msgs("You sit down on $p.", "", "$n sits down on $p."), ch, chair, None)
                    _sit_on(ch, chair, Position.SITTING)
                else:
                    ch.send("You sit down.\r\n")
                    act(g, "$n sits down.", False, ch, None, None, act_target(act_to.room))
                    ch.position = Position.SITTING
            case Position.SITTING:
                ch.send("You should stand up first.\r\n" if chair is not None else "You're sitting already.\r\n")
            case Position.RESTING:
                if chair is not None:
                    ch.send("You should stand up first.\r\n")
                    return
                ch.send("You stop resting, and sit up.\r\n")
                act(g, "$n stops resting.", True, ch, None, None, act_target(act_to.room))
                ch.position = Position.SITTING
            case Position.SLEEPING:
                ch.send("You have to wake up first.\r\n")
            case Position.FIGHTING:
                ch.send("Sit down while fighting? Are you MAD?\r\n")
            case _:
                ch.send("You stop floating around, and sit down.\r\n")
                act(g, "$n stops floating around, and sits down.", True, ch, None, None, act_target(act_to.room))
                ch.position = Position.SITTING


class CmdRest(Command):
    names = (Name("rest", "re"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if has_flag(ch, PlayerFlag.PILOTING):
            ch.send("You are busy piloting a ship!\r\n")
            return
        if room_sect(g, ch.in_room) == Sector.WATER:
            ch.send("You can't rest here!\r\n")
            return
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return
        if has_flag(ch, AffFlag.SANCTUARY):
            if ch.skill(Skill.BARRIER):
                ch.send("You have a barrier around you and can't rest.\r\n")
                return
            ch.barrier = 0
            set_flag(ch, AffFlag.SANCTUARY, False)
        if ch.fighting is not None:
            ch.send("You are a bit busy at the moment!\r\n")
            return
        if ch.kaioken > 0:
            ch.send("You are utilizing kaioken and can't rest!\r\n")
            return
        if not _can_settle(g, ch):
            ch.send("You are carrying someone!\r\n")
            return

        bed: Object | None = None
        if not arg:
            seat = ch.sits
            if seat is not None and seat.type_flag != ItemType.BED:
                ch.send("You can't lay on that!\r\n")
                return
        else:
            bed = _seat_named(g, ch, arg, False, "You can't lay on that!\r\n")
            if bed is None:
                return
        match ch.position:
            case Position.STANDING:
                ch.reveal_hiding(0)
                if bed is not None:
                    _tell_both(g, ch, "You lay down and rest on $p.", "$n lays down and rests on $p.", bed)
                    _sit_on(ch, bed, Position.RESTING)
                else:
                    ch.send("You lay down and rest your tired bones.\r\n")
                    act(g, "$n lays down and rests.", True, ch, None, None, act_target(act_to.room))
                    ch.position = Position.RESTING
            case Position.SITTING:
                if bed is not None:
                    ch.send("You should get up first.\r\n")
                    return
                ch.send("You rest your tired bones.\r\n")
                act(g, "$n rests.", True, ch, None, None, act_target(act_to.room))
                ch.position = Position.RESTING
            case Position.RESTING:
                ch.send("You are already resting.\r\n")
            case Position.SLEEPING:
                ch.send("You have to wake up first.\r\n")
            case Position.FIGHTING:
                ch.send("Rest while fighting?  Are you MAD?\r\n")
            case _:
                ch.send("You stop floating around, and stop to rest your tired bones.\r\n")
                act(g, "$n stops floating around, and rests.", False, ch, None, None, act_target(act_to.room))
                ch.position = Position.RESTING


class CmdSleep(Command):
    names = (Name("sleep", "sl"),)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.is_npc() and has_flag(ch, PrefFlag.ARENAWATCH):
            set_flag(ch, PrefFlag.ARENAWATCH, False)
            ch.arenawatch = -1
            ch.send("You stop watching the arena action.\r\n")
        if ch.has_bonus(BonusTrait.INSOMNIAC):
            ch.send("You don't feel the least bit tired.\r\n")
            return
        if room_sect(g, ch.in_room) == Sector.WATER:
            ch.send("You can't rest here!\r\n")
            return
        if has_flag(ch, PlayerFlag.PILOTING):
            ch.send("You are busy piloting a ship!\r\n")
            return
        if ch.fighting is not None:
            ch.send("You are a bit busy at the moment!\r\n")
            return
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return
        if has_flag(ch, PlayerFlag.POWERUP):
            ch.send("You are busy powering up!\r\n")
            return
        if has_flag(ch, AffFlag.SANCTUARY):
            if ch.skill(Skill.BARRIER) > 0:
                ch.send("You have a barrier around you and can't sleep.\r\n")
                return
            ch.barrier = 0
            set_flag(ch, AffFlag.SANCTUARY, False)
        if ch.kaioken > 0:
            ch.send("You are utilizing kaioken and can't sleep!\r\n")
            return
        if ch.sleeptime > 0:
            ch.send("You aren't sleepy enough.\r\n")
            return
        if not _can_settle(g, ch):
            ch.send("You are carrying someone!\r\n")
            return

        bed: Object | None = None
        if not arg:
            seat = ch.sits
            if seat is not None and seat.type_flag != ItemType.BED:
                ch.send("You can't sleep on {}.\r\n", seat.short_description)
                return
        else:
            bed = _seat_named(g, ch, arg, False, "You can't sleep on that!\r\n")
            if bed is None:
                return
        pos = ch.position
        if pos in (Position.SITTING, Position.RESTING) and bed is not None:
            ch.send("You need to get up first!\r\n")
        elif pos in (Position.SITTING, Position.RESTING, Position.STANDING):
            ch.reveal_hiding(0)
            if bed is not None:
                act_triple(
                    g, act_msgs("You lay down on $p and sleep.", "", "$n lays down on $p and sleeps."), ch, bed, None
                )
                _fury_subsides(g, ch)
                _sit_on(ch, bed, Position.SLEEPING)
            else:
                ch.send("You go to sleep.\r\n")
                act(g, "$n lies down and falls asleep.", True, ch, None, None, act_target(act_to.room))
                ch.position = Position.SLEEPING
                _fury_subsides(g, ch)
        elif pos == Position.SLEEPING:
            ch.send("You are already sound asleep.\r\n")
        elif pos == Position.FIGHTING:
            ch.send("Sleep while fighting?  Are you MAD?\r\n")
        else:
            ch.send("You stop floating around, and lie down to sleep.\r\n")
            act(g, "$n stops floating around, and lie down to sleep.", True, ch, None, None, act_target(act_to.room))
            ch.position = Position.SLEEPING


def _woken_and_let_go(g: GameWorld, vict: Character) -> None:
    """Someone woken is let go of by whoever drags or carries them."""
    dragger = vict.dragged
    if dragger is not None:
        act(g, "@WYou stop dragging @C$N@W!@n", True, dragger, None, vict, act_target(act_to.actor))
        act(g, "@C$n@W stops dragging @c$N@W!@n", True, dragger, None, vict, act_target(act_to.room))
        dragger.drag = None
        vict.dragged = None
    carrier = vict.carrier()
    if carrier is not None:
        _put_down(g, carrier)


def _wake_someone(g: GameWorld, ch: Character, vict: Character) -> None:
    if vict.is_awake():
        act(g, "$E is already awake.", False, ch, None, vict, act_target(act_to.actor))
    elif has_flag(vict, AffFlag.SLEEP):
        act(g, "You can't wake $M up!", False, ch, None, vict, act_target(act_to.actor))
    elif vict.position < Position.SLEEPING:
        act(g, "$E's in pretty bad shape!", False, ch, None, vict, act_target(act_to.actor))
    elif has_flag(vict, AffFlag.KNOCKED):
        ch.send("They are knocked out cold for right now!\r\n")
    elif ch.has_bonus(BonusTrait.LATE):  # quirk: it's the waker's lateness, not theirs
        ch.send("They say 'Yeah yeah...' and then roll back over.\r\n")
    else:
        act(g, "You wake $M up.", False, ch, None, vict, act_target(act_to.actor))
        act(g, "You are awakened by $n.", False, ch, None, vict, act_target(act_to.vict, even_asleep=True))
        vict.position = Position.SITTING
        _woken_and_let_go(g, vict)


class CmdWake(Command):
    names = (Name("wake", "wa"),)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if has_flag(ch, AffFlag.KNOCKED):
            ch.send("You are knocked out cold for right now!\r\n")
            return
        if ch.has_bonus(BonusTrait.LATE) and ch.position == Position.SLEEPING:
            ch.send("Nah you're enjoying sleeping too much.\r\n")
            return
        if arg:
            if ch.position == Position.SLEEPING:
                ch.send("Maybe you should wake yourself up first.\r\n")
                return
            vict = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)
            if vict is None:
                ch.send(g.config_info.play.NOPERSON)
                return
            if vict is not ch:
                _wake_someone(g, ch, vict)
                return
        if has_flag(ch, AffFlag.SLEEP):
            ch.send("You can't wake up!\r\n")
            return
        if ch.position > Position.SLEEPING:
            ch.send("You are already awake...\r\n")
            return
        ch.send("You awaken, and sit up.\r\n")
        act(g, "$n awakens.", True, ch, None, None, act_target(act_to.room))
        dragger = ch.dragged
        if dragger is not None:
            act_triple(
                g,
                act_msgs(
                    "@WYou stop dragging @C$N@W!@n",
                    "@C$n@W stops dragging you!@n",
                    "@C$n@W stops dragging @c$N@W!@n",
                    True,
                ),
                dragger,
                None,
                ch,
            )
            dragger.drag = None
            ch.dragged = None
        carrier = ch.carrier()
        if carrier is not None:
            _put_down(g, carrier)
        ch.position = Position.SITTING


class CmdFollow(Command):
    names = (Name("follow", "fol"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        buf, _ = take_arg(argument)

        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return
        if not buf:
            ch.send("Whom do you wish to follow?\r\n")
            return
        leader = get_char_vis(g, ch, search_target(buf), FindFlag.CHAR_ROOM)
        if leader is None:
            ch.send(g.config_info.play.NOPERSON)
            return
        master = ch.master
        if master is leader:
            act(g, "You are already following $M.", False, ch, None, leader, act_target(act_to.actor))
            return
        if has_flag(ch, AffFlag.CHARM) and master is not None:
            act(g, "But you only feel like following $N!", False, ch, None, master, act_target(act_to.actor))
            return
        if leader is ch:
            if master is None:
                ch.send("You are already following yourself.\r\n")
            else:
                ch.stop_following()
            return
        if ch.would_follow_in_circle(leader):
            ch.send("Sorry, but following in loops is not allowed.\r\n")
            return
        if master is not None:
            ch.stop_following()
        set_flag(ch, AffFlag.GROUP, False)
        ch.reveal_hiding(0)
        ch.follow(leader)
