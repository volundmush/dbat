"""Puts the world's files (world/zones, world/mobs and the rest, as dbat.convert_world and dbat.convert_content
write them, or dbat.export; and help, socials, assemblies, etc/config and the text pages, in the game's old files)
into the database, in place of the world it had:

    python -m dbat.import_world DATA_DIR [--database FILE]

The database is dbat.sqlite3 in DATA_DIR, or the one the settings name (dbat/settings.py), or --database's. The whole
world goes in, or none of it; then each kind is read back and compared with its files. The old world's planet room
flags go in as planet zones (storage/planets.py), and its tables of where to land, launch and warp as landing sites
and the planets' settings (storage/landing.py), and the places its code named by a room's number as named places
(storage/named_places.py); each room an old house record names (etc/hcontrol) becomes a Save
Room (storage/save_rooms.py). The files are left as they are, and it can be run again: the
accounts and everything else in the database stay. Shut the game down first."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
from dbat.database.world import SqlWorld
from dbat.load_error import LoadError
from dbat.settings import SettingsError, load_settings
from dbat.storage.landing import LandingMade, landing_from_tables
from dbat.storage.named_places import named_places_from_tables
from dbat.storage.planets import PlanetsMade, planets_from_flags
from dbat.storage.save_rooms import SaveRoomsMade, save_rooms_from_houses
from dbat.storage.world_files import read_world_files
from dbat.storage.world_store import WorldKind

__all__ = ["ImportFailed", "Imported", "import_world", "main", "read_world", "store_world"]


class ImportFailed(Exception):
    """Why nothing was imported."""


@dataclass(frozen=True)
class Imported:
    counts: dict[WorldKind, int]  # how many of each kind went in
    planets: PlanetsMade  # what the planet flags made
    landing: LandingMade  # what the old landing tables made
    save_rooms: SaveRoomsMade  # what the old house records made
    named_places: int = 0  # the old named places made (those the files didn't have)


def import_world(data_dir: Path, database: Path | None = None) -> Imported:
    """The world's files in data_dir put into the database, in place of its world; ImportFailed if nothing was."""
    documents, following, imported = read_world(data_dir)
    store_world(documents, following, database or data_dir / DATABASE_FILE)
    return imported


def read_world(data_dir: Path) -> tuple[dict[WorldKind, list[BaseModel]], dict[WorldKind, int], Imported]:
    """The world's files in data_dir as the import puts them in (the old planet flags, landing tables and house records
    made over), with the next numbers the indexes keep, and what was made; ImportFailed if they can't be read."""
    try:
        documents, following = read_world_files(data_dir)
    except LoadError as e:
        raise ImportFailed(e.text()) from None
    planets = planets_from_flags(documents)
    landing = landing_from_tables(documents)
    save_rooms = save_rooms_from_houses(documents, data_dir)
    named = named_places_from_tables(documents)
    return (
        documents,
        following,
        Imported({kind: len(docs) for kind, docs in documents.items()}, planets, landing, save_rooms, named),
    )


def store_world(documents: dict[WorldKind, list[BaseModel]], following: dict[WorldKind, int], database: Path) -> None:
    """The documents put into the database in place of its world, then each kind read back and compared;
    ImportFailed if nothing was."""
    engine = open_database(str(database))
    try:
        store = SqlWorld(engine)
        store.replace_all(documents, following)
        for kind, docs in documents.items():
            if store.all(kind) != docs:
                raise ImportFailed(f"the {kind} didn't come back from the database as they are in their files")
    except SQLAlchemyError as e:
        raise ImportFailed(f"the database refused: {e.__cause__ or e}") from e
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.import_world", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--database", type=Path)
    args = parser.parse_args(argv)
    try:
        database = args.database or load_settings().database
        imported = import_world(args.data_dir, Path(database) if database else None)
    except (ImportFailed, DatabaseError, SettingsError) as e:
        print(f"Nothing was imported: {e}.", file=sys.stderr)
        return 1
    print("Imported: " + ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in imported.counts.items()) + ".")
    if imported.planets:
        print(f"The planet flags: {imported.planets.text()}.")
    if imported.landing:
        print(f"Landing: {imported.landing.text()}.")
    if imported.save_rooms:
        print(f"Houses: {imported.save_rooms.text()}.")
    if imported.named_places:
        print(f"Named places: {imported.named_places} made from the old code's rooms.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
