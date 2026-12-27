"""Zone resets, as libs/dbat/src/db/reset.cpp: zone_update() (the heartbeat's: zones age, and are queued and reset),
and Zone.reset()'s reset_zone(): each of its rooms' resets (entities/resets.py), then what a reset does to every room
(_ROOM_RESETS).

What an entry loads is made only if there are fewer of it than its limit, and its roll succeeds; what follows from it
is done only if it was loaded. All of it rolls the one random generator, so its order is part of the game."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING

from dbat.consts import (
    BLOCK_NORMAL_RESET,
    NUM_GAUNTLET_ROOMS,
    PASSES_PER_SEC,
    PERFORM_NORMAL_RESET,
    RESET_GAUNTLET,
    AdminLevel,
    ConnectionState,
    ExitFlag,
    LogLevel,
    PrefFlag,
    RoomFlag,
    Sector,
)
from dbat.dg import events
from dbat.entities import Character, Object, Room, Zone
from dbat.entities.extract import finish_extractions
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.location import NOWHERE
from dbat.entities.resets import (
    AttachTrigger,
    DoorState,
    GiveObject,
    LoadMob,
    LoadObject,
    PutObject,
    RemoveObject,
    Reset,
    SetDoor,
    SetVariable,
    WearObject,
)
from dbat.structs import GameWorld
from dbat.systems.search import get_obj_in_list_num
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.vnum import mob_vnum, room_vnum, zone_vnum
lazy from dbat.systems.spec_procs import shop_keeper

if TYPE_CHECKING:
    from dbat.entities.areas import Tile
    from dbat.entities.place import Place
    from dbat.entities.structures import Structure

__all__ = [
    "ZO_DEAD",
    "furnish",
    "is_empty",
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
            said = f"Auto zone reset: {zone.name} (Zone {zone.number})"
            mudlog(g, LogLevel.COMPLETE, AdminLevel.GOD, False, said)
        return


def is_empty(g: GameWorld, zone_nr: Zone | None) -> bool:
    """For zone_update() and the random triggers: whether the zone is free of players (an immortal with nohassle on
    doesn't count; one with it off counts as present, added for testing zone reset triggers - Welcor)."""
    for i in g.each_connection():
        if i.state != ConnectionState.PLAYING:
            continue
        ch = i.character
        assert ch is not None
        if not ch.location:
            continue
        if ch.location.zone is not zone_nr:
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
    mud_log(f"Special Reset: zone {RESET_GAUNTLET}: Resetting Gauntlet")
    gauntlet_players = sum(g.at(vroom).playing_count() for vroom, _ in _GAUNTLET_MOBS)
    if gauntlet_players == 0:
        mud_log(f"Special Reset: zone {RESET_GAUNTLET}: No players in Gauntlet - executing normal reset")
        return PERFORM_NORMAL_RESET

    mud_log(f"Special Reset: zone {RESET_GAUNTLET}: {gauntlet_players} players in Gauntlet - special reset only")
    for vroom, vmob in _GAUNTLET_MOBS:
        # its mob gone from a room with no players in it: the mob comes back
        if (
            not g.at(vroom).has_mob(vmob)
            and g.at(vroom).playing_count() == 0
            and vmob != mob_vnum(0)
            and vroom != room_vnum(0)
        ):
            mob = g.read_mobile(vmob)
            if mob is not None:
                mob.put_at(g.at(vroom))
                mud_log(f"Special Reset: zone {RESET_GAUNTLET}: Gauntlet mob reset ({vmob}, {mob.display_name()})")
    return BLOCK_NORMAL_RESET


# ---- a zone's reset ----


def reset_zone(zone: Zone) -> None:
    """Zone.reset(): unless the zone blocks it, its rooms' resets and its Areas' tiles', then its rooms, then its tiles'
    reset triggers; its age back to 0 either way."""
    g = zone.world
    if pre_reset(g, zone.number) != PERFORM_NORMAL_RESET:
        zone.age = 0  # even if reset is blocked, age should be reset
        post_reset(zone.number)
        return

    for room in zone.rooms():
        for reset in room.resets:
            _run_in_room(room, reset)
    for tile, resets in _tiles_to_reset(zone):
        for reset in resets:
            _run_in_room(tile, reset)

    zone.age = 0
    for room in zone.rooms():
        for step in _ROOM_RESETS:
            step(room)
    for tile in _scripted_tiles(zone):
        events.reset(tile)
    post_reset(zone.number)


def _tiles_to_reset(zone: Zone) -> Iterator[tuple[Tile, list[Reset]]]:
    """The zone's Areas' tiles with resets, and theirs: by Area number, then coordinates."""
    g = zone.world
    for number in sorted(g.areas):
        area = g.areas[number]
        if area.zone_number != zone.number:
            continue
        for at in sorted(area.overrides):
            resets = area.overrides[at].resets
            if resets and (tile := area.tile(at)) is not None:
                yield tile, resets


def _scripted_tiles(zone: Zone) -> list[Tile]:
    """The zone's Areas' tiles in play with scripts, for their reset triggers: by Area number, then coordinates."""
    g = zone.world
    areas = [g.areas[number] for number in sorted(g.areas) if g.areas[number].zone_number == zone.number]
    return [area.tiles[at] for area in areas for at in sorted(area.tiles) if area.tiles[at].script is not None]


def furnish(s: Structure) -> None:
    """What its layout's tiles' resets put there, then its tiles' reset triggers, run once, as it is made: by
    coordinates."""
    layout = s.layout
    if layout is None:
        return
    for at in sorted(layout.overrides):
        resets = layout.overrides[at].resets
        if resets and (tile := s.tile(at)) is not None:
            for reset in resets:
                _run_in_room(tile, reset)
    for tile in [s.tiles[at] for at in sorted(s.tiles) if s.tiles[at].script is not None]:
        events.reset(tile)


def _run_in_room(room: Place, reset: Reset) -> None:
    """An entry of the room's (or tile's) own list, or a mob or object that follows from another of them."""
    match reset:
        case LoadMob():
            _load_mob(room, reset)
        case LoadObject():
            _load_object(room, reset)
        case SetDoor():
            _set_door(room, reset)
        case RemoveObject():
            gone = get_obj_in_list_num(room.world, reset.obj, room.contents)
            if gone is not None:
                gone.extract()
        case AttachTrigger() | SetVariable():
            _script(room, reset)
        case GiveObject() | WearObject() | PutObject():
            raise AssertionError("an object to carry, wear or put in something, with nothing it follows from")


def _wanted(g: GameWorld, loaded: int, limit: int, miss: int) -> bool:
    """Whether a load goes ahead: fewer than its limit in the game, and then its roll (made only if the limit holds)."""
    return loaded < limit and rand_number(g, 1, 100) >= miss


def _load_mob(room: Place, reset: LoadMob) -> None:
    """A mob into the room, unless as many of it as its room limit, loaded here, are alive."""
    g = room.world
    proto = g.mob_proto(reset.mob)
    if proto is None or not _wanted(g, proto.number, reset.limit, reset.miss):
        return
    mob = g.read_mobile(reset.mob)
    assert mob is not None
    here = room.location
    full = reset.room_limit > 0 and reset.room_limit <= sum(  # (by number: this asks it of everyone, often)
        1 for _, i in g.characters.visit() if i.hometown == here and i.mob_vnum() == reset.mob
    )
    mob.put_at(here)
    if full:
        mob.extract()
        finish_extractions(g)
        return
    mob.hometown = here  # its load room, for the limit
    events.load(mob)
    for after in reset.then:
        match after:
            case GiveObject():
                _give_object(mob, after)
            case WearObject():
                _wear_object(mob, after)
            case AttachTrigger() | SetVariable():
                _script(mob, after)
            case _:
                _run_in_room(room, after)


def _load_object(room: Place, reset: LoadObject) -> None:
    """An object onto the floor, unless as many of it as its room limit lie here."""
    g = room.world
    proto = g.obj_proto(reset.obj)
    if proto is None or not _wanted(g, proto.number, reset.limit, reset.miss):
        return
    obj = g.read_object(reset.obj)
    assert obj is not None
    full = reset.room_limit > 0 and reset.room_limit <= sum(1 for k in room.inventory if k.item_number == reset.obj)
    obj.add_unique_id()
    obj.put_at(room.location)
    if full:
        obj.extract()
        return
    obj.room_loaded = room.location  # its load room, for the limit
    _object_loaded(obj, reset.then, room)


def _object_loaded(obj: Object, then: list[Reset], room: Place | None) -> None:
    """obj's load triggers, and then, unless they purged it, what follows from it (a mob or object into the room, if
    it's one that lies there)."""
    if not events.load(obj):
        return
    for after in then:
        match after:
            case PutObject():
                _put_object(obj, after)
            case AttachTrigger() | SetVariable():
                _script(obj, after)
            case _:
                assert room is not None, "what only a room can be given follows from an object that isn't in one"
                _run_in_room(room, after)


def _made(g: GameWorld, reset: GiveObject | WearObject | PutObject) -> Object | None:
    """The entry's object, if it is to be loaded."""
    proto = g.obj_proto(reset.obj)
    if proto is None or not _wanted(g, proto.number, reset.limit, reset.miss):
        return None
    obj = g.read_object(reset.obj)
    assert obj is not None
    obj.add_unique_id()
    return obj


def _put_object(container: Object, reset: PutObject) -> None:
    obj = _made(container.world, reset)
    if obj is not None:
        container.inventory.add(obj)
        _object_loaded(obj, reset.then, None)


def _give_object(mob: Character, reset: GiveObject) -> None:
    """An object the mob carries (randomized, unless the mob keeps a shop)."""
    obj = _made(mob.world, reset)
    if obj is not None:
        mob.inventory.add(obj)
        if mob.special_procedure() is not shop_keeper:
            obj.randomize()
        _object_loaded(obj, reset.then, None)


def _wear_object(mob: Character, reset: WearObject) -> None:
    """An object the mob wears; in its hands, if its wear trigger says no."""
    g = mob.world
    obj = _made(g, reset)
    if obj is None:
        return
    obj.location = mob.location
    if not events.load(obj):
        return
    obj_id = obj.id
    if events.wear(obj, mob, reset.slot):
        obj.location = NOWHERE
        mob.equipment.equip(obj, reset.slot)
    elif (kept := g.object_by_id(obj_id)) is not None:  # the trigger can also have purged it
        mob.inventory.add(kept)
        obj = kept
    else:
        return
    for after in reset.then:
        match after:
            case PutObject():
                _put_object(obj, after)
            case AttachTrigger() | SetVariable():
                _script(obj, after)
            case _:
                raise AssertionError("what only a room can be given follows from something worn")


def _set_door(room: Place, reset: SetDoor) -> None:
    door = room.exit(reset.way)
    if door is not None:
        set_flag(door, ExitFlag.CLOSED, reset.state is not DoorState.OPEN)
        set_flag(door, ExitFlag.LOCKED, reset.state is DoorState.LOCKED)


def _script(owner: Character | Object | Place, reset: AttachTrigger | SetVariable) -> None:
    """A trigger (a new instance of it, last in owner's scripts), or a global variable, if owner has scripts."""
    if isinstance(reset, AttachTrigger):
        proto = owner.world.trigger_prototypes.find(reset.trigger)
        if proto is not None:
            owner.scripts.attach(proto.spawn())
    elif owner.script is not None:
        owner.script.global_vars.set(reset.name, reset.value, reset.context)


# ---- what a reset does to each of the zone's rooms ----


def _aura_fades(r: Room) -> None:
    """A regeneration aura has a 2 in 5 chance of fading."""
    g = r.world
    if RoomFlag.AURA in r.room_flags and rand_number(g, 1, 5) >= 4:
        r.location.send("The aura of regeneration covering the surrounding area disappears.\r\n")
        set_flag(r, RoomFlag.AURA, False)


def _lava_flows(r: Room) -> None:
    """A lava room is always molten."""
    if r.sector_type == Sector.LAVA:
        r.geffect = 5


def _flood_recedes(r: Room) -> None:
    if r.geffect < -1:
        r.location.send("The area loses some of the water flooding it.\r\n")
        r.geffect += 1
    elif r.geffect == -1:
        r.location.send("The area loses the last of the water flooding it in one large rush.\r\n")
        r.geffect = 0


def _rebuilt(r: Room) -> None:
    """Damage is mended a little: 5 to 10 from 100 up, 3 to 10 from 50 up, 1 to 10 from 10 up, less below."""
    g = r.world
    if r.dmg <= 0:
        return
    r.location.send("The area gets rebuilt a little.\r\n")
    if r.dmg >= 100:
        r.dmg -= rand_number(g, 5, 10)
    elif r.dmg >= 50:
        r.dmg -= rand_number(g, 3, 10)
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
    lava_room = r.sector_type == Sector.LAVA
    sunken = r.geffect < 0 or r.sector_type == Sector.UNDERWATER
    if r.geffect >= 1 and rand_number(g, 1, 4) == 4 and not sunken and not lava_room:
        r.location.send("The lava has cooled and become solid rock.\r\n")
        r.geffect = 0
    elif r.geffect >= 1 and rand_number(g, 1, 2) == 2 and sunken and not lava_room:
        r.location.send("The water has cooled the lava and it has become solid rock.\r\n")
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
