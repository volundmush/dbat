"""A Vehicle prototype's warp accelerator and whether it lands anywhere by name (the migration's M6a)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("vehicle_prototypes", schema=None) as batch_op:
        batch_op.add_column(sa.Column("warps", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("lands_by_name", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("vehicle_prototypes", schema=None) as batch_op:
        batch_op.drop_column("lands_by_name")
        batch_op.drop_column("warps")
