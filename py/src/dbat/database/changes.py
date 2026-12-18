"""The history of changes in the database: the ChangeLog (storage/changes.py) a server has."""

from __future__ import annotations

from sqlalchemy import Engine, insert, select
from sqlalchemy.exc import SQLAlchemyError

from dbat.database.tables import changes
from dbat.storage.changes import Action, Change, Kind
from dbat.util.log import mud_log

__all__ = ["SqlChanges"]


class SqlChanges:
    __slots__ = ("_engine",)

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def record(
        self, account: str, time: int, kind: Kind, key: str, action: Action, before: str | None, after: str | None
    ) -> Change | None:
        values = {"account": account, "time": time, "kind": kind, "key": key, "action": action}
        try:
            with self._engine.begin() as connection:
                made = connection.execute(insert(changes).values(**values, before=before, after=after))
                key_ = made.inserted_primary_key
        except SQLAlchemyError as e:
            mud_log(f"SYSERR: The change to {kind} {key} by {account} couldn't be recorded: {e}")
            return None
        assert key_ is not None
        return Change(key_[0], account, time, kind, key, action, before, after)

    def find(self, id_: int) -> Change | None:
        with self._engine.begin() as connection:
            row = connection.execute(select(changes).where(changes.c.id == id_)).first()
        return None if row is None else _change(tuple(row))

    def history(self, kind: Kind | None = None, key: str | None = None, limit: int = 100) -> list[Change]:
        wanted = select(changes).order_by(changes.c.id.desc()).limit(limit)
        if kind is not None:
            wanted = wanted.where(changes.c.kind == kind)
        if key is not None:
            wanted = wanted.where(changes.c.key == key)
        with self._engine.begin() as connection:
            return [_change(tuple(row)) for row in connection.execute(wanted)]


def _change(row: tuple[object, ...]) -> Change:
    return Change(*row)  # pyright: ignore[reportArgumentType]  (the table's columns, in the dataclass's order)
