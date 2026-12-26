"""Opening the database: the file made if there's none, and brought up to date by Alembic's migrations."""

from __future__ import annotations

import os
import sqlite3
import time
import weakref
from contextlib import closing
from pathlib import Path
from threading import Lock, Thread

from sqlalchemy import URL, Connection, Engine, create_engine, event, inspect, text
from sqlalchemy.exc import SQLAlchemyError

from dbat.database.tables import HEAD
from dbat.util.log import mud_log

__all__ = ["DATABASE_FILE", "DatabaseError", "make_engine", "open_database"]

DATABASE_FILE = "dbat.sqlite3"  # in the data folder, unless the settings name another
_CHECKPOINT_EVERY = 1000  # commits, reads' among them: the -wal file stays at a few megabytes at most
_CHECKPOINT_TRIES = 20
_BEFORE_FORK_BYTES = (
    8 << 20
)  # a -wal file this large is brought in before a fork (a forked process's commits aren't counted)
_MIGRATIONS = Path(__file__).parent / "migrations"


class DatabaseError(Exception):
    """A database the server can't start with: what's wrong, to be told before it boots."""


def _connected(connection: sqlite3.Connection, _record: object) -> None:
    connection.isolation_level = None  # the driver leaves transactions to us (it would end them at a CREATE TABLE)
    for pragma in (
        "journal_mode = WAL",  # readers, such as a backup, and the game don't wait for each other
        "synchronous = NORMAL",  # safe if the game dies; a power cut may lose the last moments
        "foreign_keys = ON",
        "wal_autocheckpoint = 0",  # (_Checkpoints does it)
        "busy_timeout = 250",  # milliseconds the tick may wait for another program that is writing
    ):
        connection.execute(f"PRAGMA {pragma}")


class _Checkpoints:
    """Brings what has been written since the last time (in the -wal file) into the database file, now and then, on a
    thread of its own: it waits for the disk, which SQLite would otherwise have the tick do, in some unlucky save."""

    def __init__(self, path: str) -> None:
        self._path = path
        self._commits = 0
        self._running = Lock()

    def committed(self, _connection: Connection) -> None:
        self._commits += 1
        if self._commits >= _CHECKPOINT_EVERY and not self._running.locked():
            self._commits = 0
            Thread(target=self._checkpoint, name="checkpoint", daemon=True).start()

    def before_fork(self) -> None:
        """What forked processes (the harness's cases) wrote brought in, if the -wal file has grown: each counts its
        commits, and ends before it would bring them in itself."""
        try:
            grown = os.path.getsize(f"{self._path}-wal") >= _BEFORE_FORK_BYTES
        except OSError:
            return
        if grown:
            self._checkpoint()

    def _checkpoint(self) -> None:
        """Until it has brought in all there is, when the -wal file is used again from its start: what is saved while
        it works is left for another try."""
        if not self._running.acquire(blocking=False):
            return
        try:
            with closing(sqlite3.connect(self._path)) as connection:
                done = -1
                for _ in range(_CHECKPOINT_TRIES):
                    # (passive: it makes no one wait)
                    _, written, brought_in = connection.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
                    if brought_in != written:
                        time.sleep(0.05)
                    elif done == written:
                        return
                    else:  # all there was when it began: looked at again, in case of a save since
                        done = written
        except sqlite3.Error as e:
            mud_log(f"SYSERR: a checkpoint of the database failed: {e}")
        finally:
            self._running.release()


def _begin(connection: Connection) -> None:
    connection.exec_driver_sql("BEGIN")


def make_engine(path: str) -> Engine:
    # (no values in an error: they may be a password's hash or an email)
    # (the file named from where it was opened: the harness changes directories)
    engine = create_engine(URL.create("sqlite", database=os.path.abspath(path)), hide_parameters=True)
    event.listen(engine, "connect", _connected)
    event.listen(engine, "begin", _begin)
    checkpoints = _Checkpoints(os.path.abspath(path))
    event.listen(engine, "commit", checkpoints.committed)
    # a forked process (the harness's cases) opens its own connections, as SQLite needs; its parent's stay its parent's
    ref = weakref.ref(engine)
    kept = weakref.ref(checkpoints)  # (alive while the engine's listener is)
    os.register_at_fork(
        before=lambda: (c := kept()) is not None and c.before_fork(),
        after_in_child=lambda: (e := ref()) is not None and e.dispose(close=False),
    )
    return engine


def _version(connection: Connection) -> str | None:
    """The newest migration it has had."""
    if not inspect(connection).has_table("alembic_version"):
        return None
    return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def _migrate(connection: Connection) -> None:
    from alembic import command
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", str(_MIGRATIONS))
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


def _migrate_safely(connection: Connection) -> None:
    """The migrations, with the foreign keys off as SQLite says a table must be changed: a migration that makes a table
    again (Alembic's batch mode) drops the old one, which would otherwise take with it every row naming it. Refused,
    and nothing changed, if they leave a row naming one that isn't there."""
    connection.rollback()  # (the version's read began one: the pragma does nothing inside a transaction)
    raw = connection.connection.dbapi_connection
    assert raw is not None
    raw.execute("PRAGMA foreign_keys = OFF")
    try:
        with connection.begin():
            _migrate(connection)
            broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            if broken:
                raise DatabaseError(f"the migrations would leave {len(broken)} rows naming rows that aren't there")
    finally:
        raw.execute("PRAGMA foreign_keys = ON")


def open_database(path: str) -> Engine:
    """The database at path, ready for use; DatabaseError if it can't be."""
    from alembic.util import CommandError

    engine = None
    try:
        os.close(os.open(path, os.O_RDWR | os.O_CREAT, 0o600))  # made its owner's alone: it has emails
        engine = make_engine(path)
        with engine.connect() as connection:
            if _version(connection) != HEAD:
                _migrate_safely(connection)
    except (OSError, SQLAlchemyError, CommandError, DatabaseError) as e:
        if engine is not None:
            engine.dispose()
        raise DatabaseError(f"the database {path} can't be opened: {e}") from e
    return engine
