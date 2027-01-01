"""The migration's steps (dbat.migrate): a copy of the old data folder made to work in, its old world converted and
read as dbat.import_world reads it, and its players and the rest of the game's state as dbat.import_state does; the
spec applied to both; the world, the state and the accounts put into a new database; and the game's own boot run on
that database as the check, with every player loaded as the login loads them. The old folder is only read; the new
database is moved into place only if all went well, and the report is written either way."""

from __future__ import annotations

import contextlib
import io
import os
import re
import shutil
import sqlite3
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from pydantic import BaseModel

from dbat.boot import boot_db
from dbat.consts import (
    AREA_FILES,
    CONFIG_FILE,
    INDEX_FILE,
    LANDING_FILES,
    NAMED_PLACES_FILE,
    STRUCTURE_PROTOTYPE_FILES,
    VEHICLE_PROTOTYPE_FILES,
    ZON_PREFIX,
    ZONE_FILES,
)
from dbat.convert_content import ConvertFailed as ContentFailed
from dbat.convert_content import convert_content
from dbat.convert_space import ConvertFailed as PropertyFailed
from dbat.convert_world import ConvertFailed as WorldFailed
from dbat.convert_world import convert_world
from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
from dbat.database.world import SqlWorld
from dbat.entities.character import Character, PlayerSpecials
from dbat.entities.characters import clear_char
from dbat.entities.game_world import game_world_create
from dbat.import_accounts import ImportFailed as AccountsFailed
from dbat.import_accounts import ImportReport, import_accounts, read_accounts
from dbat.import_state import store_state
from dbat.import_world import Imported, ImportFailed, read_world, store_world
from dbat.load_error import LoadError
from dbat.migrate.areas import AreaFailed, RegionMoved, move_region
from dbat.migrate.finish import Finished, clear_marks, finish, resets_of
from dbat.migrate.layout import Layout
from dbat.migrate.property import Property, convert_pods_and_houses
from dbat.migrate.rewrite import NAMING, Rewritten, rewrite
from dbat.migrate.rules import Applied, Settled, Spec, apply_spec, room_number, settle_state
from dbat.migrate.space import SpaceMoved, move_space
from dbat.migrate.zones import Rezoned, rezone
from dbat.storage import kept_json
from dbat.storage.content_json import CONTENT_KINDS
from dbat.storage.etc import load_config
from dbat.storage.player_accounts import Owned, own_players
from dbat.storage.players import load_player
from dbat.storage.rent import load_rent
from dbat.storage.state_files import read_state_files
from dbat.storage.world import content_folder
from dbat.storage.world_json import ZoneFile
from dbat.storage.world_store import WorldKind
from dbat.structs import GameWorld
from dbat.util.log import set_logfile

__all__ = ["JSON_FOLDERS", "Migrated", "MigrationFailed", "ZoneShown", "migrate", "rewrite_tiles"]

# the world as JSON, as a converter or the game wrote it: left out of the copy, which converts the old files afresh
JSON_FOLDERS = (
    ZONE_FILES,
    *(content_folder(kind) for kind in CONTENT_KINDS),
    AREA_FILES,
    LANDING_FILES,
    NAMED_PLACES_FILE,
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
class PlayersChecked:
    """Every player loaded from the new database as the login loads them, with what they carry."""

    loaded: int = 0
    cleaned: list[str] = field(default_factory=list[str])  # who the boot cleaned out (deleted, or away too long)
    no_file: list[str] = field(default_factory=list[str])  # in the player index, with no player file
    not_indexed: list[str] = field(default_factory=list[str])  # a player file the index doesn't name: never loaded
    not_loaded: list[str] = field(default_factory=list[str])  # whose file couldn't be read
    at_start: list[str] = field(default_factory=list[str])  # whose place is gone: they enter where mortals start
    objects: int = 0  # what they carry, loaded
    records: int = 0  # what their rent files hold


@dataclass
class Migrated:
    """What the run did: each step's, in order, as far as it got."""

    old: Path
    new: Path
    converted: list[str] = field(default_factory=list[str])  # what the converters said the old files had wrong
    commoners: list[int] = field(default_factory=list[int])  # mobs whose sensei the game doesn't know, now Commoners
    imported: Imported | None = None
    state: dict[str, int] = field(default_factory=dict[str, int])  # the state's documents, by kind
    applied: Applied | None = None
    settled: Settled | None = None
    owned: Owned | None = None  # whose the players are
    accounts: ImportReport | None = None
    zones: list[ZoneShown] = field(default_factory=list[ZoneShown])
    counts: dict[str, int] = field(default_factory=dict[str, int])  # what went in, by kind
    check: list[str] = field(default_factory=list[str])  # what the game's boot said was wrong (SYSERR)
    players: PlayersChecked | None = None
    pods_and_houses: Property | None = None  # what became of the pods and capsule houses
    rewritten: Rewritten | None = None  # what named a deleted room, or one now a tile, and what was done
    regions: list[RegionMoved] = field(default_factory=list[RegionMoved])  # what became of the spec's RegionAreas
    space: SpaceMoved | None = None  # what became of space (the spec's SpaceArea)
    marks_cleared: int = 0  # rooms that had BFS_MARK saved (the old search's)
    rezoned: Rezoned | None = None  # what the zone layout did
    finished: Finished | None = None  # the empty zones deleted, and the resets checked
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


def syserrs(log: str) -> list[str]:
    lines = (line.partition(" :: ")[2] for line in log.splitlines())
    return list(dict.fromkeys(x.removeprefix("SYSERR: ").strip() for x in lines if x.startswith("SYSERR")))


def _check(work: Path, database: Path) -> tuple[list[str], PlayersChecked | None]:
    """The game's boot from the new database, and each player loaded: what the boot said was wrong, and what came of
    the players. On a copy of the database, as booting and loading a player save."""
    checked = work / f"check.{DATABASE_FILE}"
    _checkpoint(database)
    shutil.copyfile(database, checked)
    log = io.StringIO()
    engine = open_database(str(checked))
    before = set_logfile(log)
    try:
        with contextlib.chdir(work):
            g = game_world_create()
            g.world_store = SqlWorld(engine)
            g.config_info.CONFFILE = CONFIG_FILE
            load_config(g)
            g.no_rent_check = True  # (what every player keeps is counted, a timed-out rent file too)
            had = {k for doc in g.world_store.all("characters") if isinstance(k := getattr(doc, "key"), str)}  # noqa: B009
            boot_db(g)
            booted = syserrs(log.getvalue())
            players = _players(g, had)
    except LoadError as e:
        return [*syserrs(log.getvalue()), f"the game couldn't boot: {e.text()}"], None
    finally:
        set_logfile(before)
        engine.dispose()
        for suffix in ("", "-wal", "-shm"):
            Path(f"{checked}{suffix}").unlink(missing_ok=True)
    return booted, players


_RECORD = re.compile(r"^#-?\d+\s*$", re.M)  # an object's record, in a rent file


def _players(g: GameWorld, had: set[str]) -> PlayersChecked:
    """Each player in the index loaded, placed where the login places them, and given what they carry; had: whose
    player files there were before the boot (which cleans out some, as at every boot)."""
    from dbat.dg.registry import register_character
    from dbat.net.login import start_room

    checked = PlayersChecked()
    there = {k for doc in g.world_store.all("characters") if isinstance(k := getattr(doc, "key"), str)}  # noqa: B009
    checked.cleaned = sorted(had - there)
    checked.not_indexed = sorted(there - {entry.name.lower() for entry in g.player_table})
    for entry in list(g.player_table):
        if not entry.name:
            continue  # (one the boot cleaned out)
        if entry.name.lower() not in there:
            if entry.name.lower() not in had:
                checked.no_file.append(entry.name)
            continue
        ch = Character(g)
        clear_char(ch)
        ch.player_specials = PlayerSpecials()
        if load_player(entry.name, ch) < 0:
            checked.not_loaded.append(entry.name)
            continue
        checked.loaded += 1
        if not ch.load_room.exists():
            checked.at_start.append(entry.name)
        ch.id = ch.idnum
        register_character(ch)
        ch.put_at(start_room(ch))
        before = len(g.objects)
        if load_rent(ch) >= 0:
            checked.objects += len(g.objects) - before
        kept = g.world_store.get("rents", entry.name.lower())
        if kept is not None:
            checked.records += len(_RECORD.findall(kept_json.rent_text(cast("kept_json.RentDocument", kept))))
        ch.extract()
    return checked


def _checkpoint(database: Path) -> None:
    """What the database's -wal file holds brought into it."""
    with contextlib.closing(sqlite3.connect(database)) as c:
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def _move(database: Path, new: Path) -> None:
    """The finished database put at new, with what its -wal file held brought in first."""
    _checkpoint(database)
    for suffix in ("-wal", "-shm"):
        Path(f"{database}{suffix}").unlink(missing_ok=True)
        Path(f"{new}{suffix}").unlink(missing_ok=True)
    os.replace(database, new)


def _run(old: Path, new: Path, spec: Spec, layout: Layout, work: Path, done: Migrated) -> None:
    _copy(old, work)
    try:
        world = convert_world(work)
        done.converted += [f"world: {p}" for p in world.problems]
        content = convert_content(work)
        done.converted += [f"content: {p}" for p in content.problems]
        done.commoners = content.commoners
        log = io.StringIO()
        before = set_logfile(log)
        try:
            documents, following, done.imported = read_world(work)
        finally:
            set_logfile(before)
        done.converted += [f"import: {p}" for p in syserrs(log.getvalue())]
    except (WorldFailed, ContentFailed, ImportFailed) as e:
        done.stopped = f"the old world couldn't be read: {e}"
        return
    try:
        state, state_following = read_state_files(work)
    except LoadError as e:
        done.stopped = f"the old players' files couldn't be read: {e.text()}"
        return
    done.state = {kind: len(docs) for kind, docs in state.items()}
    has_accounts = any(work.glob("user/*/*.usr"))
    try:
        done.owned = own_players(state, read_accounts(work) if has_accounts else [])
    except AccountsFailed as e:
        done.stopped = f"the accounts couldn't be read: {e}"
        return
    if done.owned.blocked:
        done.stopped = "a player's account can't be told (the report names them)"
        return
    done.marks_cleared = clear_marks(documents)
    resets = resets_of(cast("list[ZoneFile]", documents.get("zones", [])))
    done.applied = apply_spec(spec, documents)
    done.settled = settle_state(done.applied, state, _mortal_start(documents))
    done.zones = _shown(documents)
    done.counts = {kind: len(docs) for kind, docs in documents.items()}
    done.rewritten, _ = rewrite(documents | state, {}, done.applied.deleted)
    if not done.applied or done.settled.blocked or not done.rewritten:
        done.stopped = "the spec is wrong, or something names a room it deletes"
        return
    database = work / DATABASE_FILE
    try:
        store_world(documents, following, database)
    except (ImportFailed, DatabaseError) as e:
        done.stopped = f"the world couldn't be put in the database: {e}"
        return
    if has_accounts:  # (before the players, who are theirs)
        try:
            done.accounts = import_accounts(work, database)
        except (AccountsFailed, DatabaseError) as e:
            done.stopped = f"the accounts couldn't be put in the database: {e}"
            return
    try:
        store_state(state, state_following, database)
    except (ImportFailed, DatabaseError) as e:
        done.stopped = f"the players couldn't be put in the database: {e}"
        return
    try:
        done.pods_and_houses = convert_pods_and_houses(work, database)
    except (PropertyFailed, LoadError, DatabaseError) as e:
        done.stopped = f"the pods and capsule houses couldn't be made: {e.text() if isinstance(e, LoadError) else e}"
        return
    try:
        done.rewritten.add(rewrite_tiles(database, done.pods_and_houses))
    except DatabaseError as e:
        done.stopped = f"what names the rooms made into tiles couldn't be rewritten: {e}"
        return
    for region in spec.areas:
        try:
            done.regions.append(move_region(work, database, region))
        except (AreaFailed, LoadError, DatabaseError) as e:
            done.stopped = f"{region.name} couldn't be made an Area: {e.text() if isinstance(e, LoadError) else e}"
            return
    if spec.space is not None:
        try:
            done.space = move_space(work, database, spec.space)
        except (AreaFailed, LoadError, DatabaseError) as e:
            done.stopped = f"space couldn't be made an Area: {e.text() if isinstance(e, LoadError) else e}"
            return
    if layout.zone:
        try:
            done.rezoned = rezone(database, layout)
        except DatabaseError as e:
            done.stopped = f"the zone layout couldn't be applied: {e}"
            return
        if not done.rezoned:
            done.stopped = "the zone layout is wrong for the world (the report lists why)"
            return
    try:
        done.finished = finish(database, resets, done.applied.deleted | done.pods_and_houses.tiles.keys()
                               | done.pods_and_houses.done_with,
                               set(done.rezoned.retimed) if done.rezoned is not None else set())  # fmt: skip
    except DatabaseError as e:
        done.stopped = f"the empty zones couldn't be deleted: {e}"
        return
    _recount(database, done)
    if not done.finished:
        done.stopped = "a room's resets aren't run as they were (the report lists them)"
        return
    done.check, done.players = _check(work, database)
    _move(database, new)


def rewrite_tiles(database: Path, made: Property) -> Rewritten:
    """What names a room made into a tile (by the pods and capsule houses), in the new database, rewritten."""
    if not made.tiles:
        return Rewritten()
    store = SqlWorld(open_database(str(database)))
    try:
        documents: dict[WorldKind, list[BaseModel]] = {kind: store.all(kind) for kind in NAMING}
        done, changed = rewrite(documents, made.tiles, set(), done_with=made.done_with, gone=made.gone)
        for kind, docs in changed.items():
            store.save(kind, docs)
    finally:
        store.close()
    return done


def _shown(documents: dict[WorldKind, list[BaseModel]]) -> list[ZoneShown]:
    return [
        ZoneShown(z.number, z.name, z.parent, z.planet, len(z.rooms))
        for z in documents.get("zones", [])
        if isinstance(z, ZoneFile)
    ]


def _recount(database: Path, done: Migrated) -> None:
    """The zones and Areas, as the steps after the spec (the Areas made, the empty zones deleted) left them."""
    store = SqlWorld(open_database(str(database)))
    try:
        documents: dict[WorldKind, list[BaseModel]] = {kind: store.all(kind) for kind in ("zones", "areas")}
    finally:
        store.close()
    done.zones = _shown(documents)
    done.counts |= {kind: len(docs) for kind, docs in documents.items()}


def _mortal_start(documents: dict[WorldKind, list[BaseModel]]) -> int:
    """Where mortals start, as the configuration has it: where a player in a deleted room goes."""
    config = documents.get("config", [])
    start = room_number(cast("int | str", getattr(config[0], "mortal_start_room"))) if config else None  # noqa: B009
    return start if start is not None else 300


def migrate(old: Path, new: Path, spec: Spec, *, replace: bool = False, layout: Layout | None = None) -> Migrated:
    """The old data folder's world migrated by spec into a new database at new, its zones laid out by the layout if
    one is given (dbat/migrate/layout.py; only if nothing stopped it: see Migrated.stopped); MigrationFailed if it
    can't be started."""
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
        _run(old, new, spec, layout or Layout(), Path(work) / "data", done)
    return done
