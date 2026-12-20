"""The world's JSON files and the database (the migration's M1): read_world_files() reads a data folder's world, as
the converters and the game before M1 wrote it, for dbat.import_world to put in the database; write_world_files()
writes the database's world back out as the same files, for review, for git, and for the harness, which compares the
world as files.

The files are as they were: a zone and its rooms a file (world/zones/<number>.json), each kind of content a file a
zone (world/mobs/<zone>.json and the rest: the records in the zone's range, in number order), an Area or a prototype a
file, with index.json for the next number."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from pydantic import BaseModel, ValidationError

from dbat.consts import (
    AREA_FILES,
    STRUCTURE_PROTOTYPE_FILES,
    VEHICLE_PROTOTYPE_FILES,
    ZONE_FILES,
)
from dbat.load_error import LoadError
from dbat.storage import content_json, world_json
from dbat.storage.content_json import CONTENT_KINDS
from dbat.storage.files import read as read_file
from dbat.storage.files import replace
from dbat.storage.world import NOT_CONVERTED, NOT_CONVERTED_CONTENT, content_folder
from dbat.storage.world_store import WorldKind, WorldStore

__all__ = ["read_world_files", "write_world_files"]

_LAYOUTS: dict[WorldKind, tuple[str, type[BaseModel]]] = {
    "areas": (AREA_FILES, world_json.AreaFile),
    "structure_prototypes": (STRUCTURE_PROTOTYPE_FILES, world_json.StructurePrototypeFile),
    "vehicle_prototypes": (VEHICLE_PROTOTYPE_FILES, world_json.VehiclePrototypeFile),
}


_WHAT: dict[WorldKind, str] = {
    "areas": "Area",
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
        what = {
            "areas": "Area",
            "structure_prototypes": "structure prototype",
            "vehicle_prototypes": "vehicle prototype",
        }[kind]
        documents[kind] = [_named(model, n, path, what) for n, path in _numbered(data / folder)]
        index = data / folder / "index.json"
        if index.exists():
            following[kind] = world_json.index_loads(str(index), read_file(str(index)))
    return documents, following


def _write(path: Path, text: str, written: set[Path]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace(str(path), text, False):
        raise OSError(f"{path} can't be written")
    written.add(path)


def write_world_files(store: WorldStore, data: Path) -> None:
    """The database's world written to a data folder as its JSON files, each kind's folder holding those alone (a
    file of a zone or record that's gone is removed); OSError if one can't be written."""
    written: set[Path] = set()
    zones = cast("list[world_json.ZoneFile]", store.all("zones"))
    for f in zones:
        _write(data / ZONE_FILES / f"{f.number}.json", world_json.document_text(f), written)
    for kind in CONTENT_KINDS:
        records = store.all(kind)
        for zone in zones:
            held = _in_range(records, zone.lowest, zone.highest)
            text = world_json.document_text(content_json.content_file(kind, zone.number, held))
            _write(data / content_folder(kind) / f"{zone.number}.json", text, written)
    for kind, (folder, _) in _LAYOUTS.items():
        for doc in store.all(kind):
            number = cast("int", getattr(doc, "number"))  # noqa: B009
            _write(data / folder / f"{number}.json", world_json.document_text(doc), written)
        following = store.counter(kind)
        if following is not None:
            _write(data / folder / "index.json", world_json.index_dumps(following), written)
    for folder in (ZONE_FILES, *(content_folder(k) for k in CONTENT_KINDS), *(f for f, _ in _LAYOUTS.values())):
        for _, path in _numbered(data / folder):
            if path not in written:
                os.remove(path)


def _in_range(records: Sequence[BaseModel], low: int, high: int) -> list[BaseModel]:
    return [r for r in records if low <= cast("int", getattr(r, "number")) <= high]  # noqa: B009
