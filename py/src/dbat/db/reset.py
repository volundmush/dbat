"""Zone resets, as libs/dbat/src/db/reset.cpp: running a zone's reset commands, and what a zone reset does to its
rooms after them. (zone_update(), which queues zones as they age, comes with the main loop's pulses.)"""

# ruff: noqa: SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    ADMLVL_GOD,
    BLOCK_NORMAL_RESET,
    LOG_CMP,
    LOG_NRM,
    MOB_TRIGGER,
    NO_ARG,
    NUM_GAUNTLET_ROOMS,
    NUM_OF_DIRS,
    NUM_WEARS,
    OBJ_TRIGGER,
    PASSES_PER_SEC,
    PERFORM_NORMAL_RESET,
    RESET_GAUNTLET,
    SECT_LAVA,
    SECT_UNDERWATER,
    WLD_TRIGGER,
    ExitFlag,
    RoomFlag,
)
from dbat.dg.dg_db_scripts import read_trigger
from dbat.dg.dg_find import find_obj
from dbat.dg.dg_handler import dg_ensure_script
from dbat.dg.dg_scripts import find_trigger
from dbat.dg.dg_triggers import load_mtrigger, load_otrigger, reset_wtrigger, wear_otrigger
from dbat.dg.dg_variables import add_var
from dbat.dg.dg_wizcmd import add_trigger
from dbat.entities.character_utils import char_get_mob_spec, char_get_mob_vnum, char_get_name, find_zone
from dbat.entities.characters import read_mobile
from dbat.entities.extract import extract_char, extract_obj, finish_extractions
from dbat.entities.iterate import room_contents
from dbat.entities.object_utils import randomize_eq
from dbat.entities.objects import add_unique_id, obj_get_vnum, obj_index_of, read_object
from dbat.entities.relocate import char_to_room, equip_char, obj_to_char, obj_to_obj, obj_to_room
from dbat.entities.room_utils import room_get_dir_option, room_of, room_sect
from dbat.net.messages import send_to_room
from dbat.structs import GameWorld, char_data, obj_data, reset_com, script_data, zone_data
from dbat.systems.search import get_obj_in_list_num, get_obj_num
from dbat.systems.spec_procs import shop_keeper
from dbat.util.formatting import Char
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, vnum_or_none, zone_vnum

__all__ = ["ZO_DEAD", "is_empty", "log_zone_error", "post_reset", "pre_reset", "reset_zone", "zone_update"]


def pre_reset(g: GameWorld, znum: zone_vnum) -> int:
    """Called before a zone is reset: BLOCK_NORMAL_RESET prevents its normal reset."""
    if znum == RESET_GAUNTLET:  # the Gauntlet's reset depends on the players in it
        return prereset_gauntlet_zone(g)
    return PERFORM_NORMAL_RESET


def post_reset(znum: zone_vnum) -> None:
    """Called after a normal zone reset: no zone does anything here."""


# The mobs in the gauntlet are ALL reset here: (room vnum, mob vnum)
_GAUNTLET_MOBS = tuple((room_vnum(2403 + 2 * i), mob_vnum(2400 + i)) for i in range(NUM_GAUNTLET_ROOMS))


def prereset_gauntlet_zone(g: GameWorld) -> int:
    """The Gauntlet: a normal reset if no player is in it; otherwise only its empty rooms' mobs come back."""
    from dbat.systems.spec_procs import check_mob_in_room, num_players_in_room

    mud_log("Special Reset: zone {:d}: Resetting Gauntlet", RESET_GAUNTLET)
    # Count the number of players currently in the gauntlet
    gauntlet_players = sum(num_players_in_room(g, vroom) for vroom, _ in _GAUNTLET_MOBS)
    # No players in the gauntlet - normal reset will do
    if gauntlet_players == 0:
        mud_log("Special Reset: zone {:d}: No players in Gauntlet - executing normal reset", RESET_GAUNTLET)
        return PERFORM_NORMAL_RESET

    mud_log("Special Reset: zone {:d}: {:d} players in Gauntlet - special reset only", RESET_GAUNTLET, gauntlet_players)
    for vroom, vmob in _GAUNTLET_MOBS:
        # Mob isn't in the room, can we reset it? Yep - if no players, reset this room only
        if not check_mob_in_room(g, vmob, vroom) and num_players_in_room(g, vroom) == 0:
            if vmob != mob_vnum(0) and vroom != room_vnum(0):
                # Load the correct mob
                mob = read_mobile(g, vmob)
                if mob is not None:
                    # And put it in the room
                    char_to_room(g, mob, vroom)
                    mud_log("Special Reset: zone {:d}: Gauntlet mob reset ({:d}, {})", RESET_GAUNTLET, vmob,
                            char_get_name(mob))  # fmt: skip
    return BLOCK_NORMAL_RESET


def log_zone_error(g: GameWorld, zone: zone_data, cmd: reset_com, message: str) -> None:
    mudlog(g, LOG_NRM, ADMLVL_GOD, True, "SYSERR: zone file: {}", message)
    mudlog(
        g,
        LOG_NRM,
        ADMLVL_GOD,
        True,
        "SYSERR: ...offending cmd: '{:c}' cmd in zone #{:d}, line {:d}",
        cmd.command,
        zone.number,
        cmd.line,
    )


_DISABLED = Char.of("*")


def _attach(g: GameWorld, sc: script_data, vnum: int) -> None:
    """A 'T' command's trigger: a new instance of it, last in sc."""
    trig = read_trigger(g, find_trigger(g, trig_vnum(vnum)))
    if trig is None:
        raise AssertionError("a reset's trigger that doesn't exist: the C++ adds a null trigger")
    add_trigger(g, sc, trig, -1)


def reset_zone(g: GameWorld, zone: zone_data) -> None:
    """Executes the reset command table of a zone."""
    last_cmd = False
    mob: char_data | None = None
    tmob: char_data | None = None  # for trigger assignment
    tobj: obj_data | None = None  # for trigger assignment
    mob_load = False
    obj_load = False

    if pre_reset(g, zone.number) != PERFORM_NORMAL_RESET:
        zone.age = 0  # even if reset is blocked, age should be reset
        post_reset(zone.number)
        return

    for cmd in zone.cmd:
        c = chr(cmd.command.code)
        if c == "S":
            break

        def zone_error(message: str) -> None:
            nonlocal last_cmd
            log_zone_error(g, zone, cmd, message)  # noqa: B023
            last_cmd = False

        if cmd.if_flag and not last_cmd and not mob_load and not obj_load:
            continue
        if not cmd.if_flag:
            mob_load = False
            obj_load = False

        if c == "*":  # ignore command
            last_cmd = False

        elif c == "M":  # read a mobile
            index = g.mob_index.find(mob_vnum(cmd.arg1))
            assert index is not None
            if index.number < cmd.arg2 and rand_number(g, 1, 100) >= cmd.arg5:
                room_max = 0
                mob = read_mobile(g, mob_vnum(cmd.arg1))
                assert mob is not None
                # First find out how many mobs of VNUM are in the mud with this rooms VNUM as a load point for max
                # from room checks. Let's only count if room_max is in use. If left at zero, max_in_mud will handle
                if cmd.arg4 > 0:
                    for _, i in g.characters.visit():
                        if i.hometown == room_vnum(cmd.arg3) and char_get_mob_vnum(g, i) == char_get_mob_vnum(g, mob):
                            room_max += 1
                char_to_room(g, mob, room_vnum(cmd.arg3))

                # Get rid of it if room_max has been met, ignore room_max if zero
                if room_max and room_max >= cmd.arg4:  # (the C++'s break skips the tobj = nullptr below)
                    extract_char(g, mob)
                    finish_extractions(g)
                    continue

                # Set the mobs loadroom for room_max checks.
                mob.hometown = vnum_or_none(room_vnum, cmd.arg3)

                load_mtrigger(g, mob)
                tmob = mob
                last_cmd = True
                mob_load = True
            else:
                last_cmd = False
            tobj = None

        elif c == "O":  # read an object
            oindex = obj_index_of(g, obj_vnum(cmd.arg1))
            assert oindex is not None
            if oindex.number < cmd.arg2 and rand_number(g, 1, 100) >= cmd.arg5:
                if cmd.arg3 != NO_ARG:
                    room_max = 0
                    obj = read_object(g, obj_vnum(cmd.arg1))
                    assert obj is not None
                    # First find out how many obj of VNUM are in the mud with this rooms VNUM as a load point for max
                    # from room checks. Let's only count if room_max is in use. If left at zero, max_in_mud will handle
                    if cmd.arg4 > 0:
                        # The C++ goes through every object in the world, counting those of this vnum that were loaded
                        # here or are here, but then skips any that aren't here ("For objects, lets not count them if
                        # they've been removed from the room. We'll let max_in_mud handle those."). What it counts is
                        # the room's contents of this vnum, so those are what is counted (the same number, far faster).
                        vnum = obj_get_vnum(g, obj)
                        room_max = sum(1 for k in room_contents(g, room_vnum(cmd.arg3)) if obj_get_vnum(g, k) == vnum)

                    add_unique_id(g, obj)
                    obj_to_room(g, obj, room_vnum(cmd.arg3))

                    # Get rid of it if room_max has been met.
                    if room_max and room_max >= cmd.arg4:  # (the C++'s break skips the tmob = nullptr below)
                        extract_obj(g, obj)
                        continue

                    # Set the loadroom for room_max checks
                    obj.room_loaded = vnum_or_none(room_vnum, cmd.arg3)

                    last_cmd = True
                    tobj = obj if load_otrigger(g, obj) else None
                    obj_load = True
                else:
                    obj = read_object(g, obj_vnum(cmd.arg1))
                    assert obj is not None
                    add_unique_id(g, obj)
                    obj.in_room = None
                    last_cmd = True
                    tobj = obj
                    obj_load = True
            else:
                last_cmd = False
            tmob = None

        elif c == "P":  # object to object
            oindex = obj_index_of(g, obj_vnum(cmd.arg1))
            assert oindex is not None
            if oindex.number < cmd.arg2 and obj_load and rand_number(g, 1, 100) >= cmd.arg5:
                obj = read_object(g, obj_vnum(cmd.arg1))
                assert obj is not None
                obj_to = get_obj_num(g, obj_vnum(cmd.arg3))
                if obj_to is None:  # (the C++'s break skips the tmob = nullptr below)
                    zone_error("target obj not found, command disabled")
                    cmd.command = _DISABLED
                    continue
                add_unique_id(g, obj)
                obj_to_obj(g, obj, obj_to)
                last_cmd = True
                tobj = obj if load_otrigger(g, obj) else None
            else:
                last_cmd = False
            tmob = None

        elif c == "G":  # obj_to_char
            if mob is None:
                zone_error("attempt to give obj to non-existant mob, command disabled")
                cmd.command = _DISABLED
                continue
            oindex = obj_index_of(g, obj_vnum(cmd.arg1))
            assert oindex is not None
            if oindex.number < cmd.arg2 and mob_load and rand_number(g, 1, 100) >= cmd.arg5:
                obj = read_object(g, obj_vnum(cmd.arg1))
                assert obj is not None
                add_unique_id(g, obj)
                obj_to_char(g, obj, mob)
                if char_get_mob_spec(g, mob) is not shop_keeper:
                    randomize_eq(g, obj)
                last_cmd = True
                tobj = obj if load_otrigger(g, obj) else None
            else:
                last_cmd = False
            tmob = None

        elif c == "E":  # object to equipment list
            if mob is None:
                zone_error("trying to equip non-existant mob, command disabled")
                cmd.command = _DISABLED
                continue
            oindex = obj_index_of(g, obj_vnum(cmd.arg1))
            assert oindex is not None
            if oindex.number < cmd.arg2 and mob_load and rand_number(g, 1, 100) >= cmd.arg5:
                if cmd.arg3 < 0 or cmd.arg3 >= NUM_WEARS:
                    zone_error("invalid equipment pos number")
                else:
                    obj = read_object(g, obj_vnum(cmd.arg1))
                    assert obj is not None
                    add_unique_id(g, obj)
                    obj.in_room = mob.in_room
                    tobj = None
                    if load_otrigger(g, obj):
                        obj_id = obj.id
                        if wear_otrigger(g, obj, mob, cmd.arg3):
                            obj.in_room = None
                            equip_char(g, mob, obj, cmd.arg3)
                            tobj = obj
                        elif (kept := find_obj(g, obj_id)) is not None:  # wear_otrigger also says no if it was purged
                            obj_to_char(g, kept, mob)
                            tobj = kept
                    last_cmd = True
            else:
                last_cmd = False
            tmob = None

        elif c == "R":  # rem obj from room
            r = room_of(g, room_vnum(cmd.arg1))
            gone = get_obj_in_list_num(g, obj_vnum(cmd.arg2), r.contents) if r is not None else None
            if gone is not None:
                extract_obj(g, gone)
            last_cmd = True
            tmob = None
            tobj = None

        elif c == "D":  # set state of door
            door = room_get_dir_option(g, room_vnum(cmd.arg1), cmd.arg2) if 0 <= cmd.arg2 < NUM_OF_DIRS else None
            if door is None:
                zone_error("door does not exist, command disabled")
                cmd.command = _DISABLED
            elif cmd.arg3 == 0:
                door.exit_info = door.exit_info.with_flag(ExitFlag.LOCKED, False)
                door.exit_info = door.exit_info.with_flag(ExitFlag.CLOSED, False)
            elif cmd.arg3 == 1:
                door.exit_info = door.exit_info.with_flag(ExitFlag.CLOSED, True)
                door.exit_info = door.exit_info.with_flag(ExitFlag.LOCKED, False)
            elif cmd.arg3 == 2:
                door.exit_info = door.exit_info.with_flag(ExitFlag.LOCKED, True)
                door.exit_info = door.exit_info.with_flag(ExitFlag.CLOSED, True)
            last_cmd = True
            tmob = None
            tobj = None

        elif c == "T":  # trigger command
            if cmd.arg1 == MOB_TRIGGER and tmob is not None:
                tmob.script = dg_ensure_script(tmob.script)
                _attach(g, tmob.script, cmd.arg2)
                last_cmd = True
            elif cmd.arg1 == OBJ_TRIGGER and tobj is not None:
                tobj.script = dg_ensure_script(tobj.script)
                _attach(g, tobj.script, cmd.arg2)
                last_cmd = True
            elif cmd.arg1 == WLD_TRIGGER:
                room = room_of(g, room_vnum(cmd.arg3))
                if room is None:
                    zone_error("Invalid room number in trigger assignment")
                    raise AssertionError("a trigger for a room that doesn't exist: the C++ dereferences null")
                room.script = dg_ensure_script(room.script)
                _attach(g, room.script, cmd.arg2)
                last_cmd = True

        elif c == "V":
            if cmd.arg1 == MOB_TRIGGER and tmob is not None:
                if tmob.script is None:
                    zone_error("Attempt to give variable to scriptless mobile")
                else:
                    add_var(tmob.script.global_vars, cmd.sarg1, cmd.sarg2, cmd.arg3)
                last_cmd = True
            elif cmd.arg1 == OBJ_TRIGGER and tobj is not None:
                if tobj.script is None:
                    zone_error("Attempt to give variable to scriptless object")
                else:
                    add_var(tobj.script.global_vars, cmd.sarg1, cmd.sarg2, cmd.arg3)
                last_cmd = True
            elif cmd.arg1 == WLD_TRIGGER:
                room = room_of(g, room_vnum(cmd.arg3))
                if room is None:
                    zone_error("Invalid room number in variable assignment")
                else:
                    if room.script is None:
                        zone_error("Attempt to give variable to scriptless object")
                    else:
                        add_var(room.script.global_vars, cmd.sarg1, cmd.sarg2, cmd.arg2)
                    last_cmd = True

        else:
            zone_error("unknown cmd in reset table; cmd disabled")
            cmd.command = _DISABLED

    zone.age = 0

    # handle reset_wtrigger's
    for v in range(zone.bot, zone.top + 1):
        rrnum = room_vnum(v)
        r = room_of(g, rrnum)
        if r is None:
            continue
        reset_wtrigger(g, r)
        if RoomFlag.AURA in r.room_flags and rand_number(g, 1, 5) >= 4:
            send_to_room(g, rrnum, "The aura of regeneration covering the surrounding area disappears.\r\n")
            r.room_flags = r.room_flags.with_flag(RoomFlag.AURA, False)
        if room_sect(g, rrnum) == SECT_LAVA:
            r.geffect = 5
        if r.geffect < -1:
            send_to_room(g, rrnum, "The area loses some of the water flooding it.\r\n")
            r.geffect = r.geffect + 1
        elif r.geffect == -1:
            send_to_room(g, rrnum, "The area loses the last of the water flooding it in one large rush.\r\n")
            r.geffect = 0
        if r.dmg >= 100:
            send_to_room(g, rrnum, "The area gets rebuilt a little.\r\n")
            r.dmg = r.dmg - rand_number(g, 5, 10)
        elif r.dmg >= 50 or r.dmg >= 10:
            send_to_room(g, rrnum, "The area gets rebuilt a little.\r\n")
            r.dmg = r.dmg - rand_number(g, 1, 10)
        elif r.dmg > 1:
            send_to_room(g, rrnum, "The area gets rebuilt a little.\r\n")
            r.dmg = r.dmg - rand_number(g, 1, r.dmg)
        elif r.dmg > 0:
            send_to_room(g, rrnum, "The area gets rebuilt a little.\r\n")
            r.dmg = r.dmg - 1
        sunken = r.geffect < 0 or room_sect(g, rrnum) == SECT_UNDERWATER
        if r.geffect >= 1 and rand_number(g, 1, 4) == 4 and not sunken and room_sect(g, rrnum) != SECT_LAVA:
            send_to_room(g, rrnum, "The lava has cooled and become solid rock.\r\n")
            r.geffect = 0
        elif r.geffect >= 1 and rand_number(g, 1, 2) == 2 and sunken and room_sect(g, rrnum) != SECT_LAVA:
            send_to_room(g, rrnum, "The water has cooled the lava and it has become solid rock.\r\n")
            r.geffect = 0

    post_reset(zone.number)


def is_empty(g: GameWorld, zone_nr: zone_data | None) -> bool:
    """For zone_update() and the random triggers: whether the zone is free of players (an immortal with nohassle on
    doesn't count; one with it off counts as present, added for testing zone reset triggers - Welcor)."""
    from dbat.consts import ADMLVL_IMMORT, CON_PLAYING, PrefFlag
    from dbat.entities.character_utils import char_is_npc, char_prf_flagged
    from dbat.entities.iterate import each_desc

    for i in each_desc(g):
        if i.connected != CON_PLAYING:
            continue
        ch = i.character
        assert ch is not None
        if ch.in_room is None:
            continue
        r = room_of(g, ch.in_room)
        if (r.zone if r is not None else None) is not zone_nr:
            continue
        if char_is_npc(ch):
            continue  # immortal switched into a mob
        if ch.admlevel >= ADMLVL_IMMORT and char_prf_flagged(g, ch, PrefFlag.NOHASSLE):
            continue
        return False
    return True


ZO_DEAD = 999


def zone_update(g: GameWorld) -> None:
    """update zone ages, queue for reset if necessary, and dequeue when possible"""
    # jelson 10/22/92
    g.zone_update_timer += 1
    if g.zone_update_timer * (g.config_info.ticks.pulse_zone * PASSES_PER_SEC) // PASSES_PER_SEC >= 60:
        # one minute has passed. NOT accurate unless PULSE_ZONE is a multiple of PASSES_PER_SEC or a factor of 60
        g.zone_update_timer = 0
        # since one minute has passed, increment zone ages
        for i in g.zones.all():
            if i.age < i.lifespan and i.reset_mode:
                i.age += 1
            if i.age >= i.lifespan and i.age < ZO_DEAD and i.reset_mode:
                g.reset_q.append(i.number)
                i.age = ZO_DEAD

    # dequeue zones (if possible) and reset: this code is executed every 10 seconds (i.e. PULSE_ZONE)
    for n, number in enumerate(g.reset_q):
        zone = find_zone(g, number)
        if zone is None:  # gone since it was queued
            del g.reset_q[n]
            break
        if zone.reset_mode == 2 or is_empty(g, zone):
            del g.reset_q[n]
            reset_zone(g, zone)
            mudlog(g, LOG_CMP, ADMLVL_GOD, False, "Auto zone reset: {} (Zone {:d})", zone.name, zone.number)
            break
