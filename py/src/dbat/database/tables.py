"""The tables. A change to them is a new migration beside the first (migrations/versions), and HEAD is its name."""

from __future__ import annotations

from sqlalchemy import Boolean, Column, ForeignKey, Integer, MetaData, String, Table, Text

__all__ = ["HEAD", "account_customs", "account_slots", "accounts", "metadata", "refresh_tokens",
           "resume_tokens"]  # fmt: skip

HEAD = "0003"  # the newest migration

metadata = MetaData()


def _account_id(*, primary_key: bool = False, index: bool = False) -> Column[int]:
    return Column(
        "account_id",
        Integer,
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        primary_key=primary_key,
        index=index,
    )


accounts = Table(
    "accounts",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("key", String(99), nullable=False, unique=True),  # the name in lower case: it is the account's in any case
    Column("name", String(99), nullable=False),
    Column("email", String(99), nullable=False),
    Column("password_hash", String(255), nullable=False),
    Column("password_any_case", Boolean, nullable=False),  # from before they were hashed: of the lower case
    Column("total", Integer, nullable=False),  # how many character slots it has
    Column("rpp", Integer, nullable=False),
    Column("level", Integer, nullable=False),
    Column("rbank", Integer, nullable=False),
)

account_slots = Table(
    "account_slots",
    metadata,
    _account_id(primary_key=True),
    Column("slot", Integer, primary_key=True),  # from 1; an empty one has no row
    Column("character", String(99), nullable=False),
)

account_customs = Table(
    "account_customs",
    metadata,
    Column("id", Integer, primary_key=True),  # in the order they were bought
    _account_id(index=True),
    Column("short_description", Text, nullable=False),
)

refresh_tokens = Table(
    "refresh_tokens",
    metadata,
    Column("id", Integer, primary_key=True),
    _account_id(index=True),
    Column("token_hash", String(64), nullable=False, unique=True),  # SHA-256, in hexadecimal
    Column("expires", Integer, nullable=False),  # the time, in seconds
)

resume_tokens = Table(
    "resume_tokens",
    metadata,
    Column("id", Integer, primary_key=True),
    _account_id(index=True),
    Column("token_hash", String(64), nullable=False, unique=True),  # SHA-256, in hexadecimal
    Column("character", Integer),  # who was being played, by id; none: the account was at its menus
    Column("place", String(32)),  # where they were, as str() writes a Location: "#R300", "#A2:59:399:2"
    Column("editing", Boolean, nullable=False),
    Column("expires", Integer),  # the time, in seconds; none while its session is there, or the server is away
)
