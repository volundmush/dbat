"""A resume token's place, as str() writes a Location ("#R300", "#A2:59:399:2"), where it held a room's number"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("resume_tokens") as t:  # (the table made again, the number copied as text)
        t.alter_column("room", new_column_name="place", type_=sa.String(32), existing_type=sa.Integer)
    op.execute("UPDATE resume_tokens SET place = '#R' || place WHERE place IS NOT NULL")


def downgrade() -> None:
    op.execute("UPDATE resume_tokens SET place = NULL WHERE place NOT LIKE '#R%'")
    op.execute("UPDATE resume_tokens SET place = substr(place, 3) WHERE place IS NOT NULL")
    with op.batch_alter_table("resume_tokens") as t:
        t.alter_column("place", new_column_name="room", type_=sa.Integer, existing_type=sa.String(32))
