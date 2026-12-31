"""A tile's special procedure: each Area's and each prototype's override may name one ("dump", "auction"), as a room
is given one by its number; or none."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None

_TABLES = tuple(f"{kind}_overrides" for kind in ("area", "structure_prototype", "vehicle_prototype"))


def upgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column("special", sa.Text(), nullable=True))


def downgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column("special")
