"""Booting the game, as libs/dbat/src/db/db.cpp: the order everything loads in. Ported a step at a time (P2); the
steps not ported yet are listed where they go, so the order stays the C++'s."""

from __future__ import annotations

from dbat.commands.socials import create_command_list
from dbat.consts import (
    LIB_PLROBJS,
    AdminLevel,
    BootMode,
    Direction,
    LogLevel,
    Sky,
    Sun,
    auto_pwipe,
)
from dbat.entities import Room, Zone
from dbat.entities.objects import init_obj_unique_hash
from dbat.entities.resets import (
    AttachTrigger,
    GiveObject,
    LoadMob,
    LoadObject,
    PutObject,
    RemoveObject,
    SetDoor,
    WearObject,
    each_reset,
)
from dbat.legacy.reset_commands import ResetCommand, to_resets
from dbat.load_error import LoadError
from dbat.storage.boards import init_boards
from dbat.storage.etc import load_assemblies, load_bans, load_disabled, load_invalid_names, load_mail, read_time
from dbat.storage.houses import boot_houses
from dbat.storage.paths import ensure_directory
from dbat.storage.players import load_index
from dbat.storage.rent import clean_all
from dbat.storage.text import load_context_help, load_levels, load_socials, load_text_pages
from dbat.storage.world import boot_index
from dbat.structs import GameWorld
from dbat.systems.guild import assign_the_guilds
from dbat.systems.player_index import clean_pfiles
from dbat.systems.shenron import load_shadow_dragons
from dbat.systems.shop import assign_the_shopkeepers
from dbat.systems.spec_assign import assign_mobiles, assign_objects, assign_rooms
from dbat.systems.time import mud_time_passed
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import dice
from dbat.vnum import room_vnum

__all__ = ["boot_db", "boot_world", "check_start_rooms", "give_commands", "place_resets", "renum_world", "reset_time"]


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
    boot_index(g, BootMode.HLP)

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
        mud_log("Booting houses.")
        try:
            boot_houses(g)
        except LoadError as e:
            mud_log(f"SYSERR: {e.text()}")
            raise SystemExit(1) from None

    if stop_at_first_reset:
        return

    for i in g.zones.all():
        mud_log(f"Resetting #{i.number}: {i.name} (rooms {i.bot}-{i.top}).")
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

    mud_log("Loading zone table.")
    boot_index(g, BootMode.ZON)

    mud_log("Loading triggers and generating index.")
    boot_index(g, BootMode.TRG)

    mud_log("Loading rooms.")
    boot_index(g, BootMode.WLD)

    mud_log("Renumbering rooms.")
    renum_world(g)

    mud_log("Checking start rooms.")
    check_start_rooms(g)

    mud_log("Loading mobs and generating index.")
    boot_index(g, BootMode.MOB)

    mud_log("Loading objs and generating index.")
    boot_index(g, BootMode.OBJ)

    mud_log("Renumbering zone table.")
    place_resets(g)

    mud_log("Loading disabled commands list...")
    load_disabled(g)

    if not g.no_specials:
        mud_log("Loading shops.")
        boot_index(g, BootMode.SHP)

        mud_log("Loading guild masters.")
        boot_index(g, BootMode.GLD)
    if g.SELFISHMETER >= 10:
        mud_log("Loading Shadow Dragons.")
        load_shadow_dragons(g)


def check_start_rooms(g: GameWorld) -> None:
    rooms = g.config_info.room_nums
    g.r_mortal_start_room = rooms.mortal_start_room
    if g.rooms.find(g.r_mortal_start_room) is None:
        mud_log("SYSERR:  Mortal start room does not exist.  Change mortal_start_room in lib/etc/config.")
        g.r_mortal_start_room = room_vnum(0)  # The Void
    g.r_immort_start_room = rooms.immort_start_room
    if g.rooms.find(g.r_immort_start_room) is None:
        if not g.mini_mud:
            mud_log("SYSERR:  Warning: Immort start room does not exist.  Change immort_start_room in /lib/etc/config.")
        g.r_immort_start_room = g.r_mortal_start_room
    g.r_frozen_start_room = rooms.frozen_start_room
    if g.rooms.find(g.r_frozen_start_room) is None:
        if not g.mini_mud:
            mud_log("SYSERR:  Warning: Frozen start room does not exist.  Change frozen_start_room in /lib/etc/config.")
        g.r_frozen_start_room = g.r_mortal_start_room


def renum_world(g: GameWorld) -> None:
    """Exits to rooms that don't exist lead nowhere."""
    for _, room in g.rooms.visit():
        for door in Direction:
            exit_ = room.exit(door)
            if exit_ is not None and exit_.to_room is not None and g.rooms.find(exit_.to_room) is None:
                exit_.to_room = None


def place_resets(g: GameWorld) -> None:
    """The reset commands read from each zone's old file given to its rooms, as their resets."""
    for zone in g.zones.all():
        give_commands(zone, zone.commands_read)
        zone.commands_read = []


def give_commands(zone: Zone, commands: list[ResetCommand]) -> None:
    """These commands added, as resets, to the rooms they name; each that can't be, and each
    entry for something that doesn't exist, is logged."""
    g = zone.world

    def problem(text: str) -> None:
        if not g.mini_mud:
            mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, f"SYSERR: zone #{zone.number}'s resets: {text}")

    made = to_resets(commands, lambda c, why: problem(f"line {c.line}, '{c.command}' {why}"))
    for vnum, resets in made.items():
        room = g.room(vnum)
        if room is None:
            problem(f"there is no room #{vnum}")
            continue
        room.resets += resets
        for missing in missing_from(room):
            problem(f"room #{vnum}: {missing}")


def missing_from(room: Room) -> list[str]:
    """What the room's resets need that doesn't exist: a reset passes over those entries."""
    g = room.world
    out: list[str] = []
    for r, _ in each_reset(room.resets):
        match r:
            case LoadMob() if g.mob_proto(r.mob) is None:
                out.append(f"there is no mob #{r.mob}")
            case LoadObject() | GiveObject() | WearObject() | PutObject() | RemoveObject() if (
                g.obj_proto(r.obj) is None
            ):
                out.append(f"there is no object #{r.obj}")
            case SetDoor() if room.exit(r.way) is None:
                out.append(f"there is no door {r.way.label}")
            case AttachTrigger() if g.trigger_prototypes.find(r.trigger) is None:
                out.append(f"there is no trigger #{r.trigger}")
            case _:
                pass
    return out
