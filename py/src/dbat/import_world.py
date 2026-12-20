"""Puts the world's files (world/zones, world/mobs and the rest, as dbat.convert_world and dbat.convert_content
write them, or dbat.export; and help, socials, assemblies, etc/config and the text pages, in the game's old files)
into the database, in place of the world it had:

    python -m dbat.import_world DATA_DIR [--database FILE]

The database is dbat.sqlite3 in DATA_DIR, or the one the settings name (dbat/settings.py), or --database's. The whole
world goes in, or none of it; then each kind is read back and compared with its files. The files are left as they
are, and it can be run again: the accounts and everything else in the database stay. Shut the game down first."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
from dbat.database.world import SqlWorld
from dbat.load_error import LoadError
from dbat.settings import SettingsError, load_settings
from dbat.storage.world_files import read_world_files
from dbat.storage.world_store import WorldKind

__all__ = ["ImportFailed", "import_world", "main"]


class ImportFailed(Exception):
    """Why nothing was imported."""


def import_world(data_dir: Path, database: Path | None = None) -> dict[WorldKind, int]:
    """The world's files in data_dir put into the database, in place of its world: how many of each kind went in.
    ImportFailed if nothing did."""
    try:
        documents, following = read_world_files(data_dir)
    except LoadError as e:
        raise ImportFailed(e.text()) from None
    engine = open_database(str(database or data_dir / DATABASE_FILE))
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
    return {kind: len(docs) for kind, docs in documents.items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.import_world", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--database", type=Path)
    args = parser.parse_args(argv)
    try:
        database = args.database or load_settings().database
        counts = import_world(args.data_dir, Path(database) if database else None)
    except (ImportFailed, DatabaseError, SettingsError) as e:
        print(f"Nothing was imported: {e}.", file=sys.stderr)
        return 1
    print("Imported: " + ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in counts.items()) + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
