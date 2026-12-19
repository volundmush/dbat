"""The world's files: booting each kind, saving a zone's files, and a new zone's (PORT_HISTORY.md §8.15).

A zone, its rooms and their resets are one JSON file, world/zones/<number>.json (storage/world_json.py). The other kinds
are still in the old text files, and so were zones and rooms, which dbat.convert_world reads with boot_index(). A kind's
index (world/<kind>/index, or index.mini for a mini-mud) lists its files in the order they load. They are
all read first, so that the count of records, logged with how much memory they take, comes before anything they
hold is loaded; then each is loaded by its kind's dbat.legacy module. A zone's file of each kind is saved whole, and
an OLC save also puts it in its kind's index.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dbat.consts import (
    AREA_FILES,
    GLD_PREFIX,
    GUILD_FILES,
    HLP_PREFIX,
    INDEX_FILE,
    MINDEX_FILE,
    MOB_FILES,
    MOB_PREFIX,
    OBJ_PREFIX,
    OBJECT_FILES,
    SHOP_FILES,
    SHP_PREFIX,
    STRUCTURE_PROTOTYPE_FILES,
    TRG_PREFIX,
    TRIGGER_FILES,
    VEHICLE_PROTOTYPE_FILES,
    WLD_PREFIX,
    ZON_PREFIX,
    ZONE_FILES,
    AdminLevel,
    BootMode,
    LogLevel,
    SaveKind,
)
from dbat.entities import Zone
from dbat.entities.areas import Area
from dbat.entities.location import GridKind
from dbat.entities.structures import Prototype
from dbat.legacy import guilds, help, mobiles, objects, rooms, shops, triggers, zones
from dbat.legacy.text import TextReader, count_hash_records, index_entries, index_with
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.structs import SIZEOF, GameWorld
from dbat.util.log import mud_log, mudlog
from dbat.vnum import zone_vnum

if TYPE_CHECKING:
    from dbat.storage.content_json import ContentKind
lazy from dbat.storage import content_json, world_json  # lazy: pydantic

__all__ = [
    "NOT_CONVERTED",
    "NOT_CONVERTED_CONTENT",
    "boot_index",
    "content_folder",
    "create_zone_files",
    "delete_area_file",
    "delete_prototype_file",
    "index_boot",
    "load_areas",
    "load_content",
    "load_prototypes",
    "load_zones",
    "new_area",
    "numbered_files",
    "prototype_folder",
    "read_index",
    "save_area",
    "save_guilds",
    "save_mobiles",
    "save_objects",
    "save_prototype",
    "save_shops",
    "save_triggers",
    "save_zone",
    "update_index",
]


NOT_CONVERTED_CONTENT = (
    "this world's mobs, objects, shops, guilds and triggers aren't in JSON yet: with the game shut down, run python -m "
    'dbat.convert_content on the data folder (README.md, "Converting the world")'
)
NOT_CONVERTED = (
    "this world's zones and rooms aren't in JSON yet: with the game shut down, run python -m dbat.convert_world on the "
    'data folder (README.md, "Converting the world")'
)


def _count_one(reader: TextReader) -> int:
    return 1


def _report(text: str, *sizes: str) -> Callable[[int], None]:
    """A kind's count logged, with how many bytes its records take by each of sizes."""
    return lambda count: mud_log(text.format(count, *(SIZEOF[s] * count for s in sizes)))


@dataclass(frozen=True, slots=True)
class _Kind:
    mode: BootMode
    prefix: str
    count: Callable[[TextReader], int]
    report: Callable[[int], None] | None  # logs the count; None for kinds that don't
    may_be_empty: bool  # shops and guilds: a world needs none
    load: Callable[[GameWorld, TextReader], None]
    finish: Callable[[GameWorld], None] | None  # after every file has loaded


def _kinds() -> list[_Kind]:
    # a function, so that the lazy imports load only when a kind is booted
    return [
        _Kind(BootMode.ZON, ZON_PREFIX, _count_one, _report("   {:d} zones, {:d} bytes.", "Zone"), False, zones.loads,
              None),
        _Kind(BootMode.TRG, TRG_PREFIX, count_hash_records, None, False, triggers.loads, None),
        _Kind(BootMode.WLD, WLD_PREFIX, count_hash_records, _report("   {:d} rooms, {:d} bytes.", "Room"), False,
              rooms.loads, None),
        _Kind(BootMode.MOB, MOB_PREFIX, count_hash_records,
              _report("   {:d} mobs, {:d} bytes in index, {:d} bytes in prototypes.", "mob_index_data", "Character"),
              False, mobiles.loads, None),
        _Kind(BootMode.OBJ, OBJ_PREFIX, count_hash_records,
              _report("   {:d} objs, {:d} bytes in index, {:d} bytes in prototypes.", "obj_index_data", "Object"),
              False, objects.loads, None),
        _Kind(BootMode.SHP, SHP_PREFIX, count_hash_records, None, True, shops.loads, None),
        _Kind(BootMode.GLD, GLD_PREFIX, count_hash_records, None, True, guilds.loads, None),
        _Kind(BootMode.HLP, HLP_PREFIX, help.count,
              _report("   {:d} entries, {:d} bytes.", "help_index_element"), False, help.loads, help.sort),
    ]  # fmt: skip


def read_index(path: str) -> list[str]:
    """The entries an index file names, up to its "$"; LoadError if it can't be read."""
    try:
        return index_entries(files.read(path))
    except OSError:
        raise LoadError(path, 0, "can't be opened") from None


def boot_index(g: GameWorld, mode: BootMode) -> None:
    """Loads every file of kind mode that its index names; LoadError if the kind can't be booted."""
    kind = next((k for k in _kinds() if k.mode == mode), None)
    if kind is None:
        raise LoadError("", 0, f"there is no kind of world file {mode:d}")

    index = f"{kind.prefix}{MINDEX_FILE if g.mini_mud else INDEX_FILE}"
    names = read_index(index)

    # A file that can't be read is passed over in the count, so that a kind that may be empty still boots when its
    # index names only missing files; when there are records to load, it stops the boot.
    readers: list[TextReader] = []
    missing: LoadError | None = None
    for name in names:
        try:
            readers.append(files.open_text(f"{kind.prefix}{name}"))
        except LoadError as e:
            mud_log(f"SYSERR: {e.path}: can't be opened, and {index} lists it")
            if missing is None:
                missing = LoadError(e.path, 0, f"can't be opened, and {index} lists it")
    count = sum(kind.count(r) for r in readers)

    if count == 0:
        if kind.may_be_empty:
            return
        raise LoadError(index, 0, "the files it lists hold no records")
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
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}")
        sys.exit(1)


def load_zones(g: GameWorld, folder: str = ZONE_FILES) -> None:
    """Every zone, with its rooms and their resets; LoadError if one can't be read. A mini-mud's are those that
    index.mini names."""
    if not os.path.isdir(folder):
        raise LoadError(folder, 0, NOT_CONVERTED)
    names = read_index(f"{folder}{MINDEX_FILE}") if g.mini_mud else os.listdir(folder)
    numbers = sorted(int(name[:-5]) for name in names if name.endswith(".json") and name[:-5].isdecimal())
    if not numbers:
        raise LoadError(folder, 0, "there are no zones")
    for n in numbers:
        path = f"{folder}{n:d}.json"
        try:
            text = files.read(path)
        except OSError:
            raise LoadError(path, 0, "can't be opened") from None
        zone = world_json.loads(g, path, text)
        if zone.number.value != n:
            raise LoadError(path, 0, f"holds zone #{zone.number}: its name and its number must agree")
    mud_log(f"   {len(g.zones)} zones, {len(g.rooms)} rooms.")


def content_folder(kind: ContentKind) -> str:
    """Where a kind of the world's content is, a file a zone."""
    match kind:
        case "mobs":
            return MOB_FILES
        case "objects":
            return OBJECT_FILES
        case "shops":
            return SHOP_FILES
        case "guilds":
            return GUILD_FILES
        case "triggers":
            return TRIGGER_FILES


def load_content(g: GameWorld, kind: ContentKind, folder: str | None = None) -> None:
    """Every file of a kind of the world's content, those of the zones loaded (a mini-mud's are fewer), in zone order;
    LoadError if one can't be read. Load them in CONTENT_KINDS' order, triggers before the zones."""
    folder = folder or content_folder(kind)
    if not os.path.isdir(folder):
        raise LoadError(folder, 0, NOT_CONVERTED_CONTENT)
    numbers = sorted(int(name[:-5]) for name in os.listdir(folder) if name.endswith(".json") and name[:-5].isdecimal())
    if g.mini_mud:
        wanted = {int(name.removesuffix(".json")) for name in read_index(f"{ZONE_FILES}{MINDEX_FILE}")}
        numbers = [n for n in numbers if n in wanted]
    for n in numbers:
        path = f"{folder}{n:d}.json"
        try:
            text = files.read(path)
        except OSError:
            raise LoadError(path, 0, "can't be opened") from None
        if content_json.content_loads(g, kind, path, text) != n:
            raise LoadError(path, 0, "its zone and its name must agree")


def numbered_files(folder: str) -> tuple[int | None, list[tuple[int, str, str]]]:
    """A folder of numbered files, as the Areas' and the prototypes' are: the next number its index holds (None
    without one), and each file's number, path and text, in number order. LoadError if one can't be read."""
    index = f"{folder}index.json"
    following = world_json.index_loads(index, files.read(index)) if os.path.exists(index) else None
    numbers = sorted(int(name[:-5]) for name in os.listdir(folder) if name.endswith(".json") and name[:-5].isdecimal())
    out: list[tuple[int, str, str]] = []
    for n in numbers:
        path = f"{folder}{n:d}.json"
        try:
            out.append((n, path, files.read(path)))
        except OSError:
            raise LoadError(path, 0, "can't be opened") from None
    return following, out


def load_areas(g: GameWorld, folder: str = AREA_FILES) -> None:
    """Every Area, and the next one's number; LoadError if one can't be read. A world with no folder for them has
    none."""
    if not os.path.isdir(folder):
        return
    following, found = numbered_files(folder)
    if following is not None:
        g.next_area = following
    for n, path, text in found:
        area = world_json.area_loads(g, path, text)
        if area.number != n:
            raise LoadError(path, 0, f"holds Area #{area.number}: its name and its number must agree")
    g.next_area = max([g.next_area, *(n + 1 for n in g.areas)])
    if g.areas:
        mud_log(f"   {len(g.areas)} Areas.")


def prototype_folder(kind: GridKind) -> str:
    return VEHICLE_PROTOTYPE_FILES if kind is GridKind.VEHICLE else STRUCTURE_PROTOTYPE_FILES


def load_prototypes(g: GameWorld, kind: GridKind, folder: str | None = None) -> None:
    """Every prototype of the kind, and the next one's number; LoadError if one can't be read. A world with no folder
    for them has none."""
    folder = prototype_folder(kind) if folder is None else folder
    if not os.path.isdir(folder):
        return
    shelf = g.prototypes(kind)
    following, found = numbered_files(folder)
    if following is not None:
        shelf.next = following
    for n, path, text in found:
        p = world_json.prototype_loads(g, kind, path, text)
        if p.number != n:
            raise LoadError(path, 0, f"holds {shelf.label} #{p.number}: its name and its number must agree")
    shelf.next = max([shelf.next, *(n + 1 for n in shelf)])
    if shelf:
        mud_log(f"   {len(shelf)} {shelf.label}s.")


def save_prototype(g: GameWorld, p: Prototype) -> bool:
    """Writes the prototype's file, and its kind's index with the next number; False, having logged why, if it
    couldn't."""
    folder = prototype_folder(p.kind)
    shelf = g.prototypes(p.kind)
    os.makedirs(folder, exist_ok=True)
    if not files.replace(f"{folder}{p.number:d}.json", world_json.prototype_dumps(p)) or not files.replace(
        f"{folder}index.json", world_json.index_dumps(shelf.next)
    ):
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"SYSERR: Can't write {shelf.label} {p.number}.")
        return False
    return True


def delete_prototype_file(g: GameWorld, kind: GridKind, number: int) -> bool:
    """The prototype's file taken away (its number is never used again); False, having logged why, if it couldn't be."""
    try:
        os.remove(f"{prototype_folder(kind)}{number:d}.json")
    except FileNotFoundError:
        pass
    except OSError as e:
        label = g.prototypes(kind).label
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"SYSERR: Can't delete {label} {number}'s file: {e}")
        return False
    return True


def new_area(g: GameWorld, zone: Zone) -> Area:
    """A new Area, empty, in the zone, with the next number, which is used up (and saved) at once."""
    area = Area(g, number=g.next_area, name=f"New Area {g.next_area}", zone_number=zone.number)
    g.areas[area.number] = area
    g.next_area += 1
    save_area(g, area)
    return area


def save_area(g: GameWorld, area: Area) -> bool:
    """Writes the Area's file, and the index with the next number; False, having logged why, if it couldn't."""
    os.makedirs(AREA_FILES, exist_ok=True)
    if not files.replace(f"{AREA_FILES}{area.number:d}.json", world_json.area_dumps(area)) or not files.replace(
        f"{AREA_FILES}index.json", world_json.index_dumps(g.next_area)
    ):
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"SYSERR: OLC: Can't write Area {area.number}.")
        return False
    return True


def delete_area_file(g: GameWorld, number: int) -> bool:
    """The Area's file taken away (its number is never used again); False, having logged why, if it couldn't be."""
    try:
        os.remove(f"{AREA_FILES}{number:d}.json")
    except FileNotFoundError:
        pass
    except OSError as e:
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"SYSERR: OLC: Can't delete Area {number}'s file: {e}")
        return False
    return True


def _zone_path(zone: zone_vnum) -> str:
    return f"{ZONE_FILES}{zone.value:d}.json"


# ---- saving ------------------------------------------------------------------------------------------------------

_PREFIXES = {"o": OBJ_PREFIX, "m": MOB_PREFIX, "s": SHP_PREFIX, "t": TRG_PREFIX,
             "g": GLD_PREFIX}  # fmt: skip


def update_index(g: GameWorld, znum: zone_vnum, type_: str) -> None:
    """Adds <znum>.<type> to its kind's index, in order, if it isn't there."""
    prefix = _PREFIXES.get(type_[:1])
    if prefix is None:
        return  # caller messed up
    path = f"{prefix}/index"
    try:
        old = files.open_text(path)
    except LoadError:
        mudlog(g, LogLevel.BRIEF, AdminLevel.IMPLEMENTOR, True, f"SYSERR: OLC: Failed to open {path}.")
        return
    files.replace(path, index_with(old, f"{znum.value:d}.{type_}", znum.value))


def _after_olc_save(g: GameWorld, zone: Zone, kind: SaveKind, type_: str, verb: str, path: str) -> None:
    """A zone's file saved: if OLC had it to save, it is off the list and in its kind's index."""
    if g.is_unsaved(zone.number, kind):
        g.mark_saved(zone.number, kind)
        update_index(g, zone.number, type_)
        mud_log(f"GenOLC: save_{verb}: Saving {verb} '{path}'")


def save_zone(g: GameWorld, zone: Zone | None) -> bool:
    """Writes the zone, with its rooms and their resets; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    path = _zone_path(zone.number)
    if not files.replace(path, world_json.dumps(zone)):
        mudlog(
            g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"SYSERR: OLC: save_zones:  Can't write zone {zone.number}."
        )
        return False
    unsaved = [kind for kind in (SaveKind.ZON, SaveKind.WLD) if g.is_unsaved(zone.number, kind)]
    for kind in unsaved:
        g.mark_saved(zone.number, kind)
    if unsaved:
        mud_log(f"GenOLC: save_zone: Saving zone '{path}'")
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
        mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, f"SYSERR: OLC: Cannot open objects file {path}!")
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
    """Writes every guild of the zone to <zone>.gld; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    path = f"{GLD_PREFIX}{zone.number.value:d}.gld"
    if not files.replace(path, guilds.dumps(g, zone)):
        mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, f"SYSERR: OLC: Cannot write guild file {path}!")
        return False
    _after_olc_save(g, zone, SaveKind.GLD, "gld", "guilds", path)
    return True


def save_triggers(zone: Zone) -> bool:
    """Writes every trigger of the zone to <zone>.trg, and puts it in the index; False, having logged why, if it
    couldn't."""
    g = zone.world
    path = f"{TRG_PREFIX}{zone.number.value:d}.trg"
    if not files.replace(path, triggers.dumps(zone)):
        mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, f'SYSERR: OLC: Can\'t write trig file "{path}"')
        return False
    update_index(g, zone.number, "trg")
    return True


def create_zone_files(g: GameWorld, vzone_num: zone_vnum) -> str | None:
    """A new zone's files for its mobs and the rest, empty, and their index entries; or, if one can't be written, why
    not (logged). (save_zone() writes the zone's own.)"""
    new_files = (
        (f"{MOB_PREFIX}{vzone_num}.mob", "$\n", "SYSERR: OLC: Can't write new mob file.",
         "Could not write mobile file.\r\n"),
        (f"{OBJ_PREFIX}{vzone_num}.obj", "$\n", "SYSERR: OLC: Can't write new obj file.",
         "Could not write object file.\r\n"),
        (f"{SHP_PREFIX}{vzone_num}.shp", "$~\n", "SYSERR: OLC: Can't write new shop file.",
         "Could not write shop file.\r\n"),
        (f"{TRG_PREFIX}{vzone_num}.trg", "$~\n", "SYSERR: OLC: Can't write new trigger file",
         "Could not write trigger file.\r\n"),
        (f"{GLD_PREFIX}{vzone_num}.gld", "$~\n", "SYSERR: OLC: Can't write new guild file",
         "Could not write guild file.\r\n"),
    )  # fmt: skip
    for path, text, log, error in new_files:
        if not files.replace(path, text, False):
            mudlog(g, LogLevel.BRIEF, AdminLevel.IMPLEMENTOR, True, f"{log}")
            return error
    for kind in ("mob", "obj", "shp", "trg", "gld"):
        update_index(g, vzone_num, kind)
    return None
