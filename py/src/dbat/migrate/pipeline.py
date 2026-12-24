"""The migration's steps (dbat.migrate): a copy of the old data folder made to work in, its old world converted and
read as dbat.import_world reads it, the spec applied, the world put into a new database, and the game's own boot run
on that database as the check. The old folder is only read; the new database is moved into place only if all went
well, and the report is written either way."""

from __future__ import annotations

import contextlib
import io
import os
import shutil
import sqlite3
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from dbat.boot import boot_world
from dbat.consts import (
    AREA_FILES,
    CONFIG_FILE,
    INDEX_FILE,
    LANDING_FILES,
    STRUCTURE_PROTOTYPE_FILES,
    VEHICLE_PROTOTYPE_FILES,
    ZON_PREFIX,
    ZONE_FILES,
)
from dbat.convert_content import ConvertFailed as ContentFailed
from dbat.convert_content import convert_content
from dbat.convert_world import ConvertFailed as WorldFailed
from dbat.convert_world import convert_world
from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
from dbat.database.world import SqlWorld
from dbat.entities.game_world import game_world_create
from dbat.import_world import Imported, ImportFailed, read_world, store_world
from dbat.load_error import LoadError
from dbat.migrate.rules import Applied, Spec, apply_spec
from dbat.storage.content_json import CONTENT_KINDS
from dbat.storage.etc import load_config
from dbat.storage.world import content_folder
from dbat.storage.world_json import ZoneFile
from dbat.util.log import set_logfile

__all__ = ["JSON_FOLDERS", "Migrated", "MigrationFailed", "ZoneShown", "migrate"]

# the world as JSON, as a converter or the game wrote it: left out of the copy, which converts the old files afresh
JSON_FOLDERS = (
    ZONE_FILES,
    *(content_folder(kind) for kind in CONTENT_KINDS),
    AREA_FILES,
    LANDING_FILES,
    STRUCTURE_PROTOTYPE_FILES,
    VEHICLE_PROTOTYPE_FILES,
)
_LEFT_OUT = {DATABASE_FILE, f"{DATABASE_FILE}-wal", f"{DATABASE_FILE}-shm"}


class MigrationFailed(Exception):
    """Why nothing could be migrated at all (the report says why one was stopped)."""


@dataclass(frozen=True)
class ZoneShown:
    number: int
    name: str
    parent: int | None
    planet: str | None
    rooms: int


@dataclass
class Migrated:
    """What the run did: each step's, in order, as far as it got."""

    old: Path
    new: Path
    converted: list[str] = field(default_factory=list[str])  # what the converters said the old files had wrong
    imported: Imported | None = None
    applied: Applied | None = None
    zones: list[ZoneShown] = field(default_factory=list[ZoneShown])
    counts: dict[str, int] = field(default_factory=dict[str, int])  # what went in, by kind
    check: list[str] = field(default_factory=list[str])  # what the game's boot said was wrong (SYSERR)
    stopped: str = ""  # why it was stopped, if it was

    def __bool__(self) -> bool:
        return not self.stopped


def _ignored(old: Path) -> Callable[[str, list[str]], Iterable[str]]:
    json = {old / f.rstrip("/") for f in JSON_FOLDERS}

    def ignore(directory: str, names: list[str]) -> Iterable[str]:
        here = Path(directory)
        return [n for n in names if here / n in json or (here == old and n in _LEFT_OUT)]

    return ignore


def _copy(old: Path, work: Path) -> None:
    """The old folder copied into work, without its JSON world or its database; links copied as what they lead to, so
    that nothing written in work reaches the old folder."""
    shutil.copytree(old, work, symlinks=False, ignore=_ignored(old), dirs_exist_ok=True)


def _syserrs(log: str) -> list[str]:
    lines = (line.partition(" :: ")[2] for line in log.splitlines())
    return list(dict.fromkeys(x.removeprefix("SYSERR: ").strip() for x in lines if x.startswith("SYSERR")))


def _check(work: Path, database: Path) -> list[str]:
    """The game's boot of the world, from the new database: what it said was wrong."""
    log = io.StringIO()
    engine = open_database(str(database))
    before = set_logfile(log)
    try:
        with contextlib.chdir(work):
            g = game_world_create()
            g.world_store = SqlWorld(engine)
            g.config_info.CONFFILE = CONFIG_FILE
            load_config(g)
            boot_world(g)
    except LoadError as e:
        return [*_syserrs(log.getvalue()), f"the game couldn't boot: {e.text()}"]
    finally:
        set_logfile(before)
        engine.dispose()
    return _syserrs(log.getvalue())


def _move(database: Path, new: Path) -> None:
    """The finished database put at new, with what its -wal file held brought in first."""
    with contextlib.closing(sqlite3.connect(database)) as c:
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    for suffix in ("-wal", "-shm"):
        Path(f"{database}{suffix}").unlink(missing_ok=True)
        Path(f"{new}{suffix}").unlink(missing_ok=True)
    os.replace(database, new)


def _run(old: Path, new: Path, spec: Spec, work: Path, done: Migrated) -> None:
    _copy(old, work)
    try:
        world = convert_world(work)
        done.converted += [f"world: {p}" for p in world.problems]
        content = convert_content(work)
        done.converted += [f"content: {p}" for p in content.problems]
        log = io.StringIO()
        before = set_logfile(log)
        try:
            documents, following, done.imported = read_world(work)
        finally:
            set_logfile(before)
        done.converted += [f"import: {p}" for p in _syserrs(log.getvalue())]
    except (WorldFailed, ContentFailed, ImportFailed) as e:
        done.stopped = f"the old world couldn't be read: {e}"
        return
    done.applied = apply_spec(spec, documents)
    done.zones = [
        ZoneShown(z.number, z.name, z.parent, z.planet, len(z.rooms))
        for z in documents.get("zones", [])
        if isinstance(z, ZoneFile)
    ]
    done.counts = {kind: len(docs) for kind, docs in documents.items()}
    if not done.applied:
        done.stopped = "the spec is wrong, or something leads to a room it deletes"
        return
    database = work / DATABASE_FILE
    try:
        store_world(documents, following, database)
    except (ImportFailed, DatabaseError) as e:
        done.stopped = f"the world couldn't be put in the database: {e}"
        return
    done.check = _check(work, database)
    _move(database, new)


def migrate(old: Path, new: Path, spec: Spec, *, replace: bool = False) -> Migrated:
    """The old data folder's world migrated by spec into a new database at new (only if nothing stopped it: see
    Migrated.stopped); MigrationFailed if it can't be started."""
    old, new = old.resolve(), new.resolve()
    if not (old / ZON_PREFIX / INDEX_FILE).is_file():
        raise MigrationFailed(f"{old} has no {ZON_PREFIX}{INDEX_FILE}: it isn't a data folder with an old world")
    if new.is_relative_to(old):
        raise MigrationFailed(f"{new} is in {old}: the old folder is only read")
    if new.exists() and not replace:
        raise MigrationFailed(f"{new} is there already (--replace to replace it)")
    if not new.parent.is_dir():
        raise MigrationFailed(f"{new.parent} isn't a folder")
    done = Migrated(old, new)
    with tempfile.TemporaryDirectory(prefix="dbat-migrate.", dir=new.parent) as work:
        _run(old, new, spec, Path(work) / "data", done)
    return done
