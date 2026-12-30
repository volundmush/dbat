"""A Layout's wrap (the regions plan's W1): how wide each Area and each prototype is east to west and north to south
where it wraps, a step off one edge coming in at the other; [0, 0], not at all."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None

_TABLES = ("areas", "structure_prototypes", "vehicle_prototypes")


def upgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column("wrap", sa.JSON(none_as_null=True), nullable=False, server_default="[0, 0]"))


def downgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_column("wrap")
