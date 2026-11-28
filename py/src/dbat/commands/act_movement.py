"""Movement, as libs/dbat/src/commands/act.movement.cpp (CircleMUD): walking and its checks, doors, entering and
leaving, flying and landing, carrying, and sitting, resting, sleeping, waking and following.

What fighting does on the way (dying, being pursued, a mob dragged waking to fight, fleeing) raises until fighting is
ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import Enum, auto

import dbat.consts as c
from dbat.commands.act_item import find_eq_pos
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.command import acmd, ported
from dbat.commands.command_interpreter import special
from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    ADMLVL_GOD,
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    BONUS_INSOMNIAC,
    BONUS_LATE,
    DOWN,
    DRUNK,
    ITEM_BED,
    ITEM_CHAIR,
    ITEM_CONTAINER,
    ITEM_HATCH,
    ITEM_PORTAL,
    ITEM_VEHICLE,
    ITEM_WINDOW,
    NUM_OF_DIRS,
    NUM_WEARS,
    POS_FIGHTING,
    POS_RESTING,
    POS_SITTING,
    POS_SLEEPING,
    POS_STANDING,
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    PULSE_5SEC,
    PULSE_6SEC,
    SCMD_CLOSE,
    SCMD_LOCK,
    SCMD_OPEN,
    SCMD_PICK,
    SCMD_UNLOCK,
    SECT_FLYING,
    SECT_SPACE,
    SECT_WATER_NOSWIM,
    SKILL_ABSORB,
    SKILL_BARRIER,
    SKILL_CONCENTRATION,
    SKILL_FOCUS,
    SKILL_HIDE,
    SKILL_MOVE_SILENTLY,
    SKILL_OPEN_LOCK,
    UP,
    VAL_DOOR_DCLOCK,
    VAL_HATCH_DEST,
    VAL_KEY_KEYCODE,
    VAL_PORTAL_DEST,
    abbr_dirs,
    act_to,
    admin_flag,
    aff_flag,
    container_flag,
    dirs,
    exit_flag,
    extra_flag,
    find_flag,
    player_flag,
    pref_flag,
    rev_dir,
    room_flag,
    wear_flag,
    zone_flag,
)
from dbat.db.house import House_can_enter
from dbat.dg.dg_triggers import (
    door_mtrigger,
    door_wtrigger,
    enter_wtrigger,
    entry_memory_mtrigger,
    entry_mtrigger,
    greet_memory_mtrigger,
    greet_mtrigger,
    leave_mtrigger,
    leave_otrigger,
    leave_wtrigger,
)
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_admlevel,
    char_get_aff_abils_dex,
    char_get_alignment,
    char_get_bonuses,
    char_get_carry_weight,
    char_get_charge,
    char_get_conditions,
    char_get_desc,
    char_get_drag,
    char_get_dragged,
    char_get_equipment,
    char_get_fighting,
    char_get_grappled,
    char_get_grappling,
    char_get_inventory,
    char_get_kaioken,
    char_get_limb_condition,
    char_get_listenroom,
    char_get_master,
    char_get_position,
    char_get_rdisplay,
    char_get_sits,
    char_get_skill_slots,
    char_get_sleeptime,
    char_set_absorbby,
    char_set_absorbing,
    char_set_altitude,
    char_set_arenawatch,
    char_set_barrier,
    char_set_drag,
    char_set_dragged,
    char_set_grap,
    char_set_grappled,
    char_set_grappling,
    char_set_limb_condition,
    char_set_listenroom,
    char_set_load_room,
    char_set_position,
    char_set_rdisplay,
    char_set_sits,
    char_set_wait,
    exit_keyword,
    obj_get_action_description,
    obj_get_cost,
    obj_get_in_room,
    obj_get_kicharge,
    obj_get_short_description,
    obj_get_sitting,
    obj_get_size,
    obj_get_type_flag,
    obj_get_user,
    obj_get_value,
    obj_get_weight,
    obj_set_sitting,
    obj_set_value,
    zone_get_max_level,
    zone_get_min_level,
)
from dbat.entities.accessors import room_get_zone as room_zone_of
from dbat.entities.character_utils import (
    add_follower,
    block_calc,
    char_adm_flagged,
    char_aff_flagged,
    char_aff_set,
    char_can_see_obj,
    char_get_carried_by,
    char_get_carrying,
    char_get_equipment_array,
    char_get_exit,
    char_get_level,
    char_get_name,
    char_get_pc_weight,
    char_get_skill,
    char_is_android,
    char_is_awake,
    char_is_bardock,
    char_is_demon,
    char_is_humanoid,
    char_is_icer,
    char_is_kanassan,
    char_is_majin,
    char_is_npc,
    char_is_outside,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_prf_set,
    char_set_carried_by,
    char_set_carrying,
    char_set_skills_base,
    circle_follow,
    decCurHealth,
    decCurHealthPercent,
    decCurKI,
    decCurST,
    getCurCarriedWeight,
    getCurKI,
    getCurPL,
    getCurST,
    getEffMaxPL,
    getMaxCarryWeight,
    getMaxKI,
    getMaxPL,
    getMaxST,
    improve_skill,
    reveal_hiding,
    room_planet_zenith,
    send_to_char,
    sense_location,
    stop_follower,
)
from dbat.entities.extract import extract_char
from dbat.entities.iterate import char_followers, char_inventory, room_contents, room_people
from dbat.entities.object_utils import (
    obj_aff_flagged,
    obj_container_flags,
    obj_extra_flagged,
    obj_val_flagged,
    obj_wear_flagged,
)
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import (
    char_from_room,
    char_to_room,
    find_vehicle_by_vnum,
    obj_from_room,
    obj_set_container_flags,
    obj_to_char,
    obj_to_room,
)
from dbat.entities.room_utils import (
    num_pc_in_room,
    room_contents_slot,
    room_exit_flagged,
    room_flagged,
    room_get_dir_option,
    room_get_geffect,
    room_get_gravity,
    room_get_zone,
    room_of,
    room_sect,
    room_sunken,
)
from dbat.entities.zone_utils import zone_flagged
from dbat.flag_set import flag_family
from dbat.name_table import name_table
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_room
from dbat.olc.genolc import can_edit_zone
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.oasis_copy import buildwalk
from dbat.structs import (
    GameWorld,
    char_data,
    flag_set,
    id_list,
    obj_data,
    obj_vnum,
    room_direction_data,
    room_vnum,
)
from dbat.systems.broadcast import fly_zone, send_to_scouter, send_to_sense
from dbat.systems.fight import death_cry, group_bonus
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
from dbat.util.cint import cdiv, int32, nn
from dbat.util.ctype import upper
from dbat.util.formatting import str_format
from dbat.util.log import log_death_trap, mud_log
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import AN, add_commas, fname, search_block, str_eq_nocase, until_nul
from dbat.vnum import opt_gt, vnum_or_none

__all__ = [
    "carry_drop",
    "do_carry",
    "do_enter",
    "do_fly",
    "do_follow",
    "do_gen_door",
    "do_land",
    "do_leave",
    "do_move",
    "do_rest",
    "do_simple_move",
    "do_sit",
    "do_sleep",
    "do_stand",
    "do_wake",
    "handle_teleport",
    "has_o2",
    "perform_move",
]


def _die(g: GameWorld, ch: char_data) -> None:
    raise NotImplementedError("dying (die()): P5h")


def _set_fighting(g: GameWorld, ch: char_data, vict: char_data) -> None:
    raise NotImplementedError("the game's set_fighting(): P5h")


def _roll_pursue(g: GameWorld, ch: char_data, vict: char_data) -> None:
    raise NotImplementedError("pursuing one who flees (roll_pursue()): P5h")


def _tell_both(g: GameWorld, ch: char_data, to_char: str, to_room: str, obj: obj_data | None = None) -> None:
    """A message to ch and one to the rest of the room."""
    act_triple(g, act_msgs(to_char, "", to_room, True), ch, obj, None)


def _last_of(things: Iterable[obj_data], pick: Callable[[obj_data], bool]) -> obj_data | None:
    """The last of things that pick chooses."""
    found = None
    for obj in things:
        if pick(obj):
            found = obj
    return found


def _stop_dragging(g: GameWorld, ch: char_data) -> None:
    """ch lets go of whomever they drag."""
    drag = char_get_drag(g, ch)
    act(g, "@WYou stop dragging @C$N@W!@n", True, ch, None, drag, act_target(act_to.actor))
    act(g, "@C$n@W stops dragging @c$N@W!@n", True, ch, None, drag, act_target(act_to.room))
    char_set_dragged(nn(drag), None)
    char_set_drag(ch, None)


def _put_down(g: GameWorld, carrier: char_data) -> None:
    """carrier puts down whomever they carry, gently if good."""
    carry_drop(g, carrier, 0 if char_get_alignment(carrier) > 50 else 1)


def _feels_moved(g: GameWorld, body: char_data) -> bool:
    """Whether a body dragged or carried along feels it; quirk: the roll can't fail, but it's made."""
    return (
        not char_aff_flagged(body, aff_flag.knocked)
        and not char_aff_flagged(body, aff_flag.sleep)
        and bool(rand_number(g, 1, 3))
    )


def _bring(g: GameWorld, ch: char_data, held: char_data) -> None:
    """ch, arrived, brings along someone held so, with their seat if they're on one."""
    char_from_room(g, held)
    char_to_room(g, held, ch.in_room)
    seat = char_get_sits(g, held)
    if seat is not None:
        obj_from_room(g, seat)
        obj_to_room(g, seat, ch.in_room)


def handle_teleport(g: GameWorld, ch: char_data, tar: char_data | None, location: room_vnum) -> None:
    """This handles teleporting players with instant transmission or skills like it."""
    if location == room_vnum(0) and tar is None:
        mud_log("ERROR: handle_teleport called without a destination.")
        return
    char_from_room(g, ch)
    char_to_room(g, ch, location if location != room_vnum(0) else nn(tar).in_room)

    act(g, "@w$n@w appears in an instant out of nowhere!@n", True, ch, None, None, act_target(act_to.room))

    # Players held come along; mobs are let go of
    def follows(held: char_data, how: str) -> None:
        char_from_room(g, held)
        char_to_room(g, held, ch.in_room)
        act(g, how, True, held, None, ch, act_target(act_to.notvict))

    drag = char_get_drag(g, ch)
    if drag is not None and not char_is_npc(drag):
        follows(drag, "@w$n@w appears in an instant out of nowhere being dragged by $N!@n")
    grappling = char_get_grappling(g, ch)
    if grappling is not None and not char_is_npc(grappling):
        follows(grappling, "@w$n@w appears in an instant out of nowhere being grappled by $N!@n")
    carrying = char_get_carrying(g, ch)
    if carrying is not None:
        follows(carrying, "@w$n@w appears in an instant out of nowhere being carried by $N!@n")
    grappled = char_get_grappled(g, ch)
    if grappled is not None and not char_is_npc(grappled):
        follows(grappled, "@w$n@w appears in an instant out of nowhere being grappled by $N!@n")
    drag = char_get_drag(g, ch)
    if drag is not None and char_is_npc(drag):
        _stop_dragging(g, ch)
    grappling = char_get_grappling(g, ch)
    if grappling is not None and char_is_npc(grappling):
        char_set_grap(grappling, -1)
        char_set_grappled(grappling, None)
        char_set_grappling(ch, None)
        char_set_grap(ch, -1)
    grappled = char_get_grappled(g, ch)
    if grappled is not None and char_is_npc(grappled):
        char_set_grap(grappled, -1)
        char_set_grappling(grappled, None)
        char_set_grappled(ch, None)
        char_set_grap(ch, -1)


@ported("do_carry")
def do_carry(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Let's carry someone! Why not? - Iovan"""
    if char_is_npc(ch):
        return
    if char_get_drag(g, ch) is not None:
        send_to_char(g, ch, "You are busy dragging someone at the moment.\r\n")
        return
    if char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "You are busy piloting a ship!\r\n")
        return
    if char_get_carrying(g, ch) is not None:  # Already carrying someone. Put them down. Simple and clean.
        _put_down(g, ch)
        return

    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "You want to carry who?\r\n")
        return
    vict = find_char(g, ch, search_target(arg), find_flag.char_room, "That person isn't here.\r\n")
    if reject(vict, g, ch):
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "There's no point in carrying them.\r\n")
        return
    if char_get_carried_by(g, vict) is not None:
        send_to_char(g, ch, "Someone is already carrying them!\r\n")
        return
    if char_get_position(vict) > POS_SLEEPING:
        send_to_char(g, ch, "They are not unconcious.\r\n")
        return
    if char_get_pc_weight(g, vict) + char_get_carry_weight(vict) > getMaxCarryWeight(g, ch):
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
        char_set_wait(ch, PULSE_1SEC)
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
    chair = char_get_sits(g, vict)
    if chair is not None:
        obj_set_sitting(chair, None)
        char_set_sits(vict, None)
    char_set_carrying(g, ch, vict)
    char_set_carried_by(g, vict, ch)
    char_set_wait(ch, PULSE_1SEC)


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


def carry_drop(g: GameWorld, ch: char_data, type_: int) -> None:
    """Handles dropping someone you are carrying."""
    vict = char_get_carrying(g, ch)
    if 0 <= type_ < len(_CARRY_DROPS):
        act_triple(g, _CARRY_DROPS[type_], ch, None, vict)
    char_set_carrying(g, ch, None)
    char_set_carried_by(g, nn(vict), None)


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


def _land_location(g: GameWorld, ch: char_data, o: _orbit, arg: str) -> room_vnum:
    """Where ch lands from this orbit, for the place named."""
    place = next((room for name, room in o.places if str_eq_nocase(arg, name)), None)
    if place is not None:
        return room_vnum(place)
    send_to_char(g, ch, o.unknown)
    return o.otherwise


@ported("do_land")
def do_land(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    argument = skip_spaces(argument)
    o = _orbit_at(ch.in_room)

    if not argument:
        if o is None:
            send_to_char(g, ch, "You are not even in the lower atmosphere of a planet!\r\n")
            return
        send_to_char(g, ch, "Land where?\n")
        send_to_char(g, ch, o.shown)
        return
    if o is None:
        send_to_char(g, ch, "You are not above a planet!\r\n")
        return

    landing = _land_location(g, ch, o, argument)
    was_in = ch.in_room
    send_to_char(
        g,
        ch,
        "You descend through the upper atmosphere, and coming down through the clouds you land quickly on the ground below.\r\n",
    )
    # Where it will be, as sensed from there, told to those it leaves
    char_from_room(g, ch)
    char_to_room(g, ch, landing)
    where = sense_location(g, ch)
    char_from_room(g, ch)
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
    char_from_room(g, ch)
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


def _walk_cost(g: GameWorld, ch: char_data) -> int:
    """The stamina a step takes: more in heavy gravity, but nothing for beginners."""
    gravity = room_get_gravity(g, ch.in_room)
    if char_get_level(ch) <= 1:
        return 0
    if gravity > 10 or (gravity == 10 and not char_is_bardock(ch) and not char_is_npc(ch)):
        return int32((1 + gravity) * gravity)
    return 1


def _has_flight(g: GameWorld, ch: char_data) -> bool:
    """simple function to determine if char can fly"""
    if char_adm_flagged(ch, admin_flag.walkanywhere):
        return True
    if char_aff_flagged(ch, aff_flag.flying):
        if char_is_android(ch) or char_is_npc(ch):
            return True
        if getCurKI(g, ch) >= char_get_level(ch) + cdiv(getMaxKI(g, ch), char_get_level(ch) * 30):
            return True
        _tell_both(g, ch, "@WYou crash to the ground, too tired to fly anymore!@n", "@W$n@W crashes to the ground!@n")
        char_aff_set(ch, aff_flag.flying, False)
        _handle_fall(g, ch)
        return False
    # non-wearable flying items in inventory will do it
    return any(
        obj_aff_flagged(obj, aff_flag.flying) and find_eq_pos(g, ch, obj, "") < 0 for obj in char_inventory(g, ch)
    )


def has_o2(ch: char_data) -> bool:
    """simple function to determine if char can breathe non-o2"""
    if char_adm_flagged(ch, admin_flag.walkanywhere):
        return True
    if char_aff_flagged(ch, aff_flag.waterbreath):
        return True
    return char_is_kanassan(ch) or char_is_android(ch) or char_is_icer(ch) or char_is_majin(ch)


def do_simple_move(g: GameWorld, ch: char_data, dir_: int, need_specials_check: bool) -> bool:
    """ch moved one room that way, if every check allows. Assumes that there is no master and no followers, and that
    the direction exists."""
    was_in = ch.in_room

    # Check for special routines (North is 1 in command list, but 0 here). Note -- only check if following; this
    # avoids 'double spec-proc' bug
    if need_specials_check and special(g, ch, dir_ + 1, ""):
        return False

    # blocked by a leave trigger ? (and prevent teleport crashes)
    if not leave_mtrigger(g, ch, dir_) or ch.in_room != was_in:
        return False
    if not leave_wtrigger(g, nn(room_of(g, ch.in_room)), ch, dir_) or ch.in_room != was_in:
        return False
    if not leave_otrigger(g, room_of(g, ch.in_room), ch, dir_) or ch.in_room != was_in:
        return False
    # charmed?
    master = char_get_master(g, ch)
    if char_aff_flagged(ch, aff_flag.charm) and master is not None and ch.in_room == master.in_room:
        send_to_char(g, ch, "The thought of leaving your master makes you weep.\r\n")
        act(g, "$n bursts into tears.", False, ch, None, None, act_target(act_to.room))
        return False

    def to_room() -> room_vnum | None:
        return nn(char_get_exit(g, ch, dir_)).to_room

    willfall = False
    # if this room or the one we're going to needs flight, check for it
    if (room_sect(g, ch.in_room) == SECT_FLYING or room_sect(g, to_room()) == SECT_FLYING) and not _has_flight(g, ch):
        if dir_ != 4:
            willfall = True
        else:
            send_to_char(g, ch, "You need to fly to go there!\r\n")
            return False

    if (
        (room_sect(g, ch.in_room) == SECT_WATER_NOSWIM or room_sect(g, to_room()) == SECT_WATER_NOSWIM)
        and char_is_humanoid(ch)
        and not _has_flight(g, ch)
    ):
        if char_is_kanassan(ch) or char_is_icer(ch):
            _tell_both(g, ch, "@CYou swim swiftly.@n", "@c$n@C swims swiftly.@n")
        else:
            if not _check_swim(g, ch):
                return False
            _tell_both(g, ch, "@CYou swim through the cold water.@n", "@c$n@C swim through the cold water.@n")
            char_set_wait(ch, PULSE_1SEC)

    if room_flagged(g, ch.in_room, room_flag.space) and not char_is_android(ch) and not _check_swim(g, ch):
        return False

    if room_get_geffect(g, to_room()) == 6 and not char_is_humanoid(ch) and char_is_npc(ch):
        return False

    if char_is_npc(ch) and room_flagged(g, to_room(), room_flag.nomob) and char_get_master(g, ch) is None:
        return False

    if room_sunken(g, ch.in_room) or room_sunken(g, to_room()):
        # Breath is held with ki, longer in a group with the bonus for it
        breath = cdiv(getMaxKI(g, ch), 800 if group_bonus(g, ch, 2) == 10 else 200)
        if not has_o2(ch) and getCurKI(g, ch) < breath:
            if getCurPL(g, ch) >= cdiv(getEffMaxPL(g, ch), 20):
                send_to_char(g, ch, "@RYou struggle to breath!@n\r\n")
                decCurHealth(g, ch, cdiv(getMaxPL(g, ch), 20), 0)
            if getCurPL(g, ch) < cdiv(getEffMaxPL(g, ch), 20):
                send_to_char(g, ch, "@rYou drown!@n\r\n")
                _die(g, ch)
                return False
        elif not has_o2(ch):
            send_to_char(g, ch, "@CYou hold your breath!@n\r\n")
            decCurKI(g, ch, breath, 0)

    # move points needed is avg. move loss for src and destination sect type
    need_movement = _walk_cost(g, ch)
    # Stealth increases your move cost, less if you are good at it
    if char_aff_flagged(ch, aff_flag.hide):
        need_movement = int32(need_movement * (2 if roll_skill(g, ch, SKILL_HIDE) > 15 else 4))
    if char_aff_flagged(ch, aff_flag.sneak):
        need_movement = int32(int(need_movement * (1.2 if roll_skill(g, ch, SKILL_MOVE_SILENTLY) > 15 else 2)))

    flight_cost = 0
    if char_aff_flagged(ch, aff_flag.flying) and not char_is_android(ch):
        concentration = char_get_skill(ch, SKILL_CONCENTRATION)
        focus = char_get_skill(ch, SKILL_FOCUS)
        if not concentration and not focus:
            flight_cost = cdiv(getMaxKI(g, ch), 100)
        elif concentration and not focus:
            flight_cost = cdiv(getMaxKI(g, ch), concentration * 2)
        elif not concentration and focus:
            flight_cost = cdiv(getMaxKI(g, ch), focus * 3)
        else:
            flight_cost = cdiv(getMaxKI(g, ch), (concentration * 2) + (focus * 3))
        flight_cost = int32(flight_cost)

    if char_aff_flagged(ch, aff_flag.flying) and getCurKI(g, ch) < flight_cost and not char_is_android(ch):
        decCurKI(g, ch, flight_cost, 0)
        _tell_both(g, ch, "@WYou crash to the ground, too tired to fly anymore!@n", "@W$n@W crashes to the ground!@n")
        char_aff_set(ch, aff_flag.flying, False)
    elif char_aff_flagged(ch, aff_flag.flying) and not char_is_android(ch):
        decCurKI(g, ch, flight_cost, 0)

    if getCurST(g, ch) < need_movement and not char_aff_flagged(ch, aff_flag.flying) and not char_is_npc(ch):
        if need_specials_check and char_get_master(g, ch) is not None:
            send_to_char(g, ch, "You are too exhausted to follow.\r\n")
        else:
            send_to_char(g, ch, "You are too exhausted.\r\n")
        return False

    # Check if the character needs a skill check to go that way.
    ex = nn(char_get_exit(g, ch, dir_))
    if ex.dcskill != 0:
        if ex.dcmove > roll_skill(g, ch, ex.dcskill):
            send_to_char(g, ch, "Your skill in {} isn't enough to move that way!\r\n", g.spell_info[ex.dcskill].name)
            # A failed skill check still spends the movement points!
            if (
                not char_adm_flagged(ch, admin_flag.walkanywhere)
                and not char_is_npc(ch)
                and not char_aff_flagged(ch, aff_flag.flying)
            ):
                decCurST(g, ch, need_movement, 0)
            return False
        send_to_char(g, ch, "Your skill in {} aids in your movement.\r\n", g.spell_info[ex.dcskill].name)

    if room_flagged(g, ch.in_room, room_flag.atrium) and not House_can_enter(g, ch, to_room()):
        send_to_char(g, ch, "That's private property -- no trespassing!\r\n")
        return False
    if (
        room_flagged(g, to_room(), room_flag.tunnel)
        and num_pc_in_room(g, room_of(g, to_room())) >= g.config_info.play.tunnel_size
    ):
        if g.config_info.play.tunnel_size > 1:
            send_to_char(g, ch, "There isn't enough room for you to go there!\r\n")
        else:
            send_to_char(g, ch, "There isn't enough room there for more than one person!\r\n")
        return False
    # Mortals and low level gods cannot enter greater god rooms.
    if room_flagged(g, to_room(), room_flag.godroom) and char_get_admlevel(ch) < ADMLVL_GRGOD:
        send_to_char(g, ch, "You aren't godly enough to use that room!\r\n")
        return False

    # Zone flag checks
    zone = nn(room_zone_of(nn(room_of(g, to_room()))))

    if (
        not char_is_npc(ch)
        and char_get_admlevel(ch) < ADMLVL_IMMORT
        and char_get_level(ch) < zone_get_min_level(g, zone)
        and zone_get_min_level(g, zone) > 0
    ):
        send_to_char(g, ch, "Sorry, you are too low a level to enter this zone.\r\n")
        return False
    if (
        char_get_admlevel(ch) < ADMLVL_IMMORT
        and char_get_level(ch) > zone_get_max_level(g, zone)
        and zone_get_max_level(g, zone) > 0
    ):
        send_to_char(g, ch, "Sorry, you are too high a level to enter this zone.\r\n")
        return False
    if char_get_admlevel(ch) < ADMLVL_IMMORT and zone_flagged(g, zone, zone_flag.closed):
        send_to_char(g, ch, "This zone is currently closed to mortals.\r\n")
        return False
    if ADMLVL_IMMORT <= char_get_admlevel(ch) < ADMLVL_GRGOD and zone_flagged(g, zone, zone_flag.noimmort):
        send_to_char(g, ch, "This zone is closed to all.\r\n")
        return False
    # No low level immortal scouting
    if (
        ADMLVL_IMMORT <= char_get_admlevel(ch) < ADMLVL_GOD
        and not can_edit_zone(g, ch, zone)
        and zone_flagged(g, zone, zone_flag.quest)
    ):
        send_to_char(g, ch, "This is a Quest zone.\r\n")
        return False

    # Now we know we're allowed to go into the room.
    if (
        not char_adm_flagged(ch, admin_flag.walkanywhere)
        and not char_is_npc(ch)
        and not char_aff_flagged(ch, aff_flag.flying)
    ):
        decCurST(g, ch, need_movement, 0)

    if char_aff_flagged(ch, aff_flag.sneak) and not char_is_npc(ch):
        buf2 = str_format("$n sneaks {}.", dirs[dir_])
        if char_get_skill(ch, SKILL_MOVE_SILENTLY):
            improve_skill(g, ch, SKILL_MOVE_SILENTLY, 0)
        elif slot_count(ch) + 1 > char_get_skill_slots(ch):
            send_to_char(g, ch, "@RYour skill slots are full. You can not learn Move Silently.\r\n")
            char_aff_set(ch, aff_flag.sneak, False)
        else:
            send_to_char(g, ch, "@GYou learn the very basics of moving silently.@n\r\n")
            char_set_skills_base(ch, SKILL_MOVE_SILENTLY, rand_number(g, 5, 10))
            act(g, buf2, True, ch, None, None, act_target(act_to.room, sneak_resist=True))
            if char_get_aff_abils_dex(ch) < rand_number(g, 1, 30):
                char_set_wait(ch, PULSE_1SEC)

    if not char_aff_flagged(ch, aff_flag.sneak) and not char_aff_flagged(ch, aff_flag.flying):
        act(g, str_format("$n leaves {}.", dirs[dir_]), True, ch, None, None, act_target(act_to.room))
    if not char_aff_flagged(ch, aff_flag.sneak) and char_aff_flagged(ch, aff_flag.flying):
        act(g, str_format("$n flies {}.", dirs[dir_]), True, ch, None, None, act_target(act_to.room))

    was_in = ch.in_room
    if char_get_drag(g, ch) is not None:
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, char_get_drag(g, ch), act_target(act_to.room))
    if char_get_carrying(g, ch) is not None:
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, char_get_carrying(g, ch), act_target(act_to.room))
    char_aff_set(ch, aff_flag.pursuit, True)
    char_from_room(g, ch)
    char_to_room(g, ch, nn(room_get_dir_option(g, was_in, dir_)).to_room)
    if room_get_zone(g, ch.in_room) is not room_get_zone(g, was_in) and not char_is_npc(ch) and not char_is_android(ch):
        send_to_sense(g, 0, "You sense someone", ch)
        buf3 = str_format(
            "@D[@GBlip@D]@Y {}\r\n@RSomeone has entered your scouter detection range@n.", add_commas(getCurPL(g, ch))
        )
        send_to_scouter(g, buf3, ch, 0, 0)
    # move them first, then move them back if they aren't allowed to go.
    # see if an entry trigger disallows the move
    if not entry_mtrigger(g, ch) or not enter_wtrigger(g, nn(room_of(g, ch.in_room)), ch, dir_):
        char_from_room(g, ch)
        char_to_room(g, ch, was_in)
        char_aff_set(ch, aff_flag.pursuit, False)
        return False

    from_where = str_format(
        "{}{}",
        "" if dir_ in (UP, DOWN) else "the ",
        "below" if dir_ == UP else "above" if dir_ == DOWN else dirs[rev_dir[dir_]],
    )
    act(g, "$n arrives from $T.", True, ch, None, from_where, act_target(act_to.room, sneak_resist=True))
    fighting = char_get_fighting(g, ch)
    if fighting is not None:
        there = nn(room_get_dir_option(g, was_in, dir_)).to_room
        if (
            room_sect(g, there) != SECT_FLYING
            and room_sect(g, there) != SECT_WATER_NOSWIM
            and room_get_geffect(g, there) == 0
        ):
            _roll_pursue(g, fighting, ch)
        char_aff_set(ch, aff_flag.pursuit, False)
    drag = char_get_drag(g, ch)
    if drag is not None:
        act(g, "@wYou drag @C$N@w with you.@n", True, ch, None, drag, act_target(act_to.actor))
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, drag, act_target(act_to.room))
        _bring(g, ch, drag)
        if _feels_moved(g, drag):
            send_to_char(g, drag, "You feel your sleeping body being moved.\r\n")
            if char_is_npc(drag) and char_get_fighting(g, drag) is None:
                _set_fighting(g, drag, ch)
    carrying = char_get_carrying(g, ch)
    if carrying is not None:
        act(g, "@wYou carry @C$N@w with you.@n", True, ch, None, carrying, act_target(act_to.actor))
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, carrying, act_target(act_to.room))
        char_from_room(g, carrying)
        char_to_room(g, carrying, ch.in_room)
        if _feels_moved(g, carrying):
            send_to_char(g, carrying, "You feel your sleeping body being moved.\r\n")

    if char_get_desc(ch) is not None:
        look_at_room(g, ch.in_room, ch, 0)
        if (
            char_aff_flagged(ch, aff_flag.sneak)
            and not char_is_npc(ch)
            and char_get_skill(ch, SKILL_MOVE_SILENTLY)
            and char_get_skill(ch, SKILL_MOVE_SILENTLY) < rand_number(g, 1, 101)
        ):
            send_to_char(g, ch, "@wYou make a noise as you arrive and are no longer sneaking!@n\r\n")
            act(
                g,
                "@c$n@w makes a noise revealing $s sneaking!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room, sneak_resist=True),
            )
            reveal_hiding(g, ch, 0)
            char_aff_set(ch, aff_flag.sneak, False)

    if room_get_geffect(g, ch.in_room) == 6 or room_get_geffect(g, was_in) == 6:
        if not char_is_demon(ch) and not char_aff_flagged(ch, aff_flag.flying) and group_bonus(g, ch, 2) != 14:
            act(g, "@rYour legs are burned by the lava!@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@R$n@r's legs are burned by the lava!@n", True, ch, None, None, act_target(act_to.room))
            if char_is_npc(ch) and char_is_humanoid(ch) and rand_number(g, 1, 2) == 2:
                do_fly(g, ch, "", 0, 0)
            decCurHealth(g, ch, cdiv(getEffMaxPL(g, ch), 20), 0)
            if getCurPL(g, ch) <= 0:
                act(g, "@rYou have burned to death!@n", True, ch, None, None, act_target(act_to.actor))
                act(g, "@R$n@r has burned to death!@n", True, ch, None, None, act_target(act_to.room))
                _die(g, ch)
        drag = char_get_drag(g, ch)
        if drag is not None and not char_is_demon(drag):
            act(g, "@R$N@r gets burned!@n", True, ch, None, drag, act_target(act_to.actor))
            act(g, "@R$N@r gets burned!@n", True, ch, None, drag, act_target(act_to.room))
            decCurHealth(g, drag, cdiv(getEffMaxPL(g, drag), 20), 0)
            if getCurPL(g, drag) < 0:
                act(g, "@rYou have burned to death!@n", True, drag, None, None, act_target(act_to.actor))
                act(g, "@R$n@r has burned to death!@n", True, drag, None, None, act_target(act_to.room))
                _die(g, drag)

    if room_flagged(g, ch.in_room, room_flag.timed_dt) and not char_adm_flagged(ch, admin_flag.walkanywhere):
        timed_dt(g, None)

    if room_flagged(g, ch.in_room, room_flag.death) and not char_adm_flagged(ch, admin_flag.walkanywhere):
        log_death_trap(g, ch)
        death_cry(g, ch)
        extract_char(g, ch)
        return False

    entry_memory_mtrigger(g, ch)
    if not greet_mtrigger(g, ch, dir_):
        char_from_room(g, ch)
        char_to_room(g, ch, was_in)
        look_at_room(g, ch.in_room, ch, 0)
    else:
        greet_memory_mtrigger(g, ch)
    if willfall:
        _handle_fall(g, ch)
        drag = char_get_drag(g, ch)
        if drag is not None:
            _handle_fall(g, drag)
    return True


def perform_move(g: GameWorld, ch: char_data, dir_: int, need_specials_check: bool) -> bool:
    """ch moved that way, with their followers, if the way is open."""
    if char_get_grappling(g, ch) is not None or char_get_grappled(g, ch) is not None:
        send_to_char(g, ch, "You are grappling with someone!\r\n")
        return False
    if char_get_absorbing(g, ch) is not None or char_get_absorbby(g, ch) is not None:
        send_to_char(g, ch, "You are struggling with someone!\r\n")
        return False

    if not char_aff_flagged(ch, aff_flag.sneak) or (
        char_aff_flagged(ch, aff_flag.sneak) and char_get_skill(ch, SKILL_MOVE_SILENTLY) < axion_dice(g, 0)
    ):
        reveal_hiding(g, ch, 0)

    if dir_ < 0 or dir_ >= NUM_OF_DIRS:
        return False
    ex = char_get_exit(g, ch, dir_)
    if (
        (ex is None and not buildwalk(g, ch, dir_))
        or (ex := char_get_exit(g, ch, dir_)) is None
        or ex.to_room is None
        or (room_exit_flagged(ex, exit_flag.secret) and room_exit_flagged(ex, exit_flag.closed))
    ):
        send_to_char(g, ch, "Alas, you cannot go that way...\r\n")
    elif room_exit_flagged(ex, exit_flag.closed):
        if exit_keyword(ex):
            send_to_char(g, ch, "The {} seems to be closed.\r\n", fname(exit_keyword(ex)))
        else:
            send_to_char(g, ch, "It seems to be closed.\r\n")
    elif ex.to_room in (room_vnum(0), room_vnum(1)):
        send_to_char(g, ch, "Report this direction, it is illegal.\r\n")
    else:
        for wall in room_contents(g, ch.in_room):
            if obj_get_vnum(g, wall) == obj_vnum(79) and obj_get_cost(wall) == dir_:
                send_to_char(g, ch, "That direction has a glacial wall blocking it.\r\n")
                return False

        if not ch.followers:
            return do_simple_move(g, ch, dir_, need_specials_check)

        was_in = ch.in_room
        if not do_simple_move(g, ch, dir_, need_specials_check):
            return False

        for fol in char_followers(g, ch):
            if fol.in_room != was_in or char_get_position(fol) < POS_STANDING:
                continue
            if not char_aff_flagged(ch, aff_flag.zanzoken) or (
                char_aff_flagged(ch, aff_flag.group) and char_aff_flagged(fol, aff_flag.group)
            ):
                act(g, "You follow $N.\r\n", False, fol, None, ch, act_target(act_to.actor))
                perform_move(g, fol, dir_, True)
            elif (
                char_aff_flagged(ch, aff_flag.zanzoken)
                and char_aff_flagged(fol, aff_flag.zanzoken)
                and (not char_aff_flagged(ch, aff_flag.group) or not char_aff_flagged(fol, aff_flag.group))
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
                char_aff_set(ch, aff_flag.zanzoken, False)
                char_aff_set(fol, aff_flag.zanzoken, False)
                perform_move(g, fol, dir_, True)
            elif char_aff_flagged(ch, aff_flag.zanzoken) and not char_aff_flagged(fol, aff_flag.zanzoken):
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
                char_aff_set(ch, aff_flag.zanzoken, False)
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


def _overcharged(g: GameWorld, ch: char_data) -> bool:
    charge, ki = char_get_charge(ch), getMaxKI(g, ch)
    return any(
        charge >= ki * frm
        and (below < 0 or charge < ki * below)
        and char_get_skill(ch, SKILL_CONCENTRATION) < concentration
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


def _slowed_by_gravity(g: GameWorld, ch: char_data) -> None:
    gravity = room_get_gravity(g, ch.in_room)
    heavy = next((h for h in _HEAVY_GRAVITIES if h[0] == gravity), None)
    if heavy is None or getEffMaxPL(g, ch) > heavy[1] or (gravity == 10 and char_is_bardock(ch)):
        return
    send_to_char(g, ch, "The gravity slows you down some.\r\n")
    char_set_wait(ch, heavy[2])


def _strain(g: GameWorld, ch: char_data, limb: int, falls: int, name: str) -> None:
    """A limb worn by being used for walking, and maybe falling apart, as `falls` says."""
    if char_get_limb_condition(ch, limb) >= 50:
        return
    send_to_char(g, ch, "@RYour {} is damaged by the forced use!@n\r\n", name)
    char_set_limb_condition(ch, limb, char_get_limb_condition(ch, limb) - rand_number(g, 1, 5))
    if char_get_limb_condition(ch, falls) <= 0:
        _tell_both(g, ch, str_format("@RYour {} falls apart!@n", name), str_format("@r$n's@R {} falls apart!@n", name))


def _get_off_seat(g: GameWorld, ch: char_data) -> None:
    chair = char_get_sits(g, ch)
    if chair is not None:
        obj_set_sitting(chair, None)
        char_set_sits(ch, None)


@ported("do_move")
def do_move(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        perform_move(g, ch, subcmd - 1, False)
        return
    if char_plr_flagged(ch, player_flag.selfd):
        send_to_char(g, ch, "You are preparing to blow up!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.liquefied):
        send_to_char(g, ch, "You are liquefied right now!\r\n")
        return
    if _overcharged(g, ch):
        send_to_char(
            g, ch, "You have too much ki charged. You can't concentrate on keeping it charged while also traveling.\r\n"
        )
        return

    if char_get_conditions(g, ch, DRUNK) > 4 and (
        rand_number(g, 1, 9) + char_get_conditions(g, ch, DRUNK)
    ) >= rand_number(g, 14, 20):
        send_to_char(g, ch, "You wobble around and then fall on your ass.\r\n")
        act(g, "@C$n@W wobbles around before falling on $s ass@n.", True, ch, None, None, act_target(act_to.room))
        char_set_position(ch, POS_SITTING)
        return

    if char_get_fighting(g, ch) is not None and not char_is_npc(ch):
        acmd("do_flee")(g, ch, str_format("{}", dirs[subcmd - 1]), 0, 0)
        return

    # This is basically a mapping of cmd numbers to perform_move indices. It cannot be done in perform_move because
    # perform_move is called by other functions which do not require the remapping.
    if char_plr_flagged(ch, player_flag.piloting):
        vehicle: obj_data | None = None
        controls = find_control(g, ch)
        noship = False
        if controls is None and char_get_admlevel(ch) < 1:
            noship = True
        else:
            vehicle = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(nn(controls), 0)))
            if vehicle is None:
                noship = True
        if noship:
            send_to_char(g, ch, "Your ship controls are not here or your ship was not found, report to Iovan!\r\n")
            return
        if controls is not None and vehicle is not None:
            if obj_get_value(controls, 2) <= 0:
                send_to_char(g, ch, "The ship is out of fuel!\r\n")
                return
            drive_in_direction(g, ch, vehicle, subcmd - 1)
            if obj_get_value(controls, 1) == 1:
                char_set_wait(ch, PULSE_2SEC)
            elif obj_get_value(controls, 1) == 2:
                char_set_wait(ch, PULSE_1SEC)
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if not char_is_npc(ch):
        busy = False
        for obj in room_contents(g, ch.in_room):
            if obj_get_kicharge(obj) > 0 and obj_get_user(g, obj) is ch:
                busy = True
        if busy:
            send_to_char(g, ch, "You are too busy controlling your attack!\r\n")
            return

    limbs = [char_get_limb_condition(ch, i) for i in range(4)]
    if not char_is_npc(ch) and all(c <= 0 for c in limbs) and not char_aff_flagged(ch, aff_flag.flying):
        send_to_char(g, ch, "Unless you fly, you can't get far with no limbs.\r\n")
        return
    if char_get_grappling(g, ch) is not None or char_get_grappled(g, ch) is not None:
        send_to_char(g, ch, "You are grappling with someone!\r\n")
        return
    absorbing = char_get_absorbing(g, ch)
    if absorbing is not None:
        send_to_char(g, ch, "You are busy absorbing from {}!\r\n", char_get_name(absorbing))
        return
    absorbby = char_get_absorbby(g, ch)
    if absorbby is not None:
        if axion_dice(g, 0) < char_get_skill(absorbby, SKILL_ABSORB):
            send_to_char(g, ch, "You are being held by {}, they are absorbing you!\r\n", char_get_name(absorbby))
            send_to_char(g, absorbby, "{} struggles in your grasp!\r\n", char_get_name(ch))
            char_set_wait(ch, PULSE_2SEC)
            return
        act(
            g, "@c$N@W manages to break loose of @C$n's@W hold!@n", True, absorbby, None, ch, act_target(act_to.notvict)
        )
        act(g, "@WYou manage to break loose of @C$n's@W hold!@n", True, absorbby, None, ch, act_target(act_to.vict))
        act(g, "@c$N@W manages to break loose of your hold!@n", True, absorbby, None, ch, act_target(act_to.actor))
        char_set_absorbing(absorbby, None)
        char_set_absorbby(ch, None)
    if not block_calc(g, ch):
        return
    if opt_gt(char_get_listenroom(ch), room_vnum(0)):
        send_to_char(g, ch, "You stop eavesdropping.\r\n")
        char_set_listenroom(ch, room_vnum(0))
    if not char_is_npc(ch):
        if char_prf_flagged(g, ch, pref_flag.arenawatch):
            char_prf_set(g, ch, pref_flag.arenawatch, False)
            char_set_arenawatch(ch, -1)
        if ch.in_room is not None and ch.in_room not in (room_vnum(0), room_vnum(1)):
            char_set_load_room(g, ch, ch.in_room)
        _slowed_by_gravity(g, ch)
        flying = char_aff_flagged(ch, aff_flag.flying)
        if room_flagged(g, ch.in_room, room_flag.space) and char_get_admlevel(ch) < 1:
            send_to_char(g, ch, "You struggle to cross the vast distance.\r\n")
            char_set_wait(ch, PULSE_6SEC)
        elif (
            char_get_limb_condition(ch, 2) <= 0
            and char_get_limb_condition(ch, 3) <= 0
            and char_get_limb_condition(ch, 0) <= 0
            and not flying
        ):
            _tell_both(
                g,
                ch,
                "@wYou slowly pull yourself along with your arm...@n",
                "@C$n@w slowly pulls $mself along with one arm...@n",
            )
            _strain(g, ch, 1, 0, "left arm")  # quirk: whether it falls apart is the right arm's state
            char_set_wait(ch, PULSE_5SEC)
        elif (
            char_get_limb_condition(ch, 2) <= 0
            and char_get_limb_condition(ch, 3) <= 0
            and char_get_limb_condition(ch, 1) <= 0
            and not flying
        ):
            _tell_both(
                g,
                ch,
                "@wYou slowly pull yourself along with your arm...@n",
                "@C$n@w slowly pulls $mself along with one arm...@n",
            )
            _strain(g, ch, 0, 0, "right arm")
            char_set_wait(ch, PULSE_5SEC)
        elif char_get_limb_condition(ch, 2) <= 0 and char_get_limb_condition(ch, 3) <= 0 and not flying:
            _tell_both(
                g,
                ch,
                "@wYou slowly pull yourself along with your arms...@n",
                "@C$n@w slowly pulls $mself along with one arms...@n",
            )
            _strain(g, ch, 1, 1, "left arm")
            _strain(g, ch, 0, 0, "right arm")
            char_set_wait(ch, PULSE_3SEC)
        elif char_get_limb_condition(ch, 2) <= 0 and not flying:
            _tell_both(g, ch, "@wYou hop on one leg...@n", "@C$n@w hops on one leg...@n")
            _strain(g, ch, 3, 3, "left leg")
            char_set_wait(ch, PULSE_2SEC)
        elif char_get_limb_condition(ch, 3) <= 0 and not flying:
            _tell_both(g, ch, "@wYou hop on one leg...@n", "@C$n@w hops on one leg...@n")
            _strain(g, ch, 2, 2, "right leg")
            char_set_wait(ch, PULSE_2SEC)
        elif char_get_position(ch) == POS_RESTING:
            _tell_both(g, ch, "@wYou crawl on your hands and knees.@n", "@C$n@w crawls on $s hands and knees.@n")
            _get_off_seat(g, ch)
            char_set_wait(ch, PULSE_3SEC)
        elif char_get_position(ch) == POS_SITTING:
            _tell_both(g, ch, "@wYou shuffle on your hands and knees.@n", "@C$n@w shuffles on $s hands and knees.@n")
            _get_off_seat(g, ch)
            char_set_wait(ch, PULSE_2SEC)
        elif char_get_position(ch) < POS_RESTING:
            send_to_char(g, ch, "You are in no condition to move! Try standing...\r\n")
            return
    perform_move(g, ch, subcmd - 1, False)
    if char_get_rdisplay(ch) and char_get_rdisplay(ch) != "Empty":
        char_set_rdisplay(ch, "Empty")


def _find_door(g: GameWorld, ch: char_data, type_: str, dir_: str, cmdname: str) -> int:
    """The door ch means, by direction or keyword; -1, having said why, for none."""
    if dir_:  # a direction was specified
        door = search_block(dir_, dirs.names, False)
        if door < 0:
            door = search_block(dir_, abbr_dirs.names, False)
        if door < 0:  # Partial Match
            send_to_char(g, ch, "That's not a direction.\r\n")
            return -1
        ex = char_get_exit(g, ch, door)
        if ex is not None:
            if exit_keyword(ex):
                if is_name(type_, exit_keyword(ex)):
                    return door
                send_to_char(g, ch, "I see no {} there.\r\n", type_)
                return -1
            return door
        send_to_char(g, ch, "I really don't see how you can {} anything there.\r\n", cmdname)
        return -1
    # try to locate the keyword
    if not type_:
        send_to_char(g, ch, "What is it you want to {}?\r\n", cmdname)
        return -1
    for door in range(NUM_OF_DIRS):
        ex = char_get_exit(g, ch, door)
        if ex is not None and exit_keyword(ex) and is_name(type_, exit_keyword(ex)):
            return door
    send_to_char(
        g, ch, "There doesn't seem to be {} {} that could be manipulated in that way here.\r\n", AN(type_), type_
    )
    return -1


def _has_key(g: GameWorld, ch: char_data, key: obj_vnum | None) -> bool:
    if key == obj_vnum(1):
        return True
    if any(obj_get_vnum(g, o) == key for o in char_inventory(g, ch)):
        return True
    return any((eq := char_get_equipment(ch, i)) is not None and obj_get_vnum(g, eq) == key for i in range(NUM_WEARS))


@dataclass(frozen=True, slots=True)
class _door_needs:
    """What a door command needs the door to be."""

    open: bool = False
    closed: bool = False
    unlocked: bool = False
    locked: bool = False


_CMD_DOOR = name_table(("open", "close", "unlock", "lock", "pick"))  # by SCMD_OPEN...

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


def _change_flag[E: flag_family](flags: flag_set[E], how: _change, flag: E) -> None:
    if how is _change.set:
        flags.set(flag)
    elif how is _change.clear:
        flags.reset(flag)
    else:
        flags.toggle(flag)


def _change_door(
    g: GameWorld,
    room: room_vnum | None,
    obj: obj_data | None,
    door: int,
    how: _change,
    cont_bit: container_flag,
    ex_bit: exit_flag,
) -> None:
    """A container's flag, or the door's, in that room that way, changed."""
    if obj is not None:
        flags = obj_container_flags(obj)
        _change_flag(flags, how, cont_bit)
        obj_set_container_flags(obj, flags)
        return
    _change_flag(nn(room_get_dir_option(g, room, door)).exit_info, how, ex_bit)


@dataclass(frozen=True, slots=True)
class _door_change:
    """What open, close, unlock and lock do, and what's said of a ship's hatch opened or closed: from inside (seen
    inside, then outside, then of space), and as the ship from outside (the same); else, the words for a door and what
    the other side hears."""

    how: _change
    cont_bit: container_flag
    ex_bit: exit_flag
    always_say_obj: bool
    inside_ship: tuple[str, str, str] = ("", "", "")
    outside_ship: tuple[str, str, str] = ("", "", "")
    you: str = ""  # none for a ship's hatch
    they: str = ""
    inside_heard: str = ""
    outside_heard: str = ""


_DOOR_CHANGES = (
    _door_change(_change.clear, container_flag.closed, exit_flag.closed, False,
                 ("@wThe ship hatch opens slowly and settles onto the ground outside.\r\n", "@wThe ship hatch opens slowly and settles onto the ground.\r\n", "@wA great vortex forms as air begins to get sucked out into the void!\r\n"),
                 ("@wThe ship hatch opens slowly and settles onto the ground.\r\n", "@wThe ship hatch opens slowly.\r\n", "@wThe air starts getting sucked out into space as the hatch opens!\r\n"),
                 "@wYou open @c$p@w.", "@C$n@w opens @c$p@w.", "@wThe door to {}@w is opened from the other side.\r\n", "@wThe door is opened from the other side.\r\n"),
    _door_change(_change.set, container_flag.closed, exit_flag.closed, False,
                 ("@wThe ship hatch slowly closes, sealing the ship from the outside.\r\n", "@wThe ship hatch slowly closes, sealing the ship.\r\n", "@wThe air stops getting sucked out into space as the hatch seals!\r\n"),
                 ("@wThe ship hatch slowly closes, sealing the ship.\r\n", "@wThe ship hatch slowly closes, sealing the ship from the outside.\r\n", "@wAir stops getting sucked out into space as the hatch seals!\r\n"),
                 "@wYou close @c$p@w.", "@C$n@w closes @c$p@w.", "@wThe door to {}@w is closed from the other side.\r\n", "@wThe door to {}@w is closed from the other side.\r\n"),
    _door_change(_change.clear, container_flag.locked, exit_flag.locked, True),
    _door_change(_change.set, container_flag.locked, exit_flag.locked, True),
)  # fmt: skip


def _send_to_room_of(g: GameWorld, room: room_vnum | None, fmt: str, about: obj_data) -> None:
    send_to_room(g, room, str_format(fmt, obj_get_short_description(about)))


def _do_doorcmd(g: GameWorld, ch: char_data, obj: obj_data | None, door: int, scmd: int) -> None:
    num: room_vnum | None = room_vnum(0)
    other_room: room_vnum | None = None
    back: room_direction_data | None = None
    hatch: obj_data | None = None
    vehicle: obj_data | None = None

    # A hatch's ship, or a ship's hatch, which ch goes in to find
    if obj is not None and obj_get_type_flag(obj) == ITEM_HATCH:
        vehicle = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(obj, VAL_HATCH_DEST)))
    elif obj is not None and obj_get_type_flag(obj) == ITEM_VEHICLE:
        if room_of(g, room_vnum(obj_get_value(obj, VAL_PORTAL_DEST))) is not None:
            num = ch.in_room
            char_from_room(g, ch)
            char_to_room(g, ch, room_vnum(obj_get_value(obj, VAL_PORTAL_DEST)))
        hatch = _last_of(room_contents(g, ch.in_room), lambda item: obj_get_type_flag(item) == ITEM_HATCH)

    if not door_mtrigger(g, ch, scmd, door) or not door_wtrigger(g, ch, scmd, door):
        return

    buf = str_format("$n {}s ", _CMD_DOOR[scmd])
    if obj is None:
        other_room = nn(char_get_exit(g, ch, door)).to_room
        if other_room is not None:
            back = room_get_dir_option(g, other_room, rev_dir[door])
            if back is not None and back.to_room != ch.in_room:
                back = None

    if scmd == SCMD_PICK:
        _change_door(g, ch.in_room, obj, door, _change.toggle, container_flag.locked, exit_flag.locked)
        if back is not None:
            _change_door(g, other_room, obj, rev_dir[door], _change.toggle, container_flag.locked, exit_flag.locked)
        send_to_char(g, ch, "The lock quickly yields to your skills.\r\n")
        buf = "$n skillfully picks the lock on "
    else:
        d = _DOOR_CHANGES[scmd]

        def to(room: room_vnum | None, o: obj_data | None) -> None:
            _change_door(g, room, o, door, d.how, d.cont_bit, d.ex_bit)

        if obj is not None and obj_get_type_flag(obj) == ITEM_HATCH and vehicle is not None:
            to(ch.in_room, vehicle)
            if not d.you:
                pass  # locks are silent
            elif opt_gt(obj_get_vnum(g, obj), obj_vnum(19199)):
                send_to_room(g, ch.in_room, d.inside_ship[0])
                send_to_room(g, obj_get_in_room(vehicle), d.inside_ship[1])
                if room_flagged(g, obj_get_in_room(vehicle), room_flag.space):
                    send_to_room(g, ch.in_room, d.inside_ship[2])
            else:
                _tell_both(g, ch, d.you, d.they, obj)
                _send_to_room_of(g, obj_get_in_room(vehicle), d.inside_heard, vehicle)
            vehicle = None
        if obj is not None and obj_get_type_flag(obj) == ITEM_VEHICLE and hatch is not None:
            to(ch.in_room, hatch)
            char_from_room(g, ch)
            char_to_room(g, ch, num)
            if not d.you:
                pass  # locks are silent
            elif opt_gt(obj_get_vnum(g, obj), obj_vnum(19199)):
                send_to_room(g, num, d.outside_ship[0])
                send_to_room(g, obj_get_in_room(hatch), d.outside_ship[1])
                if obj_get_in_room(obj) is not None and room_flagged(g, obj_get_in_room(obj), room_flag.space):
                    send_to_room(g, num, d.outside_ship[2])
            else:
                _tell_both(g, ch, d.you, d.they, obj)
                _send_to_room_of(g, obj_get_in_room(hatch), d.outside_heard, hatch)
            hatch = None
        to(ch.in_room, obj)
        if back is not None:
            _change_door(g, other_room, obj, rev_dir[door], d.how, d.cont_bit, d.ex_bit)
        if obj is None:
            send_to_char(
                g,
                ch,
                "You {} the {} that leads {}.\r\n",
                _CMD_DOOR[scmd],
                exit_keyword(nn(char_get_exit(g, ch, door))) or "door",
                dirs[door],
            )
        elif d.always_say_obj or (obj_get_type_flag(obj) != ITEM_VEHICLE and obj_get_type_flag(obj) != ITEM_HATCH):
            send_to_char(g, ch, "You {} {}.\r\n", _CMD_DOOR[scmd], obj_get_short_description(obj))

    # Notify the room.
    dbuf = "" if obj is not None else dirs[door]
    keyword = (
        "" if obj is not None else until_nul(exit_keyword(nn(char_get_exit(g, ch, door))))
    )  # NUL-ended: a std::string field
    buf += str_format(
        "{}{}{}{}.",
        "" if obj is not None else "the ",
        "$p" if obj is not None else "$F" if keyword else "door",
        "" if obj is not None else " that leads ",
        dbuf,
    )
    if obj is None or obj_get_in_room(obj) is not None:
        act(g, buf, False, ch, obj, keyword or None, act_target(act_to.room))

    # Notify the other room
    if back is not None and scmd in (SCMD_OPEN, SCMD_CLOSE):
        send_to_room(
            g,
            nn(char_get_exit(g, ch, door)).to_room,
            str_format(
                "The {} that leads {} is {}{} from the other side.\r\n",
                "door" if not exit_keyword(back) else fname(exit_keyword(back)),
                dbuf,
                _CMD_DOOR[scmd],
                "d" if scmd == SCMD_CLOSE else "ed",
            ),
        )
    elif back is not None and scmd in (SCMD_LOCK, SCMD_UNLOCK):
        send_to_room(
            g,
            nn(char_get_exit(g, ch, door)).to_room,
            str_format(
                "The {} that leads {} is {}ed from the other side.\r\n",
                "door" if not exit_keyword(back) else fname(exit_keyword(back)),
                dbuf,
                _CMD_DOOR[scmd],
            ),
        )


def _ok_pick(
    g: GameWorld,
    ch: char_data,
    keynum: obj_vnum | None,
    pickproof: bool,
    dclock: int,
    scmd: int,
    hatch: obj_data | None,
) -> bool:
    if scmd != SCMD_PICK:
        return True
    # PICKING_LOCKS is not an untrained skill
    if not char_get_skill(ch, SKILL_OPEN_LOCK):
        send_to_char(g, ch, "You have no idea how!\r\n")
        return False
    if not any(
        obj_get_vnum(g, obj) == obj_vnum(18)
        and not obj_extra_flagged(obj, extra_flag.broken)
        and not obj_extra_flagged(obj, extra_flag.forged)
        for obj in char_inventory(g, ch)
    ):
        send_to_char(g, ch, "You need a lock picking kit.\r\n")
        return False
    if hatch is not None and obj_get_type_flag(hatch) in (ITEM_HATCH, ITEM_VEHICLE):
        send_to_char(g, ch, "No picking ship hatches.\r\n")
        return False
    skill_lvl = roll_skill(g, ch, SKILL_OPEN_LOCK)
    if dclock == 0:
        dclock = rand_number(g, 1, 101)

    if keynum is None:
        send_to_char(g, ch, "Odd - you can't seem to find a keyhole.\r\n")
    elif pickproof:
        send_to_char(g, ch, "It resists your attempts to pick it.\r\n")
        act(g, "@c$n@w puts a set of lockpick tools away.@n", True, ch, None, None, act_target(act_to.room))
    elif getCurST(g, ch) < cdiv(getMaxST(g, ch), 30):
        send_to_char(
            g, ch, "You don't have the stamina to try, it takes percision to pick locks.Not shaking tired hands.\r\n"
        )
    elif dclock > skill_lvl - 2:
        send_to_char(g, ch, "You failed to pick the lock...\r\n")
        act(g, "@c$n@w puts a set of lockpick tools away.@n", True, ch, None, None, act_target(act_to.room))
        decCurST(g, ch, cdiv(getCurST(g, ch), 30), 0)
    else:
        decCurST(g, ch, cdiv(getCurST(g, ch), 30), 0)
        return True
    return False


def _door_flagged(
    g: GameWorld, ch: char_data, obj: obj_data | None, door: int, cont_flag: container_flag, ex_flag: exit_flag
) -> bool:
    """Whether obj, or else the door, has a flag: the container's, or the exit's."""
    if obj is not None:
        return obj_val_flagged(obj, cont_flag)
    return room_exit_flagged(nn(char_get_exit(g, ch, door)), ex_flag)


def _door_openable(g: GameWorld, ch: char_data, obj: obj_data | None, door: int) -> bool:
    if obj is None:
        return room_exit_flagged(nn(char_get_exit(g, ch, door)), exit_flag.isdoor)
    return obj_get_type_flag(obj) in (
        ITEM_CONTAINER,
        ITEM_VEHICLE,
        ITEM_HATCH,
        ITEM_WINDOW,
        ITEM_PORTAL,
    ) and obj_val_flagged(obj, container_flag.closeable)


@ported("do_gen_door")
def do_gen_door(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    door = -1
    argument = skip_spaces(argument)
    if not argument:
        word = _CMD_DOOR[subcmd]
        send_to_char(g, ch, "{}{} what?\r\n", upper(word[0]), word[1:])
        return
    type_, rest = take_arg(argument)
    dir_, rest = take_arg(rest)
    found, _, obj = generic_find(g, type_, flag_set(find_flag, [find_flag.obj_inv, find_flag.obj_room]), ch)
    if found is None:
        door = _find_door(g, ch, type_, dir_, _CMD_DOOR[subcmd])
    if obj is not None and obj_get_type_flag(obj) not in (ITEM_CONTAINER, ITEM_VEHICLE, ITEM_HATCH):
        obj = None
        door = _find_door(g, ch, type_, dir_, _CMD_DOOR[subcmd])
    if obj is None and door < 0:
        return

    keynum = (
        vnum_or_none(obj_vnum, obj_get_value(obj, VAL_KEY_KEYCODE))
        if obj is not None
        else nn(char_get_exit(g, ch, door)).key
    )
    if not (obj_get_value(obj, VAL_DOOR_DCLOCK) if obj is not None else nn(char_get_exit(g, ch, door)).dclock):
        if obj is not None:
            obj_set_value(obj, VAL_DOOR_DCLOCK, 20)
        else:
            nn(char_get_exit(g, ch, door)).dclock = 20
    closed = _door_flagged(g, ch, obj, door, container_flag.closed, exit_flag.closed)
    locked = _door_flagged(g, ch, obj, door, container_flag.locked, exit_flag.locked)
    needs = _FLAGS_DOOR[subcmd]

    if not _door_openable(g, ch, obj, door):
        act(g, "You can't $F that!", False, ch, None, _CMD_DOOR[subcmd], act_target(act_to.actor))
    elif closed and needs.open:
        send_to_char(g, ch, "But it's already closed!\r\n")
    elif not closed and needs.closed:
        send_to_char(g, ch, "But it's currently open!\r\n")
    elif not locked and needs.locked:
        send_to_char(g, ch, "Oh.. it wasn't locked, after all..\r\n")
    elif locked and needs.unlocked:
        send_to_char(g, ch, "It seems to be locked.\r\n")
    elif (
        not _has_key(g, ch, keynum)
        and not char_adm_flagged(ch, admin_flag.nokeys)
        and subcmd in (SCMD_LOCK, SCMD_UNLOCK)
    ):
        send_to_char(g, ch, "You don't seem to have the proper key.\r\n")
    else:
        pickproof = _door_flagged(g, ch, obj, door, container_flag.pickproof, exit_flag.pickproof)
        dclock = obj_get_value(obj, VAL_DOOR_DCLOCK) if obj is not None else nn(char_get_exit(g, ch, door)).dclock
        if _ok_pick(g, ch, keynum, pickproof, dclock, subcmd, obj):
            _do_doorcmd(g, ch, obj, door, subcmd)
        elif obj is None:  # quirk: a door that fails to be picked is tried again, to no end
            _ok_pick(g, ch, keynum, pickproof, dclock, subcmd, None)


def _portal_move_cost(g: GameWorld, ch: char_data, dest_room: room_vnum | None, need_specials_check: bool) -> int:
    """The checks entering and leaving an object share. Returns the movement points it costs, or -1 (after telling ch
    why) when ch can't go."""
    master = char_get_master(g, ch)
    # charmed?
    if char_aff_flagged(ch, aff_flag.charm) and master is not None and ch.in_room == master.in_room:
        send_to_char(g, ch, "The thought of leaving your master makes you weep.\r\n")
        act(g, "$n bursts into tears.", False, ch, None, None, act_target(act_to.room))
        return -1

    # move points needed is avg. move loss for src and destination sect type
    need_movement = _walk_cost(g, ch)
    if getCurST(g, ch) < need_movement and not char_aff_flagged(ch, aff_flag.flying) and not char_is_npc(ch):
        if need_specials_check and master is not None:
            send_to_char(g, ch, "You are too exhausted to follow.\r\n")
        else:
            send_to_char(g, ch, "You are too exhausted.\r\n")
        return -1
    if room_flagged(g, ch.in_room, room_flag.atrium) and not House_can_enter(g, ch, dest_room):
        send_to_char(g, ch, "That's private property -- no trespassing!\r\n")
        return -1
    if (
        room_flagged(g, dest_room, room_flag.tunnel)
        and num_pc_in_room(g, room_of(g, dest_room)) >= g.config_info.play.tunnel_size
    ):
        if g.config_info.play.tunnel_size > 1:
            send_to_char(g, ch, "There isn't enough room for you to go there!\r\n")
        else:
            send_to_char(g, ch, "There isn't enough room there for more than one person!\r\n")
        return -1
    return need_movement


def _bring_held(g: GameWorld, ch: char_data, drag_wakes_first: bool) -> None:
    """Whomever ch drags or carries, brought along into the room ch has come to (with their seat): told of it before
    being moved when entering, after when leaving."""
    drag = char_get_drag(g, ch)
    if drag is not None:
        act(g, "@wYou drag @C$N@w with you.@n", True, ch, None, drag, act_target(act_to.actor))
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, drag, act_target(act_to.room))

        def wakes() -> None:
            if _feels_moved(g, drag):
                send_to_char(g, drag, "You feel your sleeping body being moved.\r\n")
                if char_is_npc(drag) and char_get_fighting(g, drag) is None:
                    _set_fighting(g, drag, ch)

        if drag_wakes_first:
            wakes()
        _bring(g, ch, drag)
        if not drag_wakes_first:
            wakes()
    carrying = char_get_carrying(g, ch)
    if carrying is not None:
        act(g, "@wYou carry @C$N@w with you.@n", True, ch, None, carrying, act_target(act_to.actor))
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, carrying, act_target(act_to.room))
        if drag_wakes_first and _feels_moved(g, carrying):
            send_to_char(g, carrying, "You feel your sleeping body being moved.\r\n")
        _bring(g, ch, carrying)
        if not drag_wakes_first and _feels_moved(g, carrying):
            send_to_char(g, carrying, "You feel your sleeping body being moved.\r\n")


def _do_simple_enter(g: GameWorld, ch: char_data, obj: obj_data, need_specials_check: bool) -> bool:
    dest_room = room_vnum(obj_get_value(obj, VAL_PORTAL_DEST))
    was_in = ch.in_room

    need_movement = _portal_move_cost(g, ch, dest_room, need_specials_check)
    if need_movement < 0:
        return False
    # Mortals and low level gods cannot enter greater god rooms.
    if room_flagged(g, dest_room, room_flag.godroom) and char_get_admlevel(ch) < ADMLVL_GRGOD:
        send_to_char(g, ch, "You aren't godly enough to use that room!\r\n")
        return False
    # Now we know we're allowed to go into the room.
    if not (char_is_npc(ch) or char_adm_flagged(ch, admin_flag.walkanywhere)) and not char_aff_flagged(
        ch, aff_flag.flying
    ):
        decCurST(g, ch, need_movement, 0)

    act(g, "$n enters $p.", True, ch, obj, None, act_target(act_to.room, sneak_resist=True))

    if char_get_drag(g, ch) is not None:
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, char_get_drag(g, ch), act_target(act_to.room))
    if char_get_carrying(g, ch) is not None:
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, char_get_carrying(g, ch), act_target(act_to.room))
    char_from_room(g, ch)
    char_to_room(g, ch, dest_room)

    # move them first, then move them back if they aren't allowed to go. see if an entry trigger disallows the move
    if not entry_mtrigger(g, ch):
        char_from_room(g, ch)
        char_to_room(g, ch, was_in)
        return False

    if obj_get_type_flag(obj) == ITEM_PORTAL:
        act(g, "$n arrives from $p.", False, ch, obj, None, act_target(act_to.room, sneak_resist=True))
    else:
        act(g, "$n arrives from outside.", False, ch, None, None, act_target(act_to.room, sneak_resist=True))
    _bring_held(g, ch, True)

    if char_get_desc(ch) is not None:
        look_at_room(g, ch.in_room, ch, 0)

    if room_flagged(g, ch.in_room, room_flag.death) and not char_adm_flagged(ch, admin_flag.walkanywhere):
        log_death_trap(g, ch)
        death_cry(g, ch)
        extract_char(g, ch)
        return False

    entry_memory_mtrigger(g, ch)
    greet_memory_mtrigger(g, ch)
    return True


def _perform_enter_obj(g: GameWorld, ch: char_data, obj: obj_data, need_specials_check: bool) -> bool:
    was_in = ch.in_room
    could_move = False

    if char_get_grappling(g, ch) is not None or char_get_grappled(g, ch) is not None:
        send_to_char(g, ch, "You are grappling with someone!\r\n")
        return False

    if obj_get_type_flag(obj) in (ITEM_VEHICLE, ITEM_PORTAL):
        dest = obj_get_value(obj, VAL_PORTAL_DEST)
        if obj_val_flagged(obj, container_flag.closed):
            send_to_char(g, ch, "But it's closed!\r\n")
        elif vnum_or_none(room_vnum, dest) is not None and room_of(g, room_vnum(dest)) is not None:
            if 45000 <= dest <= 45099 and any(True for _ in room_people(g, room_vnum(dest))):
                send_to_char(g, ch, "Only one person can fit in there at a time.\r\n")
                return False
            could_move = _do_simple_enter(g, ch, obj, need_specials_check)
            if could_move:
                for fol in char_followers(g, ch):
                    if fol.in_room == was_in and char_get_position(fol) >= POS_STANDING:
                        act(g, "You follow $N.\r\n", False, fol, None, ch, act_target(act_to.actor))
                        _perform_enter_obj(g, fol, obj, True)
        else:
            send_to_char(g, ch, "It doesn't look like you can enter it at the moment.\r\n")
    else:
        send_to_char(g, ch, "You can't enter that!\r\n")
    return could_move


@ported("do_enter")
def do_enter(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    move_dir = -1
    buf, _ = take_arg(argument)

    if buf:  # an argument was supplied, search for door keyword
        t = search_target(buf)
        # Is the object in the room? In the character's inventory? Is the character carrying (wearing) it?
        obj = get_obj_in_list_vis(g, ch, t, room_contents_slot(g, ch.in_room) or id_list())
        if obj is None:
            t.number = None
            obj = get_obj_in_list_vis(g, ch, t, char_get_inventory(ch))
        if obj is None:
            t.number = None
            obj = get_obj_in_equip_vis(g, ch, t, char_get_equipment_array(ch))
        if obj is not None:  # We have an object to enter
            _perform_enter_obj(g, ch, obj, False)
        else:  # Is there a door to enter?
            for door in range(NUM_OF_DIRS):
                ex = char_get_exit(g, ch, door)
                if ex is not None and exit_keyword(ex) and isname(buf, exit_keyword(ex)):
                    move_dir = door
            # Did we find what they wanted to enter.
            if move_dir > -1:
                perform_move(g, ch, move_dir, True)
            else:
                send_to_char(g, ch, "There is no {} here.\r\n", buf)
    elif room_flagged(g, ch.in_room, room_flag.indoors):
        send_to_char(g, ch, "You are already indoors.\r\n")
    else:
        # try to locate an entrance
        for door in range(NUM_OF_DIRS):
            ex = char_get_exit(g, ch, door)
            if (
                ex is not None
                and ex.to_room is not None
                and not room_exit_flagged(ex, exit_flag.closed)
                and room_flagged(g, ex.to_room, room_flag.indoors)
            ):
                move_dir = door
        if move_dir > -1:
            perform_move(g, ch, move_dir, True)
        else:
            send_to_char(g, ch, "You can't seem to find anything to enter.\r\n")


def _do_simple_leave(g: GameWorld, ch: char_data, obj: obj_data, need_specials_check: bool) -> bool:
    was_in = ch.in_room
    dest_room: room_vnum | None = None
    vehicle: obj_data | None = None

    if obj_get_type_flag(obj) != ITEM_PORTAL:
        vehicle = find_vehicle_by_vnum(g, obj_vnum(obj_get_value(obj, VAL_HATCH_DEST)))

    if vehicle is None and obj_get_type_flag(obj) != ITEM_PORTAL:
        send_to_char(g, ch, "That doesn't appear to lead anywhere.\r\n")
        return False
    if obj_get_type_flag(obj) == ITEM_PORTAL and obj_val_flagged(obj, container_flag.closed):
        send_to_char(g, ch, "But it's closed!\r\n")
        return False
    if vehicle is not None:
        dest_room = obj_get_in_room(vehicle)
        if dest_room is None:
            send_to_char(g, ch, "That doesn't appear to lead anywhere.\r\n")
            return False
    else:
        dest_room = room_vnum(obj_get_value(obj, VAL_PORTAL_DEST))
        if room_of(g, dest_room) is None:
            send_to_char(g, ch, "That doesn't appear to lead anywhere.\r\n")
            return False

    need_movement = _portal_move_cost(g, ch, dest_room, need_specials_check)
    if need_movement < 0:
        return False
    # Now we know we're allowed to go into the room.
    if not (char_is_npc(ch) or char_adm_flagged(ch, admin_flag.walkanywhere)) and not char_aff_flagged(
        ch, aff_flag.flying
    ):
        decCurST(g, ch, need_movement, 0)

    act(g, "$n leaves $p.", True, ch, vehicle, None, act_target(act_to.room, sneak_resist=True))

    if char_get_drag(g, ch) is not None:
        act(g, "@C$n@w drags @c$N@w with $m.@n", True, ch, None, char_get_drag(g, ch), act_target(act_to.room))
    if char_get_carrying(g, ch) is not None:
        act(g, "@C$n@w carries @c$N@w with $m.@n", True, ch, None, char_get_carrying(g, ch), act_target(act_to.room))
    char_from_room(g, ch)
    char_to_room(g, ch, dest_room)

    # move them first, then move them back if they aren't allowed to go. see if an entry trigger disallows the move
    if not entry_mtrigger(g, ch):
        char_from_room(g, ch)
        char_to_room(g, ch, was_in)
        return False

    if vehicle is not None:
        act(g, "$n arrives from inside $p.", True, ch, vehicle, None, act_target(act_to.room, sneak_resist=True))
    else:
        act(g, "$n arrives from inside", True, ch, None, None, act_target(act_to.room, sneak_resist=True))
    _bring_held(g, ch, False)

    send_to_sense(g, 0, "You sense someone ", ch)
    buf3 = str_format(
        "@D[@GBlip@D]@Y {}\r\n@RSomeone has entered your scouter detection range.@n", add_commas(getCurPL(g, ch))
    )
    send_to_scouter(g, buf3, ch, 0, 0)

    if char_get_desc(ch) is not None:
        act(g, obj_get_action_description(obj), True, ch, obj, None, act_target(act_to.actor))  # empty sends nothing
        look_at_room(g, ch.in_room, ch, 0)

    if room_flagged(g, ch.in_room, room_flag.death) and not char_adm_flagged(ch, admin_flag.walkanywhere):
        log_death_trap(g, ch)
        death_cry(g, ch)
        extract_char(g, ch)
        return False

    entry_memory_mtrigger(g, ch)
    greet_memory_mtrigger(g, ch)
    return True


def _perform_leave_obj(g: GameWorld, ch: char_data, obj: obj_data, need_specials_check: bool) -> bool:
    was_in = ch.in_room
    could_move = False

    if char_get_grappling(g, ch) is not None or char_get_grappled(g, ch) is not None:
        send_to_char(g, ch, "You are grappling with someone!\r\n")
        return False

    if obj_val_flagged(obj, container_flag.closed):
        send_to_char(g, ch, "But the way out is closed.\r\n")
    elif vnum_or_none(room_vnum, obj_get_value(obj, VAL_HATCH_DEST)) is not None:
        could_move = _do_simple_leave(g, ch, obj, need_specials_check)
        if could_move:
            for fol in char_followers(g, ch):
                if fol.in_room == was_in and char_get_position(fol) >= POS_STANDING:
                    act(g, "You follow $N.\r\n", False, fol, None, ch, act_target(act_to.actor))
                    _perform_leave_obj(g, fol, obj, True)
    return could_move


@ported("do_leave")
def do_leave(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return

    for obj in room_contents(g, ch.in_room):
        if char_can_see_obj(g, ch, obj) and obj_get_type_flag(obj) in (ITEM_HATCH, ITEM_PORTAL):
            _perform_leave_obj(g, ch, obj, False)
            return

    if char_is_outside(g, ch):
        send_to_char(g, ch, "You are outside.. where do you want to go?\r\n")
        return
    for door in range(NUM_OF_DIRS):
        ex = char_get_exit(g, ch, door)
        if (
            ex is not None
            and ex.to_room is not None
            and not room_exit_flagged(ex, exit_flag.closed)
            and not room_flagged(g, ex.to_room, room_flag.indoors)
        ):
            perform_move(g, ch, door, True)
            return
    send_to_char(g, ch, "I see no obvious exits to the outside.\r\n")


def _handle_fall(g: GameWorld, ch: char_data) -> None:
    """ch falling down through the sky to the ground below, and swimming or drowning if it's deep water."""
    while (down := char_get_exit(g, ch, 5)) is not None and room_sect(g, ch.in_room) == SECT_FLYING:
        room = down.to_room
        char_from_room(g, ch)
        char_to_room(g, ch, room)
        carrying = char_get_carrying(g, ch)
        if carrying is not None:
            char_from_room(g, carrying)
            char_to_room(g, carrying, room)
        if char_get_exit(g, ch, 5) is None or room_sect(g, ch.in_room) != SECT_FLYING:
            act(g, "@r$n slams into the ground!@n", True, ch, None, None, act_target(act_to.room))
            decCurHealth(g, ch, cdiv(getEffMaxPL(g, ch), 20), 1)
            act(g, "@rYou slam into the ground!@n", True, ch, None, None, act_target(act_to.actor))
            look_at_room(g, ch.in_room, ch, 0)
        else:
            act(g, "@r$n pummets down toward the ground below!@n", True, ch, None, None, act_target(act_to.room))
    if (
        room_sect(g, ch.in_room) == SECT_WATER_NOSWIM
        and char_get_carried_by(g, ch) is None
        and not char_is_kanassan(ch)
        and getCurST(g, ch) >= getCurCarriedWeight(ch)
    ):
        act(g, "@bYou swim in place.@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@C$n@b swims in place.@n", True, ch, None, None, act_target(act_to.room))
        decCurST(g, ch, getCurCarriedWeight(ch), 0)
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
        if getCurPL(g, ch) - cdiv(getEffMaxPL(g, ch), 3) <= 0:
            act(g, "@rYou drown!@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@R$n@r drowns!@n", True, ch, None, None, act_target(act_to.room))
            _die(g, ch)
            decCurHealthPercent(g, ch, 1, 1)
        else:
            decCurHealthPercent(g, ch, 0.33, 0)


def _check_swim(g: GameWorld, ch: char_data) -> bool:
    """Whether ch can swim on (or fly through space), paying for it either way."""
    if room_flagged(g, ch.in_room, room_flag.space):
        space_cost = cdiv(getMaxKI(g, ch), 1000) + cdiv(getCurCarriedWeight(ch), 2)
        can = getCurKI(g, ch) >= space_cost
        decCurKI(g, ch, space_cost, 0)
        if not can:
            send_to_char(g, ch, "You do not have enough ki to fly through space. You are drifting helplessly.\r\n")
        return can
    swim_cost = getCurCarriedWeight(ch) - 1
    can = getCurST(g, ch) >= swim_cost
    decCurST(g, ch, swim_cost, 0)
    if not can:
        send_to_char(g, ch, "You are too tired to swim!\r\n")
    return can


def _fly_to_space(g: GameWorld, ch: char_data, space: room_vnum) -> None:
    """Takes off from the planet into the space room."""
    reveal_hiding(g, ch, 0)
    char_set_altitude(ch, 2)
    char_aff_set(ch, aff_flag.flying, True)
    if not block_calc(g, ch):
        return
    char_set_altitude(ch, 0)
    char_aff_set(ch, aff_flag.flying, False)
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
    char_from_room(g, ch)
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
    send_to_char(g, ch, "@mOOC: Use the command 'land' to return to the planet from here.@n\r\n")
    if not char_is_android(ch):
        decCurKI(g, ch, cdiv(getMaxKI(g, ch), 10), 0)
    char_set_wait(ch, PULSE_3SEC)


# By the planet's flag, the space above it, and the one room it can be left from if there is one
_LAUNCHES: tuple[tuple[room_flag, room_vnum, room_vnum | None], ...] = (
    (room_flag.earth, room_vnum(50), None),
    (room_flag.cerria, room_vnum(198), None),
    (room_flag.vegeta, room_vnum(53), None),
    (room_flag.kanassa, room_vnum(58), room_vnum(14904)),
    (room_flag.frigid, room_vnum(51), None),
    (room_flag.konack, room_vnum(52), None),
    (room_flag.namek, room_vnum(54), None),
    (room_flag.aether, room_vnum(55), None),
    (room_flag.yardrat, room_vnum(56), None),
    (room_flag.arlia, room_vnum(59), None),
)


def _fly_space(g: GameWorld, ch: char_data) -> None:
    if not char_is_outside(g, ch):
        send_to_char(g, ch, "You are not outside!")
        return
    if getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 10) and not char_is_android(ch):
        send_to_char(g, ch, "You do not have the ki to fly to space.")
        return
    if char_get_fighting(g, ch) is not None:
        send_to_char(g, ch, "You are too busy fighting!")
        return
    here = ch.in_room
    launch = next((row for row in _LAUNCHES if room_flagged(g, here, row[0])), None)
    if launch is not None:
        _, space, only_from = launch
        if only_from is not None and here != only_from:
            send_to_char(g, ch, "You can only fly off the planet from the launchpad of Aquis.\r\n")
        else:
            _fly_to_space(g, ch, space)
        return
    if room_planet_zenith(g, here):
        _fly_to_space(g, ch, room_vnum(57))
        return
    send_to_char(g, ch, "You are not on a planet.\r\n")


def _take_off(g: GameWorld, ch: char_data, altitude: int, to_char: str, to_room: str) -> None:
    """Taking off, to this altitude."""
    if getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 100) and not char_is_android(ch):
        send_to_char(g, ch, "You do not have the ki to fly.")
        return
    reveal_hiding(g, ch, 0)
    _tell_both(g, ch, to_char, to_room)
    seat = char_get_sits(g, ch)
    if seat is not None:
        obj_set_sitting(seat, None)
        char_set_sits(ch, None)
    if char_get_position(ch) < POS_STANDING:
        char_set_position(ch, POS_STANDING)
    char_aff_set(ch, aff_flag.flying, True)
    char_set_altitude(ch, altitude)
    decCurKI(g, ch, cdiv(getMaxKI(g, ch), 100), 0)


def _stop_flying(ch: char_data) -> None:
    char_aff_set(ch, aff_flag.flying, False)
    char_set_altitude(ch, 0)


@ported("do_fly")
def do_fly(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if (
        char_get_absorbing(g, ch) is not None
        or char_get_absorbby(g, ch) is not None
        or char_get_grappling(g, ch) is not None
        or char_get_grappled(g, ch) is not None
    ):
        send_to_char(g, ch, "You can't fly, you are struggling with someone right now!")
        return
    if not char_is_npc(ch) and char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if not char_is_npc(ch) and char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "You are busy piloting a ship!\r\n")
        return
    if not char_is_npc(ch) and char_get_skill(ch, SKILL_FOCUS) < 30 and not char_is_android(ch):
        send_to_char(g, ch, "You do not have enough focus to hold yourself aloft.\r\n")
        send_to_char(g, ch, "@wOOC@D: @WYou need the skill Focus at @m30@W.@n\r\n")
        return

    if not arg:
        sect = room_sect(g, ch.in_room)
        if char_aff_flagged(ch, aff_flag.flying) and sect == SECT_FLYING:
            _tell_both(g, ch, "@WYou begin to plummet to the ground!@n", "@W$n starts to pummet to the ground below!@n")
            _stop_flying(ch)
            _handle_fall(g, ch)
            return
        if char_aff_flagged(ch, aff_flag.flying):
            if sect == SECT_SPACE:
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


def _leave_seat(g: GameWorld, ch: char_data, but_chairs: bool) -> None:
    """ch getting up, taking along what they sat on if it can be carried (and isn't a chair, if `but_chairs`)."""
    seat = char_get_sits(g, ch)
    if seat is None:
        return
    if (
        obj_wear_flagged(seat, wear_flag.take)
        and not (but_chairs and obj_get_type_flag(seat) == ITEM_CHAIR)
        and char_get_carry_weight(ch) + obj_get_weight(seat) <= getMaxCarryWeight(g, ch)
    ):
        obj_from_room(g, seat)
        obj_to_char(g, seat, ch)
        act_triple(g, act_msgs("You pick up $p.", "", "$n picks up $p.", True), ch, seat, None)
    obj_set_sitting(seat, None)
    char_set_sits(ch, None)


def _seat_named(g: GameWorld, ch: char_data, arg: str, chairs_too: bool, not_that: str) -> obj_data | None:
    """The seat named to sit, rest or sleep on, or None having said why not: a bed, or a chair too if allowed."""
    if char_get_sits(g, ch) is not None:
        send_to_char(g, ch, "You are already on something!\r\n")
        return None
    seat = get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, ch.in_room) or id_list())
    if seat is None:
        send_to_char(g, ch, "That isn't here.\r\n")
        return None
    if obj_get_vnum(g, seat) == obj_vnum(65):
        send_to_char(g, ch, "You can't get on that!\r\n")
        return None
    if obj_get_sitting(g, seat) is not None:
        send_to_char(g, ch, "Someone is already on that one!\r\n")
        return None
    if obj_get_type_flag(seat) != ITEM_BED and not (chairs_too and obj_get_type_flag(seat) == ITEM_CHAIR):
        send_to_char(g, ch, not_that)
        return None
    if obj_get_size(seat) + 1 < get_size(ch):
        send_to_char(g, ch, "You are too large for it!\r\n")
        return None
    return seat


def _sit_on(ch: char_data, seat: obj_data, position: int) -> None:
    char_set_position(ch, position)
    char_set_sits(ch, seat)
    obj_set_sitting(seat, ch)


def _can_settle(g: GameWorld, ch: char_data) -> bool:
    """What sit, rest and sleep check first: whether ch can, letting go of whomever they drag and settling if
    flying."""
    if char_get_drag(g, ch) is not None:
        _stop_dragging(g, ch)
    if char_get_carrying(g, ch) is not None:
        return False
    if char_aff_flagged(ch, aff_flag.flying):
        do_fly(g, ch, "", 0, 0)
    return True


def _fury_subsides(g: GameWorld, ch: char_data) -> None:
    if not char_plr_flagged(ch, player_flag.fury):
        return
    send_to_char(g, ch, "Your fury subsides for now. Next time try to take advantage of it before you calm down.\r\n")
    char_plr_set(ch, player_flag.fury, False)


@ported("do_stand")
def do_stand(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_aff_flagged(ch, aff_flag.knocked):
        send_to_char(g, ch, "You are knocked out cold for right now!\r\n")
        return
    if not char_is_npc(ch) and char_get_limb_condition(ch, 2) <= 0 and char_get_limb_condition(ch, 3) <= 0:
        send_to_char(g, ch, "With what legs will you be standing up on?\r\n")
        return
    if char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "You are busy piloting a ship!\r\n")
        return
    match char_get_position(ch):
        case c.POS_STANDING:
            send_to_char(g, ch, "You are already standing.\r\n")
        case c.POS_SITTING:
            reveal_hiding(g, ch, 0)
            send_to_char(g, ch, "You stand up.\r\n")
            act(g, "$n clambers to $s feet.", True, ch, None, None, act_target(act_to.room))
            _leave_seat(g, ch, True)
            # May be sitting for some reason and may still be fighting.
            char_set_position(ch, POS_FIGHTING if char_get_fighting(g, ch) is not None else POS_STANDING)
        case c.POS_RESTING:
            send_to_char(g, ch, "You stop resting, and stand up.\r\n")
            act(g, "$n stops resting, and clambers to $s feet.", True, ch, None, None, act_target(act_to.room))
            _leave_seat(g, ch, False)  # quirk: a chair rested on is picked up, one sat on isn't
            char_set_position(ch, POS_STANDING)
        case c.POS_SLEEPING:
            send_to_char(g, ch, "You have to wake up first!\r\n")
        case _:
            send_to_char(g, ch, "You stop floating around, and put your feet on the ground.\r\n")
            act(
                g,
                "$n stops floating around, and puts $s feet on the ground.",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            char_set_position(ch, POS_STANDING)


@ported("do_sit")
def do_sit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "You are busy piloting a ship!\r\n")
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if not _can_settle(g, ch):
        send_to_char(g, ch, "You are busy carrying someone!\r\n")
        return

    chair: obj_data | None = None
    if arg:
        chair = _seat_named(g, ch, arg, True, "You can't sit on that!\r\n")
        if chair is None:
            return
    match char_get_position(ch):
        case c.POS_STANDING:
            reveal_hiding(g, ch, 0)
            if chair is not None:
                act_triple(g, act_msgs("You sit down on $p.", "", "$n sits down on $p."), ch, chair, None)
                _sit_on(ch, chair, POS_SITTING)
            else:
                send_to_char(g, ch, "You sit down.\r\n")
                act(g, "$n sits down.", False, ch, None, None, act_target(act_to.room))
                char_set_position(ch, POS_SITTING)
        case c.POS_SITTING:
            send_to_char(
                g, ch, "You should stand up first.\r\n" if chair is not None else "You're sitting already.\r\n"
            )
        case c.POS_RESTING:
            if chair is not None:
                send_to_char(g, ch, "You should stand up first.\r\n")
                return
            send_to_char(g, ch, "You stop resting, and sit up.\r\n")
            act(g, "$n stops resting.", True, ch, None, None, act_target(act_to.room))
            char_set_position(ch, POS_SITTING)
        case c.POS_SLEEPING:
            send_to_char(g, ch, "You have to wake up first.\r\n")
        case c.POS_FIGHTING:
            send_to_char(g, ch, "Sit down while fighting? Are you MAD?\r\n")
        case _:
            send_to_char(g, ch, "You stop floating around, and sit down.\r\n")
            act(g, "$n stops floating around, and sits down.", True, ch, None, None, act_target(act_to.room))
            char_set_position(ch, POS_SITTING)


@ported("do_rest")
def do_rest(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "You are busy piloting a ship!\r\n")
        return
    if room_sect(g, ch.in_room) == SECT_WATER_NOSWIM:
        send_to_char(g, ch, "You can't rest here!\r\n")
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.sanctuary):
        if char_get_skill(ch, SKILL_BARRIER):
            send_to_char(g, ch, "You have a barrier around you and can't rest.\r\n")
            return
        char_set_barrier(ch, 0)
        char_aff_set(ch, aff_flag.sanctuary, False)
    if char_get_fighting(g, ch) is not None:
        send_to_char(g, ch, "You are a bit busy at the moment!\r\n")
        return
    if char_get_kaioken(ch) > 0:
        send_to_char(g, ch, "You are utilizing kaioken and can't rest!\r\n")
        return
    if not _can_settle(g, ch):
        send_to_char(g, ch, "You are carrying someone!\r\n")
        return

    bed: obj_data | None = None
    if not arg:
        seat = char_get_sits(g, ch)
        if seat is not None and obj_get_type_flag(seat) != ITEM_BED:
            send_to_char(g, ch, "You can't lay on that!\r\n")
            return
    else:
        bed = _seat_named(g, ch, arg, False, "You can't lay on that!\r\n")
        if bed is None:
            return
    match char_get_position(ch):
        case c.POS_STANDING:
            reveal_hiding(g, ch, 0)
            if bed is not None:
                _tell_both(g, ch, "You lay down and rest on $p.", "$n lays down and rests on $p.", bed)
                _sit_on(ch, bed, POS_RESTING)
            else:
                send_to_char(g, ch, "You lay down and rest your tired bones.\r\n")
                act(g, "$n lays down and rests.", True, ch, None, None, act_target(act_to.room))
                char_set_position(ch, POS_RESTING)
        case c.POS_SITTING:
            if bed is not None:
                send_to_char(g, ch, "You should get up first.\r\n")
                return
            send_to_char(g, ch, "You rest your tired bones.\r\n")
            act(g, "$n rests.", True, ch, None, None, act_target(act_to.room))
            char_set_position(ch, POS_RESTING)
        case c.POS_RESTING:
            send_to_char(g, ch, "You are already resting.\r\n")
        case c.POS_SLEEPING:
            send_to_char(g, ch, "You have to wake up first.\r\n")
        case c.POS_FIGHTING:
            send_to_char(g, ch, "Rest while fighting?  Are you MAD?\r\n")
        case _:
            send_to_char(g, ch, "You stop floating around, and stop to rest your tired bones.\r\n")
            act(g, "$n stops floating around, and rests.", False, ch, None, None, act_target(act_to.room))
            char_set_position(ch, POS_RESTING)


@ported("do_sleep")
def do_sleep(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.arenawatch):
        char_prf_set(g, ch, pref_flag.arenawatch, False)
        char_set_arenawatch(ch, -1)
        send_to_char(g, ch, "You stop watching the arena action.\r\n")
    if char_get_bonuses(ch, BONUS_INSOMNIAC):
        send_to_char(g, ch, "You don't feel the least bit tired.\r\n")
        return
    if room_sect(g, ch.in_room) == SECT_WATER_NOSWIM:
        send_to_char(g, ch, "You can't rest here!\r\n")
        return
    if char_plr_flagged(ch, player_flag.piloting):
        send_to_char(g, ch, "You are busy piloting a ship!\r\n")
        return
    if char_get_fighting(g, ch) is not None:
        send_to_char(g, ch, "You are a bit busy at the moment!\r\n")
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if char_plr_flagged(ch, player_flag.powerup):
        send_to_char(g, ch, "You are busy powering up!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.sanctuary):
        if char_get_skill(ch, SKILL_BARRIER) > 0:
            send_to_char(g, ch, "You have a barrier around you and can't sleep.\r\n")
            return
        char_set_barrier(ch, 0)
        char_aff_set(ch, aff_flag.sanctuary, False)
    if char_get_kaioken(ch) > 0:
        send_to_char(g, ch, "You are utilizing kaioken and can't sleep!\r\n")
        return
    if char_get_sleeptime(ch) > 0:
        send_to_char(g, ch, "You aren't sleepy enough.\r\n")
        return
    if not _can_settle(g, ch):
        send_to_char(g, ch, "You are carrying someone!\r\n")
        return

    bed: obj_data | None = None
    if not arg:
        seat = char_get_sits(g, ch)
        if seat is not None and obj_get_type_flag(seat) != ITEM_BED:
            send_to_char(g, ch, "You can't sleep on {}.\r\n", obj_get_short_description(seat))
            return
    else:
        bed = _seat_named(g, ch, arg, False, "You can't sleep on that!\r\n")
        if bed is None:
            return
    pos = char_get_position(ch)
    if pos in (POS_SITTING, POS_RESTING) and bed is not None:
        send_to_char(g, ch, "You need to get up first!\r\n")
    elif pos in (POS_SITTING, POS_RESTING, POS_STANDING):
        reveal_hiding(g, ch, 0)
        if bed is not None:
            act_triple(
                g, act_msgs("You lay down on $p and sleep.", "", "$n lays down on $p and sleeps."), ch, bed, None
            )
            _fury_subsides(g, ch)
            _sit_on(ch, bed, POS_SLEEPING)
        else:
            send_to_char(g, ch, "You go to sleep.\r\n")
            act(g, "$n lies down and falls asleep.", True, ch, None, None, act_target(act_to.room))
            char_set_position(ch, POS_SLEEPING)
            _fury_subsides(g, ch)
    elif pos == POS_SLEEPING:
        send_to_char(g, ch, "You are already sound asleep.\r\n")
    elif pos == POS_FIGHTING:
        send_to_char(g, ch, "Sleep while fighting?  Are you MAD?\r\n")
    else:
        send_to_char(g, ch, "You stop floating around, and lie down to sleep.\r\n")
        act(g, "$n stops floating around, and lie down to sleep.", True, ch, None, None, act_target(act_to.room))
        char_set_position(ch, POS_SLEEPING)


def _woken_and_let_go(g: GameWorld, vict: char_data) -> None:
    """Someone woken is let go of by whoever drags or carries them."""
    dragger = char_get_dragged(g, vict)
    if dragger is not None:
        act(g, "@WYou stop dragging @C$N@W!@n", True, dragger, None, vict, act_target(act_to.actor))
        act(g, "@C$n@W stops dragging @c$N@W!@n", True, dragger, None, vict, act_target(act_to.room))
        char_set_drag(dragger, None)
        char_set_dragged(vict, None)
    carrier = char_get_carried_by(g, vict)
    if carrier is not None:
        _put_down(g, carrier)


def _wake_someone(g: GameWorld, ch: char_data, vict: char_data) -> None:
    if char_is_awake(vict):
        act(g, "$E is already awake.", False, ch, None, vict, act_target(act_to.actor))
    elif char_aff_flagged(vict, aff_flag.sleep):
        act(g, "You can't wake $M up!", False, ch, None, vict, act_target(act_to.actor))
    elif char_get_position(vict) < POS_SLEEPING:
        act(g, "$E's in pretty bad shape!", False, ch, None, vict, act_target(act_to.actor))
    elif char_aff_flagged(vict, aff_flag.knocked):
        send_to_char(g, ch, "They are knocked out cold for right now!\r\n")
    elif char_get_bonuses(ch, BONUS_LATE):  # quirk: it's the waker's lateness, not theirs
        send_to_char(g, ch, "They say 'Yeah yeah...' and then roll back over.\r\n")
    else:
        act(g, "You wake $M up.", False, ch, None, vict, act_target(act_to.actor))
        act(g, "You are awakened by $n.", False, ch, None, vict, act_target(act_to.vict, even_asleep=True))
        char_set_position(vict, POS_SITTING)
        _woken_and_let_go(g, vict)


@ported("do_wake")
def do_wake(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if char_aff_flagged(ch, aff_flag.knocked):
        send_to_char(g, ch, "You are knocked out cold for right now!\r\n")
        return
    if char_get_bonuses(ch, BONUS_LATE) and char_get_position(ch) == POS_SLEEPING:
        send_to_char(g, ch, "Nah you're enjoying sleeping too much.\r\n")
        return
    if arg:
        if char_get_position(ch) == POS_SLEEPING:
            send_to_char(g, ch, "Maybe you should wake yourself up first.\r\n")
            return
        vict = get_char_vis(g, ch, search_target(arg), find_flag.char_room)
        if vict is None:
            send_to_char(g, ch, g.config_info.play.NOPERSON)
            return
        if vict is not ch:
            _wake_someone(g, ch, vict)
            return
    if char_aff_flagged(ch, aff_flag.sleep):
        send_to_char(g, ch, "You can't wake up!\r\n")
        return
    if char_get_position(ch) > POS_SLEEPING:
        send_to_char(g, ch, "You are already awake...\r\n")
        return
    send_to_char(g, ch, "You awaken, and sit up.\r\n")
    act(g, "$n awakens.", True, ch, None, None, act_target(act_to.room))
    dragger = char_get_dragged(g, ch)
    if dragger is not None:
        act_triple(
            g,
            act_msgs(
                "@WYou stop dragging @C$N@W!@n", "@C$n@W stops dragging you!@n", "@C$n@W stops dragging @c$N@W!@n", True
            ),
            dragger,
            None,
            ch,
        )
        char_set_drag(dragger, None)
        char_set_dragged(ch, None)
    carrier = char_get_carried_by(g, ch)
    if carrier is not None:
        _put_down(g, carrier)
    char_set_position(ch, POS_SITTING)


@ported("do_follow")
def do_follow(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf, _ = take_arg(argument)

    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if not buf:
        send_to_char(g, ch, "Whom do you wish to follow?\r\n")
        return
    leader = get_char_vis(g, ch, search_target(buf), find_flag.char_room)
    if leader is None:
        send_to_char(g, ch, g.config_info.play.NOPERSON)
        return
    master = char_get_master(g, ch)
    if master is leader:
        act(g, "You are already following $M.", False, ch, None, leader, act_target(act_to.actor))
        return
    if char_aff_flagged(ch, aff_flag.charm) and master is not None:
        act(g, "But you only feel like following $N!", False, ch, None, master, act_target(act_to.actor))
        return
    if leader is ch:
        if master is None:
            send_to_char(g, ch, "You are already following yourself.\r\n")
        else:
            stop_follower(g, ch)
        return
    if circle_follow(g, ch, leader):
        send_to_char(g, ch, "Sorry, but following in loops is not allowed.\r\n")
        return
    if master is not None:
        stop_follower(g, ch)
    char_aff_set(ch, aff_flag.group, False)
    reveal_hiding(g, ch, 0)
    add_follower(g, ch, leader)
