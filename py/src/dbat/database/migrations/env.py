"""Alembic's entry: runs the migrations on the connection dbat.database.engine hands it, or, from the command line
(py/alembic.ini), on the database that names."""

from __future__ import annotations

from alembic import context
from sqlalchemy import Connection

from dbat.database.engine import make_engine
from dbat.database.world import metadata  # (with the world's tables, which it adds)


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


_given: Connection | None = context.config.attributes.get("connection")
if _given is not None:
    _run(_given)
else:
    with make_engine(context.get_x_argument(as_dictionary=True)["database"]).connect() as _connection:
        _run(_connection)
