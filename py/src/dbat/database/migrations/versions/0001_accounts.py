"""Accounts, with their character slots, customs and refresh tokens"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _account_id(*, primary_key: bool = False) -> sa.Column[int]:
    owner = sa.ForeignKey("accounts.id", ondelete="CASCADE")
    return sa.Column("account_id", sa.Integer, owner, nullable=False, primary_key=primary_key)


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("key", sa.String(99), nullable=False, unique=True),
        sa.Column("name", sa.String(99), nullable=False),
        sa.Column("email", sa.String(99), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("password_any_case", sa.Boolean, nullable=False),
        sa.Column("total", sa.Integer, nullable=False),
        sa.Column("rpp", sa.Integer, nullable=False),
        sa.Column("level", sa.Integer, nullable=False),
        sa.Column("rbank", sa.Integer, nullable=False),
    )
    op.create_table(
        "account_slots",
        _account_id(primary_key=True),
        sa.Column("slot", sa.Integer, primary_key=True),
        sa.Column("character", sa.String(99), nullable=False),
    )
    op.create_table(
        "account_customs",
        sa.Column("id", sa.Integer, primary_key=True),
        _account_id(),
        sa.Column("short_description", sa.Text, nullable=False),
    )
    op.create_index("ix_account_customs_account_id", "account_customs", ["account_id"])
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        _account_id(),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires", sa.Integer, nullable=False),
    )
    op.create_index("ix_refresh_tokens_account_id", "refresh_tokens", ["account_id"])


def downgrade() -> None:
    for table in ("refresh_tokens", "account_customs", "account_slots", "accounts"):
        op.drop_table(table)
