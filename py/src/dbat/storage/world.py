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
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

lazy from sqlalchemy.exc import SQLAlchemyError  # lazy: only when a save fails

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
from dbat.entities.landing import LandingSite
from dbat.entities.location import GridKind
from dbat.entities.structures import Prototype
from dbat.legacy import guilds, help, mobiles, objects, rooms, shops, triggers, zones
from dbat.legacy.text import TextReader, count_hash_records, index_entries
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.structs import SIZEOF, GameWorld
from dbat.util.log import mud_log, mudlog
from dbat.vnum import vnum_range, zone_vnum

if TYPE_CHECKING:
    from dbat.storage.content_json import ContentKind
    from dbat.storage.world_store import WorldKind
lazy from dbat.storage import content_json, world_json  # lazy: pydantic

__all__ = [
    "DATABASE",
    "NOT_CONVERTED",
    "NOT_CONVERTED_CONTENT",
    "NOT_IMPORTED",
    "boot_index",
    "content_folder",
    "create_zone_files",
    "delete_area_file",
    "delete_landing_site",
    "delete_prototype_file",
    "index_boot",
    "load_area_files",
    "load_areas",
    "load_content",
    "load_content_files",
    "load_landing_sites",
    "load_named_places",
    "load_prototype_files",
    "load_prototypes",
    "load_zone_files",
    "load_zones",
    "new_area",
    "numbered_files",
    "prototype_folder",
    "prototype_kind",
    "read_index",
    "save_area",
    "save_content",
    "save_every_prototype",
    "save_guilds",
    "save_landing_site",
    "save_mobiles",
    "save_objects",
    "save_prototype",
    "save_prototypes",
    "save_shops",
    "save_trigger",
    "save_zone",
    "stored",
]


NOT_CONVERTED_CONTENT = (
    "this world's mobs, objects, shops, guilds and triggers aren't in JSON yet: with the game shut down, run python -m "
    'dbat.convert_content on the data folder (README.md, "Converting the world")'
)
DATABASE = "the database"  # where a record that can't be read is said to be
NOT_IMPORTED = (
    "the database has no world: with the game shut down, run python -m dbat.import_world on the data folder "
    '(README.md, "Converting the world")'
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


def load_zones(g: GameWorld) -> None:
    """Every zone, with its rooms and their resets, from the database; LoadError if one can't be read. A mini-mud's
    are those that world/zones/index.mini names."""
    documents = cast("list[world_json.ZoneFile]", g.world_store.all("zones"))
    if not documents:  # (an old world's files are converted first, then imported)
        raise LoadError(DATABASE, 0, NOT_IMPORTED if os.path.isdir(ZONE_FILES) else NOT_CONVERTED)
    wanted = _mini_zones(g)
    for f in documents:
        if wanted is None or f.number in wanted:
            world_json.zone_from_file(g, f"{DATABASE}: zone #{f.number}", f)
    _zones_gravity(g)
    mud_log(f"   {len(g.zones)} zones, {len(g.rooms)} rooms.")


def _zones_gravity(g: GameWorld) -> None:
    """Each room with no gravity of its own given its zone's (or that zone's parents'), as the old load gave Vegeta's
    rooms theirs: once the zones are all there, as a parent may come after the zone in it."""
    for zone in g.zones.all():
        gravity = zone.inherited_gravity()
        if gravity is None:
            continue
        for room in zone.rooms():
            if room.gravity == 0:
                room.gravity = gravity


def _mini_zones(g: GameWorld) -> set[int] | None:
    """The zones a mini-mud has (world/zones/index.mini names them); None for a whole game."""
    if not g.mini_mud:
        return None
    return {int(name.removesuffix(".json")) for name in read_index(f"{ZONE_FILES}{MINDEX_FILE}")}


def load_zone_files(g: GameWorld, folder: str = ZONE_FILES) -> None:
    """Every zone's file in folder, with its rooms and their resets; LoadError if one can't be read. A mini-mud's are
    those that index.mini names. (The converters', which write the files the database is made from.)"""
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


def load_content(g: GameWorld, kind: ContentKind) -> None:
    """Every record of a kind of the world's content, from the database (a mini-mud's: those of its zones); LoadError
    if one can't be read. Load them in CONTENT_KINDS' order, triggers before the zones."""
    records = g.world_store.all(kind)
    wanted = _mini_zones(g)
    if wanted is not None:  # (by the zones' documents: the triggers load before the zones)
        zones = cast("list[world_json.ZoneFile]", g.world_store.all("zones"))
        spans = [vnum_range(f.lowest, f.highest) for f in zones if f.number in wanted and f.lowest is not None
                 and f.highest is not None]  # fmt: skip
        records = [r for r in records if any(cast("int", getattr(r, "number")) in s for s in spans)]  # noqa: B009
    content_json.load_records(g, kind, f"{DATABASE}: {kind}", records)
    count = {"mobs": g.mob_prototypes, "objects": g.object_prototypes, "shops": g.shops, "guilds": g.guilds,
             "triggers": g.trigger_prototypes}[kind]  # fmt: skip
    mud_log(f"   {len(count)} {kind}.")


def load_content_files(g: GameWorld, kind: ContentKind, folder: str | None = None) -> None:
    """Every file of a kind of the world's content, those of the zones loaded (a mini-mud's are fewer), in zone order;
    LoadError if one can't be read (the converters')."""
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
    count = {"mobs": g.mob_prototypes, "objects": g.object_prototypes, "shops": g.shops, "guilds": g.guilds,
             "triggers": g.trigger_prototypes}[kind]  # fmt: skip
    mud_log(f"   {len(count)} {kind}.")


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


def load_areas(g: GameWorld) -> None:
    """Every Area, and the next one's number, from the database; LoadError if one can't be read."""
    following = g.world_store.counter("areas")
    if following is not None:
        g.next_area = following
    for f in cast("list[world_json.AreaFile]", g.world_store.all("areas")):
        world_json.area_from_file(g, f"{DATABASE}: Area #{f.number}", f)
    g.next_area = max([g.next_area, *(n + 1 for n in g.areas)])
    if g.areas:
        mud_log(f"   {len(g.areas)} Areas.")


def load_landing_sites(g: GameWorld) -> None:
    """Every landing site, from the database; LoadError if one can't be read."""
    for f in cast("list[world_json.LandingSiteFile]", g.world_store.all("landing_sites")):
        try:
            site = world_json.landing_site_from_file(g, f)
        except world_json.BadDocument as e:
            raise LoadError(f"{DATABASE}: landing site #{f.number}", 0, str(e)) from None
        g.landing_sites[site.number] = site
    if g.landing_sites:
        mud_log(f"   {len(g.landing_sites)} landing sites.")


def load_named_places(g: GameWorld) -> None:
    """Every named place, from the database; LoadError if one names no place."""
    for f in cast("list[world_json.NamedPlaceFile]", g.world_store.all("named_places")):
        where = g.place_named(str(f.at))
        if where is None:
            raise LoadError(f"{DATABASE}: the named place {f.name!r}", 0, f"{f.at!r} isn't a place")
        g.named_places[f.name] = where


def save_landing_site(g: GameWorld, site: LandingSite) -> bool:
    """Writes the site; False, having logged why, if it couldn't."""
    work = lambda: g.world_store.save("landing_sites", [world_json.landing_site_document(site)])  # noqa: E731
    return stored(g, work, f"SYSERR: Can't write landing site {site.number}.")


def delete_landing_site(g: GameWorld, number: int) -> bool:
    """The site taken away; False, having logged why, if it couldn't be."""
    g.landing_sites.pop(number, None)
    work = lambda: g.world_store.delete("landing_sites", number)  # noqa: E731
    return stored(g, work, f"SYSERR: Can't delete landing site {number}.")


def load_area_files(g: GameWorld, folder: str = AREA_FILES) -> None:
    """Every Area's file in folder, and the next one's number; LoadError if one can't be read. A world with no folder
    for them has none."""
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


def prototype_kind(kind: GridKind) -> WorldKind:
    """The database's kind of a Grid kind's prototypes."""
    return "vehicle_prototypes" if kind is GridKind.VEHICLE else "structure_prototypes"


def load_prototypes(g: GameWorld, kind: GridKind) -> None:
    """Every prototype of the kind, and the next one's number, from the database; LoadError if one can't be read."""
    shelf = g.prototypes(kind)
    following = g.world_store.counter(prototype_kind(kind))
    if following is not None:
        shelf.next = following
    for f in cast("list[world_json.StructurePrototypeFile]", g.world_store.all(prototype_kind(kind))):
        world_json.prototype_from_file(g, kind, f"{DATABASE}: {shelf.label} #{f.number}", f)
    shelf.next = max([shelf.next, *(n + 1 for n in shelf)])
    if shelf:
        mud_log(f"   {len(shelf)} {shelf.label}s.")


def load_prototype_files(g: GameWorld, kind: GridKind, folder: str | None = None) -> None:
    """Every prototype file of the kind in folder, and the next one's number; LoadError if one can't be read. A world
    with no folder for them has none."""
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


def stored(g: GameWorld, work: Callable[[], None], failed: str) -> bool:
    """work done on the database; False, having logged failed and why, if it couldn't be."""
    try:
        work()
    except SQLAlchemyError as e:
        mudlog(g, LogLevel.BRIEF, AdminLevel.BUILDER, True, f"{failed} ({e})")
        return False
    return True


def save_prototype(g: GameWorld, p: Prototype) -> bool:
    """Writes the prototype, and its kind's next number; False, having logged why, if it couldn't."""
    shelf = g.prototypes(p.kind)
    kind = prototype_kind(p.kind)

    def work() -> None:
        g.world_store.save(kind, [world_json.prototype_document(p)])
        g.world_store.set_counter(kind, shelf.next)

    return stored(g, work, f"SYSERR: Can't write {shelf.label} {p.number}.")


def delete_prototype_file(g: GameWorld, kind: GridKind, number: int) -> bool:
    """The prototype taken away (its number is never used again); False, having logged why, if it couldn't be."""
    label = g.prototypes(kind).label
    work = lambda: g.world_store.delete(prototype_kind(kind), number)  # noqa: E731
    return stored(g, work, f"SYSERR: Can't delete {label} {number}.")


def new_area(g: GameWorld, zone: Zone) -> Area:
    """A new Area, empty, in the zone, with the next number, which is used up (and saved) at once."""
    area = Area(g, number=g.next_area, name=f"New Area {g.next_area}", zone_number=zone.number)
    g.areas[area.number] = area
    g.next_area += 1
    save_area(g, area)
    return area


def save_area(g: GameWorld, area: Area) -> bool:
    """Writes the Area, and the next Area's number; False, having logged why, if it couldn't."""

    def work() -> None:
        g.world_store.save("areas", [world_json.area_document(area)])
        g.world_store.set_counter("areas", g.next_area)

    return stored(g, work, f"SYSERR: OLC: Can't write Area {area.number}.")


def delete_area_file(g: GameWorld, number: int) -> bool:
    """The Area taken away (its number is never used again); False, having logged why, if it couldn't be."""
    work = lambda: g.world_store.delete("areas", number)  # noqa: E731
    return stored(g, work, f"SYSERR: OLC: Can't delete Area {number}.")


def _zone_path(zone: zone_vnum) -> str:
    return f"{ZONE_FILES}{zone.value:d}.json"


# ---- saving ------------------------------------------------------------------------------------------------------


def save_content(g: GameWorld, kind: ContentKind, numbers: Iterable[int]) -> bool:
    """Writes those records of a kind, each by itself (one that is gone, taken away): they belong to no zone. False,
    having logged why, if they couldn't be."""
    try:
        for n in sorted(set(numbers)):
            g.world_store.save_range(kind, n, n, content_json.records_in(g, kind, n, n))
    except SQLAlchemyError as e:
        mud_log(f"SYSERR: the {kind} couldn't be written: {e}")
        return False
    return True


# What each kind of prototype's save is: its records, how the log names them, and the error staff are told
_PROTOTYPE_SAVES: dict[SaveKind, tuple[ContentKind, str, AdminLevel, str]] = {
    SaveKind.MOB: ("mobs", "mobiles", AdminLevel.GOD, "SYSERR: GenOLC: Cannot write mobiles."),
    SaveKind.OBJ: ("objects", "objects", AdminLevel.IMMORTAL, "SYSERR: OLC: Cannot write objects!"),
    SaveKind.SHP: ("shops", "shops", AdminLevel.GOD, "SYSERR: OLC: Cannot write shops!"),
    SaveKind.GLD: ("guilds", "guilds", AdminLevel.GOD, "SYSERR: OLC: Cannot write guilds!"),
}


def save_prototypes(g: GameWorld, kind: SaveKind) -> bool:
    """Writes every mob, object, shop or guild (by kind) waiting to be saved, and takes them off the list; False,
    having logged why, if they couldn't be (they stay listed)."""
    numbers = g.unsaved_numbers(kind)
    if not numbers:
        return True
    content, verb, level, error = _PROTOTYPE_SAVES[kind]
    if not save_content(g, content, numbers):
        mudlog(g, LogLevel.BRIEF, level, True, error)
        return False
    g.mark_prototypes_saved(kind, numbers)
    mud_log(f"GenOLC: save_{verb}: Saving {verb} {', '.join(map(str, sorted(numbers)))}")
    return True


def save_mobiles(g: GameWorld) -> bool:
    """Writes every mob prototype waiting to be saved; False, having logged why, if they couldn't be."""
    return save_prototypes(g, SaveKind.MOB)


def save_objects(g: GameWorld) -> bool:
    """Writes every object prototype waiting to be saved; False, having logged why, if they couldn't be."""
    return save_prototypes(g, SaveKind.OBJ)


def save_shops(g: GameWorld) -> bool:
    """Writes every shop waiting to be saved; False, having logged why, if they couldn't be."""
    return save_prototypes(g, SaveKind.SHP)


def save_guilds(g: GameWorld) -> bool:
    """Writes every guild waiting to be saved; False, having logged why, if they couldn't be."""
    return save_prototypes(g, SaveKind.GLD)


def save_every_prototype(g: GameWorld) -> bool:
    """Writes every mob, object, shop, guild and trigger, and takes them off the list (the harness's save of
    everything, as the game's save_zones() was); False, having logged why, if they couldn't be."""
    try:
        for kind in content_json.CONTENT_KINDS:
            g.world_store.save_range(kind, 0, _HIGHEST, content_json.records_in(g, kind, 0, _HIGHEST))
    except SQLAlchemyError as e:
        mud_log(f"SYSERR: the prototypes couldn't be written: {e}")
        return False
    for kind in _PROTOTYPE_SAVES:
        g.mark_prototypes_saved(kind, g.unsaved_numbers(kind))
    return True


_HIGHEST = 2**31 - 1  # (above any number)


def save_trigger(g: GameWorld, number: int) -> bool:
    """Writes the trigger (taken away, if it's gone); False, having logged why, if it couldn't be."""
    if not save_content(g, "triggers", [number]):
        mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, f"SYSERR: OLC: Can't write trigger {number}.")
        return False
    return True


def save_zone(g: GameWorld, zone: Zone | None) -> bool:
    """Writes the zone, with its rooms and their resets; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    path = _zone_path(zone.number)
    try:
        g.world_store.save("zones", [world_json.zone_file(zone)])
        saved = True
    except SQLAlchemyError as e:
        mud_log(f"SYSERR: zone {zone.number} couldn't be written: {e}")
        saved = False
    if not saved:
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


def create_zone_files(g: GameWorld, vzone_num: zone_vnum) -> str | None:
    """A new zone's files for its mobs and the rest, empty; or, if one can't be written, why not (logged).
    (save_zone() writes the zone's own.)"""
    new_files: tuple[tuple[ContentKind, str, str], ...] = (
        ("mobs", "SYSERR: OLC: Can't write new mob file.", "Could not write mobile file.\r\n"),
        ("objects", "SYSERR: OLC: Can't write new obj file.", "Could not write object file.\r\n"),
        ("shops", "SYSERR: OLC: Can't write new shop file.", "Could not write shop file.\r\n"),
        ("triggers", "SYSERR: OLC: Can't write new trigger file", "Could not write trigger file.\r\n"),
        ("guilds", "SYSERR: OLC: Can't write new guild file", "Could not write guild file.\r\n"),
    )
    _ = (g, vzone_num, new_files)  # (the database has no files to make: a zone's content is its rows)
    return None
