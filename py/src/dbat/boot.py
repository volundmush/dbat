"""Booting the game, as libs/dbat/src/db/db.cpp: the order everything loads in. Ported a step at a time (P2); the
steps not ported yet are listed where they go, so the order stays the C++'s."""

from __future__ import annotations

from dbat.commands.socials import create_command_list
from dbat.consts import (
    LIB_PLROBJS,
    AdminLevel,
    Direction,
    LogLevel,
    Sky,
    Sun,
    auto_pwipe,
)
from dbat.entities.areas import wake_tiles
from dbat.entities.location import NOWHERE, GridKind
from dbat.entities.objects import init_obj_unique_hash
from dbat.entities.resets import missing_from
from dbat.load_error import LoadError
from dbat.storage.boards import init_boards
from dbat.storage.etc import load_assemblies, load_bans, load_disabled, load_invalid_names, load_mail, read_time
from dbat.storage.paths import ensure_directory
from dbat.storage.players import load_index
from dbat.storage.rent import clean_all
from dbat.storage.save_rooms import boot_save_rooms
from dbat.storage.structures import load_structures
from dbat.storage.text import load_context_help, load_help, load_levels, load_socials, load_text_pages
from dbat.storage.world import (
    load_areas,
    load_content,
    load_landing_sites,
    load_named_places,
    load_prototypes,
    load_zones,
)
from dbat.structs import GameWorld
from dbat.systems.guild import assign_the_guilds
from dbat.systems.player_index import clean_pfiles
from dbat.systems.shenron import load_shadow_dragons
from dbat.systems.shop import assign_the_shopkeepers
from dbat.systems.spec_assign import assign_mobiles, assign_objects, assign_rooms
from dbat.systems.time import mud_time_passed
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import dice

__all__ = ["boot_db", "boot_world", "check_resets", "check_start_rooms", "renum_world", "reset_time"]


def boot_db(g: GameWorld, *, stop_at_first_reset: bool = False) -> None:
    """Loads the game, in the C++'s order, and resets every zone; LoadError if a file can't be loaded (the C++ logs
    it and exits). stop_at_first_reset is for the harness: it stops where tools/py_ref.sh's file I/O reference (P2)
    stops, with everything loaded and nothing reset yet."""
    mud_log("Boot db -- BEGIN.")
    mud_log("Resetting the game time:")
    reset_time(g)

    mud_log("Reading news, credits, help, ihelp, bground, info & motds.")
    load_text_pages(g)

    mud_log("Loading spell definitions.")  # (they are dbat.skills' enums now: the log line is kept)
    mud_log("Loading feats.")
    from dbat.systems.feats import assign_feats

    assign_feats(g)

    boot_world(g)

    mud_log("Loading help entries.")
    load_help(g)

    mud_log("Setting up context sensitive help system for OLC")
    load_context_help(g)

    mud_log("Generating player index.")
    load_index(g)
    if g.ERAPLAYERS <= 0:
        g.ERAPLAYERS = g.top_of_p_table + 1

    ensure_directory(LIB_PLROBJS + "CRASH")

    mud_log("Booting mail system.")
    if not load_mail(g):
        mud_log("    Mail boot failed -- Mail system disabled")
        g.no_mail = 1

    if auto_pwipe:
        mud_log("Cleaning out inactive players.")
        clean_pfiles(g)

    mud_log("Loading social messages.")
    load_socials(g)

    mud_log("Building command list.")
    create_command_list(g)

    mud_log("Assigning function pointers:")
    if not g.no_specials:
        mud_log("   Mobiles.")
        assign_mobiles(g)
        mud_log("   Shopkeepers.")
        assign_the_shopkeepers(g)
        mud_log("   Objects.")
        assign_objects(g)
        mud_log("   Rooms.")
        assign_rooms(g)
        mud_log("   Guildmasters.")
        assign_the_guilds(g)

    mud_log("Init Object Unique Hash")
    init_obj_unique_hash(g)

    mud_log("Booting assembled objects.")
    load_assemblies(g)

    mud_log("Sorting command list and spells.")  # (the command table sorts itself)
    # sort_spells, sort_feats: with the spells (P5)

    mud_log("Booting boards system.")
    init_boards(g)

    mud_log("Reading banned site and invalid-name list.")
    load_bans(g)
    load_invalid_names(g)

    if not g.no_rent_check:
        mud_log("Deleting timed-out crash and rent files:")
        clean_all(g)
        mud_log("   Done.")

    # Moved here so the object limit code works. -gg 6/24/98
    if not g.mini_mud:
        mud_log("Loading Save Rooms.")
        boot_save_rooms(g)

    mud_log("Loading Structures and Vehicles.")
    try:
        load_structures(g, GridKind.STRUCTURE)
        load_structures(g, GridKind.VEHICLE)
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}")
        raise SystemExit(1) from None
    for grid in (*g.areas.values(), *g.structures.values(), *g.vehicles.values()):
        wake_tiles(grid)  # (their tiles with triggers, as a room's are there from the start)

    if stop_at_first_reset:
        return

    for i in g.zones.all():
        span = f"rooms {i.numbers.bot}-{i.numbers.top}" if i.numbers is not None else "no numbers"
        mud_log(f"Resetting #{i.number}: {i.name} ({span}).")
        i.reset()

    g.reset_q.clear()

    g.boot_time = g.now()

    mud_log("Boot db -- DONE.")


def reset_time(g: GameWorld) -> None:
    """The game's time and weather, from etc/time and the clock."""
    beginning_of_time = read_time(g, 0)
    if g.dballtime == 0:
        g.dballtime = 604800
    if beginning_of_time == 0:
        beginning_of_time = 650336715
    g.time_info = mud_time_passed(g.now(), beginning_of_time)

    hours = g.time_info.hours
    w = g.weather_info
    if hours <= 4:
        w.sunlight = Sun.DARK
    elif hours == 5:
        w.sunlight = Sun.RISE
    elif hours <= 20:
        w.sunlight = Sun.LIGHT
    elif hours == 21:
        w.sunlight = Sun.SET
    else:
        w.sunlight = Sun.DARK
    mud_log(f"   Current Gametime: {g.time_info.hours}H {g.time_info.day}D {g.time_info.month}M {g.time_info.year}Y.")

    w.pressure = 960
    if 7 <= g.time_info.month <= 12:
        w.pressure += dice(g, 1, 50)
    else:
        w.pressure += dice(g, 1, 80)
    w.change = 0
    if w.pressure <= 980:
        w.sky = Sky.LIGHTNING
    elif w.pressure <= 1000:
        w.sky = Sky.RAINING
    elif w.pressure <= 1020:
        w.sky = Sky.CLOUDY
    else:
        w.sky = Sky.CLOUDLESS


def boot_world(g: GameWorld) -> None:
    """Loads the world's files; LoadError if one can't be."""
    mud_log("Loading level tables.")
    load_levels(g)

    mud_log("Loading triggers.")
    load_content(g, "triggers")

    mud_log("Loading zones and rooms.")
    load_zones(g)
    load_areas(g)
    load_landing_sites(g)
    load_named_places(g)
    load_prototypes(g, GridKind.STRUCTURE)
    load_prototypes(g, GridKind.VEHICLE)

    mud_log("Checking exits.")
    renum_world(g)

    mud_log("Checking start rooms.")
    check_start_rooms(g)

    mud_log("Loading mobs.")
    load_content(g, "mobs")

    mud_log("Loading objs.")
    load_content(g, "objects")

    mud_log("Checking resets.")
    check_resets(g)

    mud_log("Loading disabled commands list...")
    load_disabled(g)

    if not g.no_specials:
        mud_log("Loading shops.")
        load_content(g, "shops")

        mud_log("Loading guild masters.")
        load_content(g, "guilds")
    if g.SELFISHMETER >= 10:
        mud_log("Loading Shadow Dragons.")
        load_shadow_dragons(g)


def check_start_rooms(g: GameWorld) -> None:
    rooms = g.config_info.room_nums
    g.r_mortal_start_room = rooms.mortal_start_room
    if not g.r_mortal_start_room.exists():
        mud_log("SYSERR:  Mortal start room does not exist.  Change mortal_start_room in lib/etc/config.")
        g.r_mortal_start_room = g.at(0)  # The Void
    g.r_immort_start_room = rooms.immort_start_room
    if not g.r_immort_start_room.exists():
        if not g.mini_mud:
            mud_log("SYSERR:  Warning: Immort start room does not exist.  Change immort_start_room in /lib/etc/config.")
        g.r_immort_start_room = g.r_mortal_start_room
    g.r_frozen_start_room = rooms.frozen_start_room
    if not g.r_frozen_start_room.exists():
        if not g.mini_mud:
            mud_log("SYSERR:  Warning: Frozen start room does not exist.  Change frozen_start_room in /lib/etc/config.")
        g.r_frozen_start_room = g.r_mortal_start_room


def renum_world(g: GameWorld) -> None:
    """Exits to rooms that don't exist lead nowhere."""
    for _, room in g.rooms.visit():
        for door in Direction:
            exit_ = room.exit(door)
            if exit_ is not None and exit_.to_room and not exit_.to_room.exists():
                exit_.to_room = NOWHERE


def check_resets(g: GameWorld) -> None:
    """Logs every entry in a room's resets for something that doesn't exist: resets pass over those."""
    if g.mini_mud:
        return
    for zone in g.zones.all():
        for room in zone.rooms():
            for missing in missing_from(g, room.resets, room):
                text = f"SYSERR: zone #{zone.number}'s resets: room #{room.number}: {missing}"
                mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, text)
    for number in sorted(g.areas):
        area = g.areas[number]
        for at in sorted(area.overrides):
            resets = area.overrides[at].resets
            tile = area.tile(at) if resets else None
            for missing in missing_from(g, resets, tile) if tile is not None else ():
                text = f"SYSERR: Area #{number}'s resets: tile {at}: {missing}"
                mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, text)
    for shelf in (g.structure_prototypes, g.vehicle_prototypes):
        for number in sorted(shelf):
            p = shelf[number]
            for at in sorted(p.overrides):
                for missing in missing_from(g, p.overrides[at].resets):
                    text = f"SYSERR: {p.key}'s resets: tile {at}: {missing}"
                    mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, text)
