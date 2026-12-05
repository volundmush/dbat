"""The world's files: booting each kind from its index, saving a zone's files, and a new zone's (PYTHON_PORT.md §8.15).

A kind's index (world/<kind>/index, or index.mini for a mini-mud) lists its files in the order they load. They are
all read first, so that the count of records, logged with how much memory they take, comes before anything they
hold is loaded; then each is loaded by its kind's dbat.legacy module. A zone's file of each kind is saved whole, and
an OLC save also puts it in its kind's index.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    GLD_PREFIX,
    HLP_PREFIX,
    INDEX_FILE,
    MINDEX_FILE,
    MOB_PREFIX,
    OBJ_PREFIX,
    SHP_PREFIX,
    TRG_PREFIX,
    WLD_PREFIX,
    ZON_PREFIX,
    AdminLevel,
    BootMode,
    LogLevel,
    SaveKind,
)
from dbat.entities import Zone
from dbat.legacy import guilds, mobiles, objects, rooms, shops, triggers, zones
from dbat.legacy.text import TextReader, count_hash_records, index_entries, index_with
from dbat.load_error import load_error
from dbat.olc.genolc import genolc_zone_bottom, in_save_list, remove_from_save_list
from dbat.storage import files
from dbat.structs import SIZEOF, GameWorld
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.vnum import room_vnum, zone_vnum
lazy from dbat.db.text.help import count_help_keywords, read_help_file, sort_help

__all__ = [
    "boot_index",
    "create_zone_files",
    "index_boot",
    "read_index",
    "save_guilds",
    "save_mobiles",
    "save_objects",
    "save_rooms",
    "save_shops",
    "save_triggers",
    "save_zone",
    "update_index",
]


def _count_one(reader: TextReader) -> int:
    return 1


def _report(text: str, *sizes: str) -> Callable[[int], None]:
    """A kind's count logged, with how many bytes its records take by each of sizes."""
    return lambda count: mud_log(text, count, *(SIZEOF[s] * count for s in sizes))


@dataclass(frozen=True, slots=True)
class _kind:
    mode: BootMode
    prefix: str
    count: Callable[[TextReader], int]
    report: Callable[[int], None] | None  # logs the count; None for kinds that don't
    may_be_empty: bool  # shops and guilds: a world needs none
    load: Callable[[GameWorld, TextReader], None]
    finish: Callable[[GameWorld], None] | None  # after every file has loaded


def _kinds() -> list[_kind]:
    # a function, so that the lazy imports load only when a kind is booted
    return [
        _kind(BootMode.ZON, ZON_PREFIX, _count_one, _report("   {:d} zones, {:d} bytes.", "Zone"), False, zones.loads,
              None),
        _kind(BootMode.TRG, TRG_PREFIX, count_hash_records, None, False, triggers.loads, None),
        _kind(BootMode.WLD, WLD_PREFIX, count_hash_records, _report("   {:d} rooms, {:d} bytes.", "Room"), False,
              rooms.loads, None),
        _kind(BootMode.MOB, MOB_PREFIX, count_hash_records,
              _report("   {:d} mobs, {:d} bytes in index, {:d} bytes in prototypes.", "mob_index_data", "Character"),
              False, mobiles.loads, None),
        _kind(BootMode.OBJ, OBJ_PREFIX, count_hash_records,
              _report("   {:d} objs, {:d} bytes in index, {:d} bytes in prototypes.", "obj_index_data", "Object"),
              False, objects.loads, None),
        _kind(BootMode.SHP, SHP_PREFIX, count_hash_records, None, True, shops.loads, None),
        _kind(BootMode.GLD, GLD_PREFIX, count_hash_records, None, True, guilds.loads, None),
        _kind(BootMode.HLP, HLP_PREFIX, count_help_keywords,
              _report("   {:d} entries, {:d} bytes.", "help_index_element"), False, read_help_file, sort_help),
    ]  # fmt: skip


def read_index(path: str) -> list[str]:
    """The entries an index file names, up to its "$"; load_error if it can't be read."""
    try:
        return index_entries(files.read(path))
    except OSError:
        raise load_error(path, 0, "can't be opened") from None


def boot_index(g: GameWorld, mode: BootMode) -> None:
    """Loads every file of kind mode that its index names; load_error if the kind can't be booted."""
    kind = next((k for k in _kinds() if k.mode == mode), None)
    if kind is None:
        raise load_error("", 0, f"there is no kind of world file {mode:d}")

    index = f"{kind.prefix}{MINDEX_FILE if g.mini_mud else INDEX_FILE}"
    names = read_index(index)

    # A file that can't be read is passed over in the count, so that a kind that may be empty still boots when its
    # index names only missing files; when there are records to load, it stops the boot.
    readers: list[TextReader] = []
    missing: load_error | None = None
    for name in names:
        try:
            readers.append(files.open_text(f"{kind.prefix}{name}"))
        except load_error as e:
            mud_log("SYSERR: {}: can't be opened, and {} lists it", e.path, index)
            if missing is None:
                missing = load_error(e.path, 0, f"can't be opened, and {index} lists it")
    count = sum(kind.count(r) for r in readers)

    if count == 0:
        if kind.may_be_empty:
            return
        raise load_error(index, 0, "the files it lists hold no records")
    if kind.report is not None:
        kind.report(count)
    if missing is not None:
        raise missing
    for reader in readers:
        kind.load(g, reader)
    if kind.finish is not None:
        kind.finish(g)


def index_boot(g: GameWorld, mode: BootMode) -> None:
    """boot_index(), stopping the game if it fails."""
    try:
        boot_index(g, mode)
    except load_error as e:
        mud_log("SYSERR: {}", e.text())
        sys.exit(1)


# ---- saving ------------------------------------------------------------------------------------------------------

_PREFIXES = {"z": ZON_PREFIX, "w": WLD_PREFIX, "o": OBJ_PREFIX, "m": MOB_PREFIX, "s": SHP_PREFIX, "t": TRG_PREFIX,
             "g": GLD_PREFIX}  # fmt: skip


def update_index(g: GameWorld, znum: zone_vnum, type_: str) -> None:
    """Adds <znum>.<type> to its kind's index, in order, if it isn't there."""
    prefix = _PREFIXES.get(type_[:1])
    if prefix is None:
        return  # caller messed up
    path = f"{prefix}/index"
    try:
        old = files.open_text(path)
    except load_error:
        mudlog(g, LogLevel.BRIEF, AdminLevel.IMPLEMENTOR, True, "SYSERR: OLC: Failed to open {}.", path)
        return
    files.replace(path, index_with(old, f"{znum.value:d}.{type_}", znum.value))


def _after_olc_save(g: GameWorld, zone: Zone, kind: SaveKind, type_: str, verb: str, path: str) -> None:
    """A zone's file saved: if OLC had it to save, it is off the list and in its kind's index."""
    if in_save_list(g, zone.number, kind):
        remove_from_save_list(g, zone.number, kind)
        update_index(g, zone.number, type_)
        mud_log("GenOLC: save_{}: Saving {} '{}'", verb, verb, path)


def save_zone(g: GameWorld, zone: Zone | None) -> bool:
    """Writes the zone's header and reset commands to <zone>.zon; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    path = f"{ZON_PREFIX}{zone.number.value:d}.zon"
    if not files.replace(path, zones.dumps(g, zone)):
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, "SYSERR: OLC: save_zones:  Can't write zone {:d}.",
               zone.number)  # fmt: skip
        return False
    _after_olc_save(g, zone, SaveKind.ZON, "zon", "zone", path)
    return True


def save_rooms(g: GameWorld, zone: Zone | None) -> bool:
    """Writes every room of the zone to <zone>.wld; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    mud_log("GenOLC: save_rooms: Saving rooms in zone #{:d} ({:d}-{:d}).", zone.number, genolc_zone_bottom(zone),
            zone.top)  # fmt: skip
    path = f"{WLD_PREFIX}{zone.number.value:d}.wld"
    if not files.replace(path, rooms.dumps(g, zone)):
        mud_log("SYSERR: save_rooms: can't write {}", path)
        return False
    _after_olc_save(g, zone, SaveKind.WLD, "wld", "rooms", path)
    return True


def save_mobiles(g: GameWorld, zone: Zone | None) -> bool:
    """Writes every mob prototype of the zone to <zone>.mob; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    path = f"{MOB_PREFIX}{zone.number.value:d}.mob"
    if not files.replace(path, mobiles.dumps(g, zone)):
        mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, "SYSERR: GenOLC: Cannot open mob file for writing.")
        return False
    _after_olc_save(g, zone, SaveKind.MOB, "mob", "mobiles", path)
    return True


def save_objects(g: GameWorld, zone: Zone | None) -> bool:
    """Writes every object prototype of the zone to <zone>.obj; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    path = f"{OBJ_PREFIX}{zone.number.value:d}.obj"
    if not files.replace(path, objects.dumps(g, zone)):
        mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, "SYSERR: OLC: Cannot open objects file {}!", path)
        return False
    _after_olc_save(g, zone, SaveKind.OBJ, "obj", "objects", path)
    return True


def save_shops(g: GameWorld, zone: Zone | None) -> bool:
    """Writes every shop of the zone to <zone>.shp; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    path = f"{SHP_PREFIX}{zone.number.value:d}.shp"
    if not files.replace(path, shops.dumps(g, zone)):
        mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, "SYSERR: OLC: Cannot open shop file!")
        return False
    _after_olc_save(g, zone, SaveKind.SHP, "shp", "shops", path)
    return True


def save_guilds(g: GameWorld, zone: Zone | None) -> bool:
    """Writes every guild of the zone to <zone>.gld. (quirk: True even if it couldn't, which is logged.)"""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    path = f"{GLD_PREFIX}{zone.number.value:d}.gld"
    if not files.replace(path, guilds.dumps(g, zone)):
        mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, "SYSERR: OLC: Cannot write guild file {}!", path)
    _after_olc_save(g, zone, SaveKind.GLD, "gld", "guilds", path)
    return True


def save_triggers(zone: Zone) -> bool:
    """Writes every trigger of the zone to <zone>.trg, and puts it in the index; False, having logged why, if it
    couldn't."""
    g = zone.world
    path = f"{TRG_PREFIX}{zone.number.value:d}.trg"
    if not files.replace(path, triggers.dumps(zone)):
        mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, 'SYSERR: OLC: Can\'t write trig file "{}"', path)
        return False
    update_index(g, zone.number, "trg")
    return True


def create_zone_files(g: GameWorld, vzone_num: zone_vnum, bottom: room_vnum) -> str | None:
    """A new zone's world files, empty but for the zone and its first room, and their index entries; or, if one
    can't be written, why not (logged)."""
    new_files = (
        (str_format("{}{:d}.zon", ZON_PREFIX, vzone_num),
         str_format("#{:d}\nNew Zone~\n{:d} 30 2\nS\n$\n", vzone_num, vzone_num.value * 100 + 99),
         "SYSERR: OLC: Can't write new zone file.", "Could not write zone file.\r\n"),
        (str_format("{}{:d}.wld", WLD_PREFIX, vzone_num),
         str_format("#{:d}\nThe Beginning~\nNot much here.\n~\n{:d} 0 0\nS\n$\n", bottom, vzone_num),
         "SYSERR: OLC: Can't write new world file.", "Could not write world file.\r\n"),
        (str_format("{}{:d}.mob", MOB_PREFIX, vzone_num), "$\n", "SYSERR: OLC: Can't write new mob file.",
         "Could not write mobile file.\r\n"),
        (str_format("{}{:d}.obj", OBJ_PREFIX, vzone_num), "$\n", "SYSERR: OLC: Can't write new obj file.",
         "Could not write object file.\r\n"),
        (str_format("{}{:d}.shp", SHP_PREFIX, vzone_num), "$~\n", "SYSERR: OLC: Can't write new shop file.",
         "Could not write shop file.\r\n"),
        (str_format("{}{:d}.trg", TRG_PREFIX, vzone_num), "$~\n", "SYSERR: OLC: Can't write new trigger file",
         "Could not write trigger file.\r\n"),
        # quirk: a '/' more than the others
        (str_format("{}/{:d}.gld", GLD_PREFIX, vzone_num), "$~\n", "SYSERR: OLC: Can't write new guild file",
         "Could not write guild file.\r\n"),
    )  # fmt: skip
    for path, text, log, error in new_files:
        if not files.replace(path, text, False):
            mudlog(g, LogLevel.BRIEF, AdminLevel.IMPLEMENTOR, True, "{}", log)
            return error
    for kind in ("zon", "wld", "mob", "obj", "shp", "trg", "gld"):
        update_index(g, vzone_num, kind)
    return None
