"""The world's JSON files and the database (the migration's M1): read_world_files() reads a data folder's world, as
the converters and the game before M1 wrote it, for dbat.import_world to put in the database; write_world_files()
writes the database's world back out as the same files, for review, for git, and for the harness, which compares the
world as files.

The files are as they were: a zone and its rooms a file (world/zones/<number>.json); each kind of content, which
belongs to no zone, a file a hundred numbers (world/mobs/<number // 100>.json and the rest, in number order: as a zone
of a hundred had them; any file is read); an Area or a prototype a file, with index.json for the next number; every
named place one file, world/named_places.json, by name. The
game's tables (M1b) are their old files: text/help/help.hlp (read from every file text/help/index lists),
misc/socials.new (read from the old form if the configuration says), etc/assemblies, etc/config and the text pages
(text/motd and the rest); and (M2c) etc/levels, text/contexthelp and misc/xnames."""

from __future__ import annotations

import contextlib
import io
import os
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from pydantic import BaseModel, ValidationError

from dbat.consts import (
    AREA_FILES,
    ASSEMBLIES_FILE,
    CONFIG_FILE,
    HELP_FILE,
    HLP_PREFIX,
    INDEX_FILE,
    LANDING_FILES,
    NAMED_PLACES_FILE,
    SOCMESS_FILE,
    SOCMESS_FILE_NEW,
    STRUCTURE_PROTOTYPE_FILES,
    VEHICLE_PROTOTYPE_FILES,
    ZONE_FILES,
    BootMode,
)
from dbat.entities.game_world import game_world_create
from dbat.legacy import assemblies, config, help, socials
from dbat.load_error import LoadError
from dbat.olc.cedit import config_text
from dbat.storage import content_json, files, game_json, world_json
from dbat.storage.content_json import CONTENT_KINDS
from dbat.storage.etc import load_assemblies_file, load_config
from dbat.storage.files import read as read_file
from dbat.storage.files import replace
from dbat.storage.state_files import read_etc_files, write_etc_files
from dbat.storage.text import PAGES as TEXT_PAGES
from dbat.storage.text import load_help, load_socials, load_socials_file
from dbat.storage.world import NOT_CONVERTED, NOT_CONVERTED_CONTENT, boot_index, content_folder
from dbat.storage.world_store import WorldKind, WorldStore
from dbat.structs import Assembly, AssemblyComponent, GameWorld
from dbat.systems.config import load_default_config
from dbat.util.log import set_logfile
from dbat.vnum import obj_vnum

__all__ = ["read_game_files", "read_world_files", "write_game_files", "write_world_files"]

_LAYOUTS: dict[WorldKind, tuple[str, type[BaseModel]]] = {
    "areas": (AREA_FILES, world_json.AreaFile),
    "landing_sites": (LANDING_FILES, world_json.LandingSiteFile),
    "structure_prototypes": (STRUCTURE_PROTOTYPE_FILES, world_json.StructurePrototypeFile),
    "vehicle_prototypes": (VEHICLE_PROTOTYPE_FILES, world_json.VehiclePrototypeFile),
}


_WHAT: dict[WorldKind, str] = {
    "areas": "Area",
    "landing_sites": "landing site",
    "structure_prototypes": "structure prototype",
    "vehicle_prototypes": "vehicle prototype",
}


def _numbered(folder: Path) -> list[tuple[int, Path]]:
    if not folder.is_dir():
        return []
    return sorted((int(p.stem), p) for p in folder.glob("*.json") if p.stem.isdecimal())


def _parsed(model: type[BaseModel], path: Path) -> BaseModel:
    try:
        return model.model_validate_json(read_file(str(path)))
    except OSError:
        raise LoadError(str(path), 0, "can't be opened") from None
    except ValidationError as e:
        raise LoadError(str(path), 0, str(e.errors(include_url=False)[0]["msg"])) from None


def _named(model: type[BaseModel], number: int, path: Path, what: str) -> BaseModel:
    """A file's document, which must be the one its name says."""
    doc = _parsed(model, path)
    held = cast("int", getattr(doc, "number"))  # noqa: B009
    if held != number:
        raise LoadError(str(path), 0, f"holds {what} #{held}: its name and its number must agree")
    return doc


def read_world_files(data: Path) -> tuple[dict[WorldKind, list[BaseModel]], dict[WorldKind, int]]:
    """A data folder's world as its JSON files hold it: each kind's documents, and the next numbers the indexes keep;
    LoadError if a file can't be read, isn't the one its name says, or a record is in two files."""
    documents: dict[WorldKind, list[BaseModel]] = {}
    following: dict[WorldKind, int] = {}
    if not (data / ZONE_FILES).is_dir():
        raise LoadError(str(data / ZONE_FILES), 0, NOT_CONVERTED)
    zones = _numbered(data / ZONE_FILES)
    if not zones:
        raise LoadError(str(data / ZONE_FILES), 0, "there are no zones")
    documents["zones"] = [_named(world_json.ZoneFile, n, path, "zone") for n, path in zones]
    for kind in CONTENT_KINDS:
        if not (data / content_folder(kind)).is_dir():
            raise LoadError(str(data / content_folder(kind)), 0, NOT_CONVERTED_CONTENT)
        records: dict[int, BaseModel] = {}
        for n, path in _numbered(data / content_folder(kind)):
            held = _parsed(content_json.content_file_model(kind), path)
            if cast("int", getattr(held, "zone")) != n:  # noqa: B009
                raise LoadError(str(path), 0, "its zone and its name must agree")
            for record in getattr(held, kind):
                number = cast("int", record.number)
                if number in records:
                    raise LoadError(str(path), 0, f"#{number} is in another zone's file too")
                records[number] = record
        documents[kind] = [records[n] for n in sorted(records)]
    for kind, (folder, model) in _LAYOUTS.items():
        what = _WHAT[kind]
        documents[kind] = [_named(model, n, path, what) for n, path in _numbered(data / folder)]
        index = data / folder / "index.json"
        if index.exists():
            following[kind] = world_json.index_loads(str(index), read_file(str(index)))
    named = data / NAMED_PLACES_FILE
    if named.exists():
        places = cast("world_json.NamedPlacesFile", _parsed(world_json.NamedPlacesFile, named)).places
        if len({p.name for p in places}) < len(places):
            raise LoadError(str(named), 0, "a name is there twice")
        ordered: list[world_json.NamedPlaceFile] = sorted(places, key=lambda p: p.name)
        documents["named_places"] = list[BaseModel](ordered)
    documents |= read_game_files(data, documents["triggers"], documents["objects"])
    return documents, following


def _write(path: Path, text: str, written: set[Path]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace(str(path), text, False):
        raise OSError(f"{path} can't be written")
    written.add(path)


BLOCK = 100  # the numbers a content file holds


def write_world_files(store: WorldStore, data: Path) -> None:
    """The database's world written to a data folder as its JSON files, each kind's folder holding those alone (a
    file of a zone or record that's gone is removed); OSError if one can't be written."""
    written: set[Path] = set()
    zones = cast("list[world_json.ZoneFile]", store.all("zones"))
    for f in zones:
        _write(data / ZONE_FILES / f"{f.number}.json", world_json.document_text(f), written)
    for kind in CONTENT_KINDS:  # (they belong to no zone: a file a hundred numbers, as a zone of a hundred had)
        blocks: dict[int, list[BaseModel]] = {}
        for record in store.all(kind):
            blocks.setdefault(cast("int", getattr(record, "number")) // BLOCK, []).append(record)  # noqa: B009
        for block, held in sorted(blocks.items()):
            text = world_json.document_text(content_json.content_file(kind, block, held))
            _write(data / content_folder(kind) / f"{block}.json", text, written)
    for kind, (folder, _) in _LAYOUTS.items():
        for doc in store.all(kind):
            number = cast("int", getattr(doc, "number"))  # noqa: B009
            _write(data / folder / f"{number}.json", world_json.document_text(doc), written)
        following = store.counter(kind)
        if following is not None:
            _write(data / folder / "index.json", world_json.index_dumps(following), written)
    places = cast("list[world_json.NamedPlaceFile]", store.all("named_places"))
    if places:
        held = world_json.NamedPlacesFile(format=1, places=sorted(places, key=lambda p: p.name))
        _write(data / NAMED_PLACES_FILE, world_json.document_text(held), written)
    elif (data / NAMED_PLACES_FILE).exists():
        os.remove(data / NAMED_PLACES_FILE)
    for folder in (ZONE_FILES, *(content_folder(k) for k in CONTENT_KINDS), *(f for f, _ in _LAYOUTS.values())):
        for _, path in _numbered(data / folder):
            if path not in written:
                os.remove(path)
    write_game_files(store, data)


# ---- the game's tables (help, socials, assemblies, the configuration, the text pages): their old files ----


def read_game_files(
    data: Path, triggers: Sequence[BaseModel], objects: Sequence[BaseModel]
) -> dict[WorldKind, list[BaseModel]]:
    """A data folder's help, socials, assemblies, configuration and text pages, read from their old files as the game
    before M1b read them (an assembly's components by the objects given); LoadError if one can't be read. What isn't
    there is none (the configuration: the defaults)."""
    g = game_world_create()
    with contextlib.chdir(data):
        g.config_info.CONFFILE = CONFIG_FILE
        load_default_config(g)
        if os.path.exists(CONFIG_FILE):
            config.loads(g, files.open_text(CONFIG_FILE))
        found: dict[WorldKind, list[BaseModel]] = {"config": [game_json.config_document(g)]}
        if os.path.exists(f"{HLP_PREFIX}{INDEX_FILE}"):
            boot_index(g, BootMode.HLP)
        found["help"] = [game_json.help_document(e) for e in g.help_table if not e.duplicate]
        if os.path.exists(SOCMESS_FILE_NEW if g.config_info.operation.use_new_socials else SOCMESS_FILE):
            load_socials_file(g)
        found["socials"] = [game_json.social_document(s) for s in g.soc_mess_list[: g.top_of_socialt + 1]]
        content_json.load_records(g, "triggers", "triggers", triggers)
        content_json.load_records(g, "objects", "objects", objects)
        if os.path.exists(ASSEMBLIES_FILE):
            load_assemblies_file(g)
        found["assemblies"] = [
            game_json.assembly_document(a) for a in sorted(g.assemblies, key=lambda a: a.lVnum)
        ]  # (in the database's order: their products', and the pages' names)
        found["text_pages"] = [
            game_json.TextPageDocument(name=keyword, text=files.read(path))
            for keyword, path, *_ in sorted(TEXT_PAGES)
            if os.path.exists(path)
        ]
    return found | read_etc_files(data, state=False)


def _game_from(store: WorldStore) -> GameWorld:
    """A game with the database's help, socials, assemblies and configuration, to write them out as their files."""
    g = game_world_create()
    g.world_store = store
    g.config_info.CONFFILE = CONFIG_FILE
    load_config(g)
    if store.all("help"):
        load_help(g)
    load_socials(g)
    g.assemblies = [  # (as they are: their objects aren't loaded, nor needed)
        Assembly(
            lVnum=game_json.assembly_product(d),
            uchAssemblyType=game_json.assembly_type(d),
            components=[AssemblyComponent(c.extract, c.in_the_room, obj_vnum(c.object)) for c in d.components],
        )
        for d in cast("list[game_json.AssemblyDocument]", store.all("assemblies"))
    ]
    return g


def write_game_files(store: WorldStore, data: Path) -> None:
    """The database's help, socials, assemblies, configuration and text pages written to a data folder as their old
    files, as the game before M1b saved them; OSError if one can't be written."""
    written: set[Path] = set()
    before = set_logfile(io.StringIO())  # (making the game to write from logs what a boot would)
    try:
        g = _game_from(store)
    finally:
        set_logfile(before)
    if g.help_table:
        _write(data / HLP_PREFIX / HELP_FILE, help.dumps(g), written)
        _write(data / f"{HLP_PREFIX}{INDEX_FILE}", f"{HELP_FILE}\n$~\n", written)  # (that file alone)
    if g.top_of_socialt >= 0:
        _write(data / SOCMESS_FILE_NEW, socials.dumps(g), written)
    if g.assemblies:
        _write(data / ASSEMBLIES_FILE, assemblies.dumps(g), written)
    if store.all("config"):
        _write(data / CONFIG_FILE, config_text(g), written)
    for page in cast("list[game_json.TextPageDocument]", store.all("text_pages")):
        path = next(p for keyword, p, *_ in TEXT_PAGES if keyword == page.name)
        _write(data / path, page.text, written)
    write_etc_files(store, data, state=False)
