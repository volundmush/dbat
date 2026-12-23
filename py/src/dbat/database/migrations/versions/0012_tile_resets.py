"""An Area's tiles' resets (the migration's M5a): each override's, in order, with what follows from each ("then"),
as a room's are."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "area_override_resets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("area_override_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("do", sa.Text(), nullable=False),
        sa.Column("mob", sa.Integer(), nullable=True),
        sa.Column("limit", sa.Integer(), nullable=True),
        sa.Column("room_limit", sa.Integer(), nullable=True),
        sa.Column("miss", sa.Integer(), nullable=True),
        sa.Column("obj", sa.Integer(), nullable=True),
        sa.Column("slot", sa.Text(), nullable=True),
        sa.Column("way", sa.Text(), nullable=True),
        sa.Column("state", sa.Text(), nullable=True),
        sa.Column("trigger", sa.Integer(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("context", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["area_override_id"], ["area_overrides.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["mob"], ["mobs.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True),
        sa.ForeignKeyConstraint(["obj"], ["objects.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True),
        sa.ForeignKeyConstraint(["parent_id"], ["area_override_resets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["trigger"], ["triggers.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_area_override_resets_area_override_id"), "area_override_resets", ["area_override_id"], unique=False
    )
    op.create_index(op.f("ix_area_override_resets_mob"), "area_override_resets", ["mob"], unique=False)
    op.create_index(op.f("ix_area_override_resets_obj"), "area_override_resets", ["obj"], unique=False)
    op.create_index(op.f("ix_area_override_resets_parent_id"), "area_override_resets", ["parent_id"], unique=False)
    op.create_index(op.f("ix_area_override_resets_trigger"), "area_override_resets", ["trigger"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_area_override_resets_trigger"), table_name="area_override_resets")
    op.drop_index(op.f("ix_area_override_resets_parent_id"), table_name="area_override_resets")
    op.drop_index(op.f("ix_area_override_resets_obj"), table_name="area_override_resets")
    op.drop_index(op.f("ix_area_override_resets_mob"), table_name="area_override_resets")
    op.drop_index(op.f("ix_area_override_resets_area_override_id"), table_name="area_override_resets")
    op.drop_table("area_override_resets")
