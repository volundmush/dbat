"""A prototype's tiles' resets (the migration's M6b): each override's, in order, with what follows from each ("then"),
as an Area's tiles' are; run once, when a Structure or Vehicle is made of it."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

_KINDS = ("structure_prototype", "vehicle_prototype")


def _create(kind: str) -> None:
    table, owner = f"{kind}_override_resets", f"{kind}_override_id"
    op.create_table(
        table,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(owner, sa.Integer(), nullable=False),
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
        sa.ForeignKeyConstraint([owner], [f"{kind}_overrides.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["mob"], ["mobs.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True),
        sa.ForeignKeyConstraint(["obj"], ["objects.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True),
        sa.ForeignKeyConstraint(["parent_id"], [f"{table}.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["trigger"], ["triggers.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (owner, "mob", "obj", "parent_id", "trigger"):
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column], unique=False)


def upgrade() -> None:
    for kind in _KINDS:
        _create(kind)


def downgrade() -> None:
    for kind in _KINDS:
        table = f"{kind}_override_resets"
        for column in ("trigger", "parent_id", "obj", "mob", f"{kind}_override_id"):
            op.drop_index(op.f(f"ix_{table}_{column}"), table_name=table)
        op.drop_table(table)
