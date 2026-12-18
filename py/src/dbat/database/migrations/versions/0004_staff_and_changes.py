"""An account's superuser_level, for the admin panel (none until the next boot sets it from its characters), and the
history of changes made through the panel and the editors"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("accounts", sa.Column("superuser_level", sa.Integer))
    op.create_table(
        "changes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("account", sa.String(99), nullable=False),
        sa.Column("time", sa.Integer, nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("key", sa.String(32), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("before", sa.Text),
        sa.Column("after", sa.Text),
    )
    op.create_index("changes_by_thing", "changes", ["kind", "key"])


def downgrade() -> None:
    op.drop_index("changes_by_thing", "changes")
    op.drop_table("changes")
    with op.batch_alter_table("accounts") as t:
        t.drop_column("superuser_level")
