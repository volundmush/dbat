"""A tile's mark on a map (the space Area's S0): each Area's and each prototype's Shapes and overrides may have one,
one character with its colour ("@GE"), or none."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

_TABLES = tuple(
    f"{kind}_{part}"
    for kind in ("area", "structure_prototype", "vehicle_prototype")
    for part in ("shapes", "overrides")
)


def upgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column("display", sa.Text(), nullable=True))


def downgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column("display")
