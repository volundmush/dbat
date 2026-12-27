"""A tile's triggers (the tile triggers' T1): each Area's and each prototype's override's, in order, as a room's are in
room_triggers; deleted with the override, or with the trigger."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

_KINDS = ("area", "structure_prototype", "vehicle_prototype")


def upgrade() -> None:
    for kind in _KINDS:
        table, owner = f"{kind}_override_triggers", f"{kind}_override_id"
        op.create_table(
            table,
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column(owner, sa.Integer(), nullable=False),
            sa.Column("position", sa.Integer(), nullable=False),
            sa.Column("value", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint([owner], [f"{kind}_overrides.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(
                ["value"], ["triggers.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f(f"ix_{table}_{owner}"), table, [owner], unique=False)
        op.create_index(op.f(f"ix_{table}_value"), table, ["value"], unique=False)


def downgrade() -> None:
    for kind in _KINDS:
        table = f"{kind}_override_triggers"
        op.drop_index(op.f(f"ix_{table}_value"), table_name=table)
        op.drop_index(op.f(f"ix_{table}_{kind}_override_id"), table_name=table)
        op.drop_table(table)
