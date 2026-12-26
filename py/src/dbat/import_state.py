"""Puts the players' files (plrfiles, with its index, plralias, plrvars, intro and sense), what is kept of objects
(plrobjs, house, structures and vehicles) and the rest of etc (the clock, the toplist, the bans, the disabled
commands, the house control file, the mail, the auction, the boards, and the logs players write to in misc), as the
game before M2 wrote them, or dbat.export, into the database, in place of the state it had:

    python -m dbat.import_state DATA_DIR [--database FILE]

The database is dbat.sqlite3 in DATA_DIR, or the one the settings name (dbat/settings.py), or --database's. Every
player goes in, or none; then each kind is read back and compared with its files. A player is the account whose
slots list them, of the accounts the database has (dbat.import_accounts first), or none
(dbat/storage/player_accounts.py); what is a player's without the player is left out. The files are left as they are,
and it can be run again: the accounts and the world stay. Shut the game down first."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from dbat.database.accounts import find_account
from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
from dbat.database.tables import accounts
from dbat.database.world import SqlWorld
from dbat.import_world import ImportFailed
from dbat.load_error import LoadError
from dbat.net.accounts import Account
from dbat.settings import SettingsError, load_settings
from dbat.storage.player_accounts import own_players
from dbat.storage.state_files import read_state_files
from dbat.storage.world_store import WorldKind

__all__ = ["import_state", "main", "store_state"]


def import_state(data_dir: Path, database: Path | None = None) -> dict[WorldKind, int]:
    """The players' files in data_dir put into the database, in place of its players: how many of each kind went in.
    ImportFailed if nothing did."""
    try:
        documents, following = read_state_files(data_dir)
    except LoadError as e:
        raise ImportFailed(e.text()) from None
    database = database or data_dir / DATABASE_FILE
    own_players(documents, _accounts(database), leave_out=False)
    store_state(documents, following, database)
    return {kind: len(docs) for kind, docs in documents.items()}


def _accounts(database: Path) -> list[Account]:
    """The accounts the database has, with their slots."""
    engine = open_database(str(database))
    try:
        with engine.begin() as connection:
            keys = connection.execute(select(accounts.c.key).order_by(accounts.c.id)).scalars().all()
            return [a for key in keys if (a := find_account(connection, key)) is not None]
    except SQLAlchemyError as e:
        raise ImportFailed(f"the database refused: {e.__cause__ or e}") from e
    finally:
        engine.dispose()


def store_state(documents: dict[WorldKind, list[BaseModel]], following: dict[WorldKind, int], database: Path) -> None:
    """The state's documents (read_state_files()) put into the database in place of its state, and read back:
    ImportFailed if they didn't come back the same."""
    engine = open_database(str(database))
    try:
        store = SqlWorld(engine)
        store.replace_state(documents, following)
        for kind, docs in documents.items():
            if store.all(kind) != docs:
                raise ImportFailed(f"the {kind} didn't come back from the database as they are in their files")
        for kind, n in following.items():
            if store.counter(kind) != n:
                raise ImportFailed(f"the {kind}' next number didn't come back from the database as its index has it")
    except SQLAlchemyError as e:
        raise ImportFailed(f"the database refused: {e.__cause__ or e}") from e
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.import_state", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--database", type=Path)
    args = parser.parse_args(argv)
    try:
        database = args.database or load_settings().database
        counts = import_state(args.data_dir, Path(database) if database else None)
    except (ImportFailed, DatabaseError, SettingsError) as e:
        print(f"Nothing was imported: {e}.", file=sys.stderr)
        return 1
    print("Imported: " + ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in counts.items()) + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
