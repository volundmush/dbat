"""Zone resets, as libs/dbat/src/db/reset.cpp: running a zone's reset commands, and what a zone reset does to its
rooms after them. (zone_update(), which queues zones as they age, comes with the main loop's pulses.)"""

# ruff: noqa: SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    ADMLVL_GOD,
    BLOCK_NORMAL_RESET,
    LOG_CMP,
    LOG_NRM,
    NUM_GAUNTLET_ROOMS,
    PASSES_PER_SEC,
    PERFORM_NORMAL_RESET,
    RESET_GAUNTLET,
)
from dbat.dg.dg_db_scripts import read_trigger
from dbat.dg.dg_scripts import find_trigger
from dbat.dg.dg_wizcmd import add_trigger
from dbat.entities import Zone
from dbat.entities.character_utils import find_zone
from dbat.entities.characters import read_mobile
from dbat.entities.flags import has_flag
from dbat.entities.relocate import char_to_room
from dbat.entities.room_utils import room_of
from dbat.structs import GameWorld, reset_com, script_data
from dbat.util.formatting import Char
from dbat.util.log import mud_log, mudlog
from dbat.vnum import mob_vnum, room_vnum, trig_vnum, zone_vnum

__all__ = ["DISABLED", "ZO_DEAD", "attach", "is_empty", "log_zone_error", "post_reset", "pre_reset", "zone_update"]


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
                            mob.display_name())  # fmt: skip
    return BLOCK_NORMAL_RESET


def log_zone_error(g: GameWorld, zone: Zone, cmd: reset_com, message: str) -> None:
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


DISABLED = Char.of("*")


def attach(g: GameWorld, sc: script_data, vnum: int) -> None:
    """A 'T' command's trigger: a new instance of it, last in sc."""
    trig = read_trigger(g, find_trigger(g, trig_vnum(vnum)))
    if trig is None:
        raise AssertionError("a reset's trigger that doesn't exist: the C++ adds a null trigger")
    add_trigger(g, sc, trig, -1)


def is_empty(g: GameWorld, zone_nr: Zone | None) -> bool:
    """For zone_update() and the random triggers: whether the zone is free of players (an immortal with nohassle on
    doesn't count; one with it off counts as present, added for testing zone reset triggers - Welcor)."""
    from dbat.consts import ADMLVL_IMMORT, CON_PLAYING, PrefFlag

    for i in g.each_connection():
        if i.connected != CON_PLAYING:
            continue
        ch = i.character
        assert ch is not None
        if ch.in_room is None:
            continue
        r = room_of(g, ch.in_room)
        if (r.zone if r is not None else None) is not zone_nr:
            continue
        if ch.is_npc():
            continue  # immortal switched into a mob
        if ch.admlevel >= ADMLVL_IMMORT and has_flag(ch, PrefFlag.NOHASSLE):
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
            zone.reset()
            mudlog(g, LOG_CMP, ADMLVL_GOD, False, "Auto zone reset: {} (Zone {:d})", zone.name, zone.number)
            break
