"""The tree of zones (the migration's M3a): a zone's parent, the planet it is (one zone a planet), its gravity, and
zones of no numbers (one that holds others has none)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("zones", schema=None) as batch_op:
        batch_op.add_column(sa.Column("parent", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("planet", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("planet_name", sa.Text(), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("gravity", sa.Integer(), nullable=True))
        batch_op.alter_column("lowest", existing_type=sa.INTEGER(), nullable=True)
        batch_op.alter_column("highest", existing_type=sa.INTEGER(), nullable=True)
        batch_op.create_index(batch_op.f("ix_zones_parent"), ["parent"], unique=False)
        batch_op.create_index(batch_op.f("ix_zones_planet"), ["planet"], unique=True)
        batch_op.create_foreign_key(
            "fk_zones_parent", "zones", ["parent"], ["number"], ondelete="SET NULL", initially="DEFERRED",
            deferrable=True,
        )  # fmt: skip


def downgrade() -> None:
    with op.batch_alter_table("zones", schema=None) as batch_op:
        batch_op.drop_constraint("fk_zones_parent", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_zones_planet"))
        batch_op.drop_index(batch_op.f("ix_zones_parent"))
        batch_op.alter_column("highest", existing_type=sa.INTEGER(), nullable=False)
        batch_op.alter_column("lowest", existing_type=sa.INTEGER(), nullable=False)
        batch_op.drop_column("gravity")
        batch_op.drop_column("planet_name")
        batch_op.drop_column("planet")
        batch_op.drop_column("parent")
