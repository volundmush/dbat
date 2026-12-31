"""Named places (the regions plan's W5): each place the game sends someone to by a name ("shimmer-namek"), as it's
written (a room's number, whether or not there is one yet, or a tile), so that a room made a tile is followed there."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "named_places",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("at", sa.JSON(none_as_null=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_named_places_name"), "named_places", ["name"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_named_places_name"), table_name="named_places")
    op.drop_table("named_places")
