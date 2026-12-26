"""A player is their account's, and what is a player's is theirs, by foreign keys: characters.account (the account's
name) becomes account_id, a foreign key to accounts (deleted with it), and each player's aliases, variables,
introductions, sense memory and rent file name them by character_id, not by their name in key (deleted with them).
What names no player is deleted first, with what it holds; a player naming no account is kept, with none. Neither
accounts' nor characters' ids are given out twice (AUTOINCREMENT), so what names one never names another. Downgraded,
the names come back from the rows the ids are."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

# each player's table, and what it holds (a table, its column naming its parent, what it holds in turn)
type _Held = tuple[tuple[str, str, _Held], ...]
_PLAYERS: dict[str, _Held] = {
    "alias_lists": (("aliases", "alias_list_id", ()),),
    "variable_lists": (("player_variables", "variable_list_id", ()),),
    "intro_lists": (("introductions", "intro_list_id", ()),),
    "sense_lists": (),
    "rent_files": (
        ("rented_objects", "rent_file_id", (
            ("rented_object_affects", "rented_object_id", ()),
            ("rented_object_extra_descriptions", "rented_object_id", ()),
            ("rented_object_spells", "rented_object_id", ()),
        )),
    ),
}  # fmt: skip


def _delete(table: str, which: str, held: _Held) -> None:
    """The rows of table that `which` (SQL: their ids) picks deleted, what they hold first (the foreign keys are off
    while a migration runs: nothing cascades)."""
    for child, owner, below in held:
        _delete(child, f"SELECT id FROM {child} WHERE {owner} IN ({which})", below)
    op.execute(f"DELETE FROM {table} WHERE id IN ({which})")


def upgrade() -> None:
    with op.batch_alter_table("accounts", recreate="always", table_kwargs={"sqlite_autoincrement": True}):
        pass
    for table, held in _PLAYERS.items():
        _delete(table, f"SELECT id FROM {table} WHERE key NOT IN (SELECT key FROM characters)", held)
        op.add_column(table, sa.Column("character_id", sa.Integer()))
        op.execute(f"UPDATE {table} SET character_id = (SELECT id FROM characters WHERE characters.key = {table}.key)")
        with op.batch_alter_table(table, recreate="always") as batch:
            batch.drop_index(f"ix_{table}_key")
            batch.drop_column("key")
            batch.alter_column("character_id", existing_type=sa.Integer(), nullable=False)
            batch.create_foreign_key(
                f"fk_{table}_character_id",
                "characters",
                ["character_id"],
                ["id"],
                ondelete="CASCADE",
                deferrable=True,
                initially="DEFERRED",
            )
            batch.create_index(f"ix_{table}_character_id", ["character_id"], unique=True)
    op.add_column("characters", sa.Column("account_id", sa.Integer()))
    op.execute(
        "UPDATE characters SET account_id = (SELECT id FROM accounts WHERE accounts.key = lower(characters.account))"
    )
    with op.batch_alter_table("characters", recreate="always", table_kwargs={"sqlite_autoincrement": True}) as batch:
        batch.drop_column("account")
        batch.create_foreign_key(
            "fk_characters_account_id",
            "accounts",
            ["account_id"],
            ["id"],
            ondelete="CASCADE",
            deferrable=True,
            initially="DEFERRED",
        )
        batch.create_index("ix_characters_account_id", ["account_id"], unique=False)


def downgrade() -> None:
    op.add_column("characters", sa.Column("account", sa.Text()))
    op.execute("UPDATE characters SET account = (SELECT name FROM accounts WHERE accounts.id = characters.account_id)")
    with op.batch_alter_table("characters", recreate="always", table_kwargs={"sqlite_autoincrement": False}) as batch:
        batch.drop_constraint("fk_characters_account_id", type_="foreignkey")
        batch.drop_index("ix_characters_account_id")
        batch.drop_column("account_id")
    for table in _PLAYERS:
        op.add_column(table, sa.Column("key", sa.Text()))
        op.execute(f"UPDATE {table} SET key = (SELECT key FROM characters WHERE characters.id = {table}.character_id)")
        with op.batch_alter_table(table, recreate="always") as batch:
            batch.drop_constraint(f"fk_{table}_character_id", type_="foreignkey")
            batch.drop_index(f"ix_{table}_character_id")
            batch.drop_column("character_id")
            batch.alter_column("key", existing_type=sa.Text(), nullable=False)
            batch.create_index(f"ix_{table}_key", ["key"], unique=True)
    with op.batch_alter_table("accounts", recreate="always", table_kwargs={"sqlite_autoincrement": False}):
        pass
