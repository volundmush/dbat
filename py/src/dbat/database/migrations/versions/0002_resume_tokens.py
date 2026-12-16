"""The tokens that take a session up again"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resume_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("account_id", sa.Integer, sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("character", sa.Integer),
        sa.Column("room", sa.Integer),
        sa.Column("editing", sa.Boolean, nullable=False),
        sa.Column("expires", sa.Integer),
    )
    op.create_index("ix_resume_tokens_account_id", "resume_tokens", ["account_id"])


def downgrade() -> None:
    op.drop_table("resume_tokens")
