"""Writes the database's world and players out as files, as they were before they were in the database (JSON: one a
zone, each kind of content a file a zone, an Area or prototype a file; help, socials, assemblies, the configuration, the
text pages and the players' files in their old formats): for review, for git, or to import elsewhere with
dbat.import_world and dbat.import_state.

    python -m dbat.export DATA_DIR OUT_DIR [--database FILE]

The database is dbat.sqlite3 in DATA_DIR, or the one the settings name (dbat/settings.py), or --database's. OUT_DIR
gets world/zones, world/mobs and the rest (a file there of a zone or record the database hasn't is removed), and
text/help/help.hlp with its index, misc/socials.new, etc/assemblies, etc/config and text/motd and the other pages; and
the players' files (plrfiles, with its index, plralias, plrvars, intro and sense), each holding those alone."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
from dbat.database.world import SqlWorld
from dbat.settings import SettingsError, load_settings
from dbat.storage.state_files import write_state_files
from dbat.storage.world_files import write_world_files

__all__ = ["export_world", "main"]


def export_world(database: Path, out_dir: Path) -> None:
    """The database's world and players written to out_dir as their files; DatabaseError, SQLAlchemyError or OSError if
    they can't be."""
    engine = open_database(str(database))
    try:
        store = SqlWorld(engine)
        write_world_files(store, out_dir)
        write_state_files(store, out_dir)
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.export", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--database", type=Path)
    args = parser.parse_args(argv)
    try:
        database = args.database or load_settings().database
        export_world(Path(database) if database else args.data_dir / DATABASE_FILE, args.out_dir)
    except (DatabaseError, SettingsError, SQLAlchemyError, OSError) as e:
        print(f"The world wasn't written out: {e}.", file=sys.stderr)
        return 1
    print(f"The world is in {args.out_dir / 'world'}, and the players in {args.out_dir / 'plrfiles'} and beside it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
