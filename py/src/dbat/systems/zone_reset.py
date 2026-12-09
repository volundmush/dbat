"""Zone resets, as libs/dbat/src/db/reset.cpp: zone_update() (the heartbeat's: zones age, and are queued and reset),
and Zone.reset()'s reset_zone(): a zone's reset commands, then what a reset does to its rooms.

The commands run in order, each by its letter's handler (_COMMANDS) over a _ResetRun: what the last commands loaded
(a mob, for 'G', 'E', 'T' and 'V' after it; an object, for 'P', 'T' and 'V'), and whether the last one did anything,
which a command with its if-flag set needs. The rooms then each go through _ROOM_RESETS. Both roll the one random
generator, so their order is part of the game."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    BLOCK_NORMAL_RESET,
    NO_ARG,
    NUM_GAUNTLET_ROOMS,
    PASSES_PER_SEC,
    PERFORM_NORMAL_RESET,
    RESET_GAUNTLET,
    AdminLevel,
    ConnectionState,
    Direction,
    ExitFlag,
    LogLevel,
    PrefFlag,
    RoomFlag,
    ScriptType,
    Sector,
    WearSlot,
)
from dbat.dg import events
from dbat.entities import Character, Object, Room, Zone
from dbat.entities.extract import finish_extractions
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.relocate import char_to_room, obj_to_room
from dbat.entities.room_utils import room_get_dir_option, room_sect
from dbat.entities.zone import ResetCommand
from dbat.structs import GameWorld
from dbat.systems.search import get_obj_in_list_num, get_obj_num
from dbat.util.formatting import Char
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, vnum_or_none, zone_vnum
lazy from dbat.systems.spec_procs import shop_keeper

__all__ = [
    "DISABLED",
    "ZO_DEAD",
    "attach",
    "is_empty",
    "log_zone_error",
    "post_reset",
    "pre_reset",
    "reset_zone",
    "zone_update",
]


# ---- the heartbeat's: zones aging, queued, and reset ----

ZO_DEAD = 999


def zone_update(g: GameWorld) -> None:
    """Every PULSE_ZONE: each minute, the zones age (those old enough are queued); then the first zone in the queue
    that can be reset now is."""
    # jelson 10/22/92
    g.zone_update_timer += 1
    if g.zone_update_timer * (g.config_info.ticks.pulse_zone * PASSES_PER_SEC) // PASSES_PER_SEC >= 60:
        # one minute has passed. NOT accurate unless PULSE_ZONE is a multiple of PASSES_PER_SEC or a factor of 60
        g.zone_update_timer = 0
        _age_zones(g)
    _reset_queued(g)


def _age_zones(g: GameWorld) -> None:
    """A minute older, each zone that resets; one at its lifespan is queued (and marked, so it's queued once)."""
    for zone in g.zones.all():
        if zone.age < zone.lifespan and zone.reset_mode:
            zone.age += 1
        if zone.age >= zone.lifespan and zone.age < ZO_DEAD and zone.reset_mode:
            g.reset_q.append(zone.number)
            zone.age = ZO_DEAD


def _reset_queued(g: GameWorld) -> None:
    """The first queued zone that resets whoever is in it (mode 2), or is empty, is reset and leaves the queue (one
    that has gone since it was queued just leaves it)."""
    for n, number in enumerate(g.reset_q):
        zone = g.zone(number)
        if zone is not None and zone.reset_mode != 2 and not is_empty(g, zone):
            continue
        del g.reset_q[n]
        if zone is not None:
            zone.reset()
            said = "Auto zone reset: {} (Zone {:d})"
            mudlog(g, LogLevel.COMPLETE, AdminLevel.GOD, False, said, zone.name, zone.number)
        return


def is_empty(g: GameWorld, zone_nr: Zone | None) -> bool:
    """For zone_update() and the random triggers: whether the zone is free of players (an immortal with nohassle on
    doesn't count; one with it off counts as present, added for testing zone reset triggers - Welcor)."""
    for i in g.each_connection():
        if i.state != ConnectionState.PLAYING:
            continue
        ch = i.character
        assert ch is not None
        if ch.in_room is None:
            continue
        r = g.room(ch.in_room)
        if (r.zone if r is not None else None) is not zone_nr:
            continue
        if ch.is_npc():
            continue  # immortal switched into a mob
        if ch.admlevel >= AdminLevel.IMMORTAL and has_flag(ch, PrefFlag.NOHASSLE):
            continue
        return False
    return True


# ---- before and after a reset ----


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
    mud_log("Special Reset: zone {:d}: Resetting Gauntlet", RESET_GAUNTLET)
    gauntlet_players = sum(g.players_in_room(vroom) for vroom, _ in _GAUNTLET_MOBS)
    if gauntlet_players == 0:
        mud_log("Special Reset: zone {:d}: No players in Gauntlet - executing normal reset", RESET_GAUNTLET)
        return PERFORM_NORMAL_RESET

    mud_log("Special Reset: zone {:d}: {:d} players in Gauntlet - special reset only", RESET_GAUNTLET, gauntlet_players)
    for vroom, vmob in _GAUNTLET_MOBS:
        # its mob gone from a room with no players in it: the mob comes back
        if (
            not g.mob_in_room(vmob, vroom)
            and g.players_in_room(vroom) == 0
            and vmob != mob_vnum(0)
            and vroom != room_vnum(0)
        ):
            mob = g.read_mobile(vmob)
            if mob is not None:
                char_to_room(mob, vroom)
                said = "Special Reset: zone {:d}: Gauntlet mob reset ({:d}, {})"
                mud_log(said, RESET_GAUNTLET, vmob, mob.display_name())
    return BLOCK_NORMAL_RESET


# ---- a zone's reset ----


def reset_zone(zone: Zone) -> None:
    """Zone.reset(): unless the zone blocks it, its commands, then its rooms; its age back to 0 either way."""
    g = zone.world
    if pre_reset(g, zone.number) != PERFORM_NORMAL_RESET:
        zone.age = 0  # even if reset is blocked, age should be reset
        post_reset(zone.number)
        return

    run = _ResetRun(zone)
    for cmd in zone.cmd:
        letter = chr(cmd.command.code)
        if letter == "S":
            break
        if cmd.if_flag and not run.last_cmd and not run.mob_load and not run.obj_load:
            continue
        if not cmd.if_flag:
            run.mob_load = False
            run.obj_load = False
        _COMMANDS.get(letter, _unknown)(run, cmd)

    zone.age = 0
    for v in range(zone.bot, zone.top + 1):
        room = g.room(room_vnum(v))
        if room is not None:
            for step in _ROOM_RESETS:
                step(room)
    post_reset(zone.number)


@dataclass(slots=True, eq=False)
class _ResetRun:
    """A reset's state from one command to the next."""

    zone: Zone
    last_cmd: bool = False  # whether the last command did something (a command with its if-flag set needs it)
    mob: Character | None = None  # the last mob read ('G' and 'E' give to it)
    tmob: Character | None = None  # the mob a 'T' or 'V' after it is for
    tobj: Object | None = None  # the object a 'T' or 'V' after it is for
    mob_load: bool = False  # since the last command without its if-flag set: whether a mob was loaded
    obj_load: bool = False  # and an object

    @property
    def g(self) -> GameWorld:
        return self.zone.world

    def error(self, cmd: ResetCommand, message: str) -> None:
        log_zone_error(self.zone, cmd, message)
        self.last_cmd = False

    def disable(self, cmd: ResetCommand, message: str) -> None:
        """A command that can never work: told, and not run again."""
        self.error(cmd, message)
        cmd.command = DISABLED


def log_zone_error(zone: Zone, cmd: ResetCommand, message: str) -> None:
    g = zone.world
    mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "SYSERR: zone file: {}", message)
    offending = "SYSERR: ...offending cmd: '{:c}' cmd in zone #{:d}, line {:d}"
    mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, offending, cmd.command, zone.number, cmd.line)


DISABLED = Char.of("*")


def attach(owner: Character | Object | Room, vnum: int) -> None:
    """A 'T' command's trigger: a new instance of it, last in owner's scripts."""
    g = owner.world
    proto = g.trigger_prototypes.find(trig_vnum(vnum))
    if proto is None:
        raise AssertionError("a reset's trigger that doesn't exist: the C++ adds a null trigger")
    owner.scripts.attach(proto.spawn())


def _chance(run: _ResetRun, cmd: ResetCommand, loaded: int, also: bool = True) -> bool:
    """Whether a load goes ahead: fewer than its limit in the game, `also`, and then its chance (arg5 is the roll it
    must reach). The roll is made last, only if the rest hold."""
    return loaded < cmd.arg2 and also and rand_number(run.g, 1, 100) >= cmd.arg5


def _disabled(run: _ResetRun, cmd: ResetCommand) -> None:
    """'*': does nothing."""
    run.last_cmd = False


def _load_mob(run: _ResetRun, cmd: ResetCommand) -> None:
    """'M': a mob into a room, unless the room already has as many of it as arg4 allows (0: any number)."""
    g = run.g
    index = g.mob_prototypes.find(mob_vnum(cmd.arg1))
    assert index is not None
    if not _chance(run, cmd, index.number):
        run.last_cmd = False
        run.tobj = None
        return
    mob = g.read_mobile(mob_vnum(cmd.arg1))
    assert mob is not None
    run.mob = mob
    # Those of this vnum that were loaded in this room, counted only if the room has a limit
    room_max = 0
    if cmd.arg4 > 0:
        home = room_vnum(cmd.arg3)
        room_max = sum(1 for _, i in g.characters.visit() if i.hometown == home and i.mob_vnum() == mob.mob_vnum())
    char_to_room(mob, room_vnum(cmd.arg3))
    if room_max and room_max >= cmd.arg4:  # (the C++'s break skips the tobj = nullptr below)
        mob.extract()
        finish_extractions(g)
        return
    mob.hometown = vnum_or_none(room_vnum, cmd.arg3)  # its load room, for the limit
    events.load(mob)
    run.tmob = mob
    run.last_cmd = True
    run.mob_load = True
    run.tobj = None


def _load_obj(run: _ResetRun, cmd: ResetCommand) -> None:
    """'O': an object into a room (unless the room already has as many of it as arg4 allows), or, with no room
    (arg3 NO_ARG), nowhere."""
    g = run.g
    oindex = g.obj_proto(obj_vnum(cmd.arg1))
    assert oindex is not None
    if not _chance(run, cmd, oindex.number):
        run.last_cmd = False
        run.tmob = None
        return
    obj = g.read_object(obj_vnum(cmd.arg1))
    assert obj is not None
    if cmd.arg3 == NO_ARG:
        obj.add_unique_id()
        obj.in_room = None
        run.last_cmd = True
        run.tobj = obj
        run.obj_load = True
        run.tmob = None
        return
    # The C++ goes through every object in the world, counting those of this vnum that were loaded here or are here,
    # but then skips any that aren't here ("For objects, lets not count them if they've been removed from the room.
    # We'll let max_in_mud will handle those."). What it counts is the room's contents of this vnum, so those are what
    # is counted (the same number, far faster). Only if the room has a limit.
    room_max = 0
    if cmd.arg4 > 0:
        vnum = obj.item_number
        room_max = sum(1 for k in g.room_contents(room_vnum(cmd.arg3)) if k.item_number == vnum)
    obj.add_unique_id()
    obj_to_room(obj, room_vnum(cmd.arg3))
    if room_max and room_max >= cmd.arg4:  # (the C++'s break skips the tmob = nullptr below)
        obj.extract()
        return
    obj.room_loaded = vnum_or_none(room_vnum, cmd.arg3)  # its load room, for the limit
    run.last_cmd = True
    run.tobj = obj if events.load(obj) else None
    run.obj_load = True
    run.tmob = None


def _put_obj(run: _ResetRun, cmd: ResetCommand) -> None:
    """'P': an object into another (the first of its vnum in the game), after an object was loaded."""
    g = run.g
    oindex = g.obj_proto(obj_vnum(cmd.arg1))
    assert oindex is not None
    if not _chance(run, cmd, oindex.number, run.obj_load):
        run.last_cmd = False
        run.tmob = None
        return
    obj = g.read_object(obj_vnum(cmd.arg1))
    assert obj is not None
    obj_to = get_obj_num(g, obj_vnum(cmd.arg3))
    if obj_to is None:  # (the C++'s break skips the tmob = nullptr below)
        run.disable(cmd, "target obj not found, command disabled")
        return
    obj.add_unique_id()
    obj_to.inventory.add(obj)
    run.last_cmd = True
    run.tobj = obj if events.load(obj) else None
    run.tmob = None


def _give_obj(run: _ResetRun, cmd: ResetCommand) -> None:
    """'G': an object to the last mob read, after a mob was loaded (randomized, unless the mob keeps a shop)."""
    g, mob = run.g, run.mob
    if mob is None:
        run.disable(cmd, "attempt to give obj to non-existant mob, command disabled")
        return
    oindex = g.obj_proto(obj_vnum(cmd.arg1))
    assert oindex is not None
    if not _chance(run, cmd, oindex.number, run.mob_load):
        run.last_cmd = False
        run.tmob = None
        return
    obj = g.read_object(obj_vnum(cmd.arg1))
    assert obj is not None
    obj.add_unique_id()
    mob.inventory.add(obj)
    if mob.special_procedure() is not shop_keeper:
        obj.randomize()
    run.last_cmd = True
    run.tobj = obj if events.load(obj) else None
    run.tmob = None


def _equip_obj(run: _ResetRun, cmd: ResetCommand) -> None:
    """'E': an object worn by the last mob read (in its hands, if its wear trigger says no), after a mob was loaded."""
    g, mob = run.g, run.mob
    if mob is None:
        run.disable(cmd, "trying to equip non-existant mob, command disabled")
        return
    oindex = g.obj_proto(obj_vnum(cmd.arg1))
    assert oindex is not None
    if not _chance(run, cmd, oindex.number, run.mob_load):
        run.last_cmd = False
        run.tmob = None
        return
    slot = WearSlot.by_id(cmd.arg3)
    if slot is None:
        run.error(cmd, "invalid equipment pos number")
    else:
        obj = g.read_object(obj_vnum(cmd.arg1))
        assert obj is not None
        obj.add_unique_id()
        obj.in_room = mob.in_room
        run.tobj = None
        if events.load(obj):
            obj_id = obj.id
            if events.wear(obj, mob, slot):
                obj.in_room = None
                mob.equipment.equip(obj, slot)
                run.tobj = obj
            elif (kept := g.object_by_id(obj_id)) is not None:  # object_wear also says no if it was purged
                mob.inventory.add(kept)
                run.tobj = kept
        run.last_cmd = True
    run.tmob = None


def _remove_obj(run: _ResetRun, cmd: ResetCommand) -> None:
    """'R': the first object of a vnum taken from a room."""
    g = run.g
    r = g.room(room_vnum(cmd.arg1))
    gone = get_obj_in_list_num(g, obj_vnum(cmd.arg2), r.contents) if r is not None else None
    if gone is not None:
        gone.extract()
    run.last_cmd = True
    run.tmob = None
    run.tobj = None


# A door's state, by arg3: (closed, locked)
_DOOR_STATES = {0: (False, False), 1: (True, False), 2: (True, True)}


def _set_door(run: _ResetRun, cmd: ResetCommand) -> None:
    """'D': a door open, closed, or closed and locked."""
    way = Direction.by_id(cmd.arg2)
    door = room_get_dir_option(run.g, room_vnum(cmd.arg1), way) if way is not None else None
    if door is None:
        run.disable(cmd, "door does not exist, command disabled")
    elif cmd.arg3 in _DOOR_STATES:
        closed, locked = _DOOR_STATES[cmd.arg3]
        set_flag(door, ExitFlag.CLOSED, closed)
        set_flag(door, ExitFlag.LOCKED, locked)
    run.last_cmd = True
    run.tmob = None
    run.tobj = None


def _attach_trigger(run: _ResetRun, cmd: ResetCommand) -> None:
    """'T': a trigger for the mob or object just loaded, or for a room."""
    if cmd.arg1 == ScriptType.MOB.id and run.tmob is not None:
        attach(run.tmob, cmd.arg2)
        run.last_cmd = True
    elif cmd.arg1 == ScriptType.OBJECT.id and run.tobj is not None:
        attach(run.tobj, cmd.arg2)
        run.last_cmd = True
    elif cmd.arg1 == ScriptType.ROOM.id:
        room = run.g.room(room_vnum(cmd.arg3))
        if room is None:
            run.error(cmd, "Invalid room number in trigger assignment")
            raise AssertionError("a trigger for a room that doesn't exist: the C++ dereferences null")
        attach(room, cmd.arg2)
        run.last_cmd = True


def _set_variable(run: _ResetRun, cmd: ResetCommand) -> None:
    """'V': a global variable for the script of the mob or object just loaded, or of a room."""
    if cmd.arg1 == ScriptType.MOB.id and run.tmob is not None:
        if run.tmob.script is None:
            run.error(cmd, "Attempt to give variable to scriptless mobile")
        else:
            run.tmob.script.global_vars.set(cmd.sarg1, cmd.sarg2, cmd.arg3)
        run.last_cmd = True
    elif cmd.arg1 == ScriptType.OBJECT.id and run.tobj is not None:
        if run.tobj.script is None:
            run.error(cmd, "Attempt to give variable to scriptless object")
        else:
            run.tobj.script.global_vars.set(cmd.sarg1, cmd.sarg2, cmd.arg3)
        run.last_cmd = True
    elif cmd.arg1 == ScriptType.ROOM.id:
        room = run.g.room(room_vnum(cmd.arg3))
        if room is None:
            run.error(cmd, "Invalid room number in variable assignment")
            return
        if room.script is None:
            run.error(cmd, "Attempt to give variable to scriptless object")
        else:
            room.script.global_vars.set(cmd.sarg1, cmd.sarg2, cmd.arg2)
        run.last_cmd = True


def _unknown(run: _ResetRun, cmd: ResetCommand) -> None:
    run.disable(cmd, "unknown cmd in reset table; cmd disabled")


# Each reset command, by its letter ('S' ends them; any other letter is disabled as unknown)
_COMMANDS: dict[str, Callable[[_ResetRun, ResetCommand], None]] = {
    "*": _disabled,
    "M": _load_mob,
    "O": _load_obj,
    "P": _put_obj,
    "G": _give_obj,
    "E": _equip_obj,
    "R": _remove_obj,
    "D": _set_door,
    "T": _attach_trigger,
    "V": _set_variable,
}


# ---- what a reset does to each of the zone's rooms ----


def _aura_fades(r: Room) -> None:
    """A regeneration aura has a 2 in 5 chance of fading."""
    g = r.world
    if RoomFlag.AURA in r.room_flags and rand_number(g, 1, 5) >= 4:
        g.send_to_room(r.number, "The aura of regeneration covering the surrounding area disappears.\r\n")
        set_flag(r, RoomFlag.AURA, False)


def _lava_flows(r: Room) -> None:
    """A lava room is always molten."""
    if room_sect(r.world, r.number) == Sector.LAVA:
        r.geffect = 5


def _flood_recedes(r: Room) -> None:
    g = r.world
    if r.geffect < -1:
        g.send_to_room(r.number, "The area loses some of the water flooding it.\r\n")
        r.geffect += 1
    elif r.geffect == -1:
        g.send_to_room(r.number, "The area loses the last of the water flooding it in one large rush.\r\n")
        r.geffect = 0


def _rebuilt(r: Room) -> None:
    """Damage is mended a little: 5 to 10 from 100 up, 1 to 10 from 10 up, less below. (The C++ tests for 50 up, then
    10 up, both with the same mending: L16, kept, as nothing says what a 50 tier was meant to do.)"""
    g = r.world
    if r.dmg <= 0:
        return
    g.send_to_room(r.number, "The area gets rebuilt a little.\r\n")
    if r.dmg >= 100:
        r.dmg -= rand_number(g, 5, 10)
    elif r.dmg >= 10:
        r.dmg -= rand_number(g, 1, 10)
    elif r.dmg > 1:
        r.dmg -= rand_number(g, 1, r.dmg)
    else:
        r.dmg -= 1


def _lava_cools(r: Room) -> None:
    """Lava left outside a lava room cools to rock: a 1 in 4 chance in the open; under water, a 1 in 2 chance (rolled
    only once the first chance is lost)."""
    g = r.world
    lava_room = room_sect(g, r.number) == Sector.LAVA
    sunken = r.geffect < 0 or room_sect(g, r.number) == Sector.UNDERWATER
    if r.geffect >= 1 and rand_number(g, 1, 4) == 4 and not sunken and not lava_room:
        g.send_to_room(r.number, "The lava has cooled and become solid rock.\r\n")
        r.geffect = 0
    elif r.geffect >= 1 and rand_number(g, 1, 2) == 2 and sunken and not lava_room:
        g.send_to_room(r.number, "The water has cooled the lava and it has become solid rock.\r\n")
        r.geffect = 0


# In the order a reset does them to each room (its reset triggers first)
_ROOM_RESETS: tuple[Callable[[Room], None], ...] = (
    events.reset,
    _aura_fades,
    _lava_flows,
    _flood_recedes,
    _rebuilt,
    _lava_cools,
)
