"""Booting the game, as libs/dbat/src/db/db.cpp: the order everything loads in. Ported a step at a time (P2); the
steps not ported yet are listed where they go, so the order stays the C++'s."""

from __future__ import annotations

from dbat.commands.act_social import create_command_list
from dbat.commands.other.dragonballs import load_shadow_dragons
from dbat.consts import (
    ADMLVL_GOD,
    DB_BOOT_GLD,
    DB_BOOT_HLP,
    DB_BOOT_MOB,
    DB_BOOT_OBJ,
    DB_BOOT_SHP,
    DB_BOOT_TRG,
    DB_BOOT_WLD,
    DB_BOOT_ZON,
    LIB_PLROBJS,
    LOG_NRM,
    NO_ARG,
    NUM_OF_DIRS,
    SKY_CLOUDLESS,
    SKY_CLOUDY,
    SKY_LIGHTNING,
    SKY_RAINING,
    SUN_DARK,
    SUN_LIGHT,
    SUN_RISE,
    SUN_SET,
    auto_pwipe,
)
from dbat.db.boards import init_boards
from dbat.db.context_help import boot_context_help
from dbat.db.disabled import load_disabled
from dbat.db.etc.bans import Read_Invalid_List, load_banned
from dbat.db.etc.mail_file import scan_file
from dbat.db.etc.time_file import read_time_file
from dbat.db.house import House_boot
from dbat.db.objsave import update_obj_file
from dbat.db.players.index import build_player_index, clean_pfiles
from dbat.db.reset import reset_zone
from dbat.db.text.levels import load_levels
from dbat.db.text.socials import read_socials
from dbat.db.text.textfiles import load_text_pages
from dbat.db.world.boot import boot_index
from dbat.dg.dg_scripts import find_trigger
from dbat.entities import Zone
from dbat.entities.assemblies import assemblyBootAssemblies
from dbat.entities.game_world import game_now
from dbat.entities.objects import init_obj_unique_hash
from dbat.io.load_error import load_error
from dbat.io.paths import ensure_directory
from dbat.structs import GameWorld
from dbat.systems.guild import assign_the_guilds
from dbat.systems.shop import assign_the_shopkeepers
from dbat.systems.spec_assign import assign_mobiles, assign_objects, assign_rooms
from dbat.systems.time import mud_time_passed
from dbat.util.formatting import Char
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import dice
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum

__all__ = ["boot_db", "boot_world", "check_start_rooms", "renum_world", "renum_zone_table", "reset_time"]


def boot_db(g: GameWorld, *, stop_at_first_reset: bool = False) -> None:
    """Loads the game, in the C++'s order, and resets every zone; load_error if a file can't be loaded (the C++ logs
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
    boot_index(g, DB_BOOT_HLP)

    mud_log("Setting up context sensitive help system for OLC")
    boot_context_help(g)

    mud_log("Generating player index.")
    build_player_index(g)
    if g.ERAPLAYERS <= 0:
        g.ERAPLAYERS = g.top_of_p_table + 1

    ensure_directory(LIB_PLROBJS + "CRASH")

    mud_log("Booting mail system.")
    if not scan_file(g):
        mud_log("    Mail boot failed -- Mail system disabled")
        g.no_mail = 1

    if auto_pwipe:
        mud_log("Cleaning out inactive players.")
        clean_pfiles(g)

    mud_log("Loading social messages.")
    read_socials(g)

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
    assemblyBootAssemblies(g)

    mud_log("Sorting command list and spells.")
    from dbat.commands.informative.help import sort_commands

    sort_commands(g)
    # sort_spells, sort_feats: with the spells (P5)

    mud_log("Booting boards system.")
    init_boards(g)

    mud_log("Reading banned site and invalid-name list.")
    load_banned(g)
    Read_Invalid_List(g)

    if not g.no_rent_check:
        mud_log("Deleting timed-out crash and rent files:")
        update_obj_file(g)
        mud_log("   Done.")

    # Moved here so the object limit code works. -gg 6/24/98
    if not g.mini_mud:
        mud_log("Booting houses.")
        try:
            House_boot(g)
        except load_error as e:
            mud_log("SYSERR: {}", e.text())
            raise SystemExit(1) from None

    if stop_at_first_reset:
        return

    for i in g.zones.all():
        mud_log("Resetting #{:d}: {} (rooms {:d}-{:d}).", i.number, i.name, i.bot, i.top)
        reset_zone(g, i)

    g.reset_q.clear()

    g.boot_time = game_now(g)

    mud_log("Boot db -- DONE.")


def reset_time(g: GameWorld) -> None:
    """The game's time and weather, from etc/time and the clock."""
    beginning_of_time = read_time_file(g, 0)
    if g.dballtime == 0:
        g.dballtime = 604800
    if beginning_of_time == 0:
        beginning_of_time = 650336715
    g.time_info = mud_time_passed(game_now(g), beginning_of_time)

    hours = g.time_info.hours
    w = g.weather_info
    if hours <= 4:
        w.sunlight = SUN_DARK
    elif hours == 5:
        w.sunlight = SUN_RISE
    elif hours <= 20:
        w.sunlight = SUN_LIGHT
    elif hours == 21:
        w.sunlight = SUN_SET
    else:
        w.sunlight = SUN_DARK
    mud_log("   Current Gametime: {:d}H {:d}D {:d}M {:d}Y.", g.time_info.hours, g.time_info.day, g.time_info.month,
            g.time_info.year)  # fmt: skip

    w.pressure = 960
    if 7 <= g.time_info.month <= 12:
        w.pressure += dice(g, 1, 50)
    else:
        w.pressure += dice(g, 1, 80)
    w.change = 0
    if w.pressure <= 980:
        w.sky = SKY_LIGHTNING
    elif w.pressure <= 1000:
        w.sky = SKY_RAINING
    elif w.pressure <= 1020:
        w.sky = SKY_CLOUDY
    else:
        w.sky = SKY_CLOUDLESS


def boot_world(g: GameWorld) -> None:
    """Loads the world's files; load_error if one can't be."""
    mud_log("Loading level tables.")
    load_levels(g)

    mud_log("Loading zone table.")
    boot_index(g, DB_BOOT_ZON)

    mud_log("Loading triggers and generating index.")
    boot_index(g, DB_BOOT_TRG)

    mud_log("Loading rooms.")
    boot_index(g, DB_BOOT_WLD)

    mud_log("Renumbering rooms.")
    renum_world(g)

    mud_log("Checking start rooms.")
    check_start_rooms(g)

    mud_log("Loading mobs and generating index.")
    boot_index(g, DB_BOOT_MOB)

    mud_log("Loading objs and generating index.")
    boot_index(g, DB_BOOT_OBJ)

    mud_log("Renumbering zone table.")
    renum_zone_table(g)

    mud_log("Loading disabled commands list...")
    load_disabled(g)

    if not g.no_specials:
        mud_log("Loading shops.")
        boot_index(g, DB_BOOT_SHP)

        mud_log("Loading guild masters.")
        boot_index(g, DB_BOOT_GLD)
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
        for door in range(NUM_OF_DIRS):
            exit_ = room.dir_option[door]
            if exit_ is not None and exit_.to_room is not None and g.rooms.find(exit_.to_room) is None:
                exit_.to_room = None


def log_zone_error(g: GameWorld, zone: Zone, cmd_no: int, message: str) -> None:
    """(reset.cpp)"""
    mudlog(g, LOG_NRM, ADMLVL_GOD, True, "SYSERR: zone file: {}", message)
    cmd = zone.cmd[cmd_no]
    mudlog(g, LOG_NRM, ADMLVL_GOD, True, "SYSERR: ...offending cmd: '{:c}' cmd in zone #{:d}, line {:d}",
           cmd.command, zone.number, cmd.line)  # fmt: skip


def renum_zone_table(g: GameWorld) -> None:
    """Each reset command whose mob, object, room or trigger doesn't exist is disabled (made "*")."""

    def mob(n: int) -> int:
        return n if g.mob_prototypes.find(mob_vnum(n)) is not None else NO_ARG

    def obj(n: int) -> int:
        return n if g.object_prototypes.find(obj_vnum(n)) is not None else NO_ARG

    def room(n: int) -> int:
        return n if g.rooms.find(room_vnum(n)) is not None else NO_ARG

    for zone in g.zones.all():
        cmd_no = 0
        while str(zone.cmd[cmd_no].command) != "S":
            c = zone.cmd[cmd_no]
            a = b = cc = 0
            olda, oldb, oldc = c.arg1, c.arg2, c.arg3
            match str(c.command):
                case "M":
                    a = c.arg1 = mob(c.arg1)
                    cc = c.arg3 = room(c.arg3)
                case "O":
                    a = c.arg1 = obj(c.arg1)
                    if c.arg3 != NO_ARG:
                        cc = c.arg3 = room(c.arg3)
                case "G" | "E":
                    a = c.arg1 = obj(c.arg1)
                case "P":
                    a = c.arg1 = obj(c.arg1)
                    cc = c.arg3 = obj(c.arg3)
                case "D":
                    a = c.arg1 = room(c.arg1)
                case "R":  # remove an object from a room
                    a = c.arg1 = room(c.arg1)
                    b = c.arg2 = obj(c.arg2)
                case "T":  # a trigger: it keeps the vnum, so check that there is one
                    b = c.arg2 = c.arg2 if find_trigger(g, trig_vnum(c.arg2)) is not None else NO_ARG
                    cc = c.arg3 = room(c.arg3)
                case "V":  # a trigger variable
                    b = c.arg3 = room(c.arg3)
                case _:
                    pass
            if NO_ARG in (a, b, cc):
                if not g.mini_mud:
                    bad = olda if a == NO_ARG else oldb if b == NO_ARG else oldc
                    log_zone_error(g, zone, cmd_no, f"Invalid vnum {bad:d}, cmd disabled")
                c.command = Char.of("*")
            cmd_no += 1
