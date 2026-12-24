"""A prototype's capsule, the object deploy makes one from, and what pack sells one for (the migration's M6b)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

_TABLES = ("structure_prototypes", "vehicle_prototypes")


def upgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.add_column(sa.Column("capsule", sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column("price", sa.Integer(), nullable=False, server_default="0"))
            batch_op.create_index(batch_op.f(f"ix_{table}_capsule"), ["capsule"], unique=False)
            batch_op.create_foreign_key(
                f"fk_{table}_capsule", "objects", ["capsule"], ["number"], ondelete="SET NULL", initially="DEFERRED",
                deferrable=True,
            )  # fmt: skip


def downgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_constraint(f"fk_{table}_capsule", type_="foreignkey")
            batch_op.drop_index(batch_op.f(f"ix_{table}_capsule"))
            batch_op.drop_column("price")
            batch_op.drop_column("capsule")
