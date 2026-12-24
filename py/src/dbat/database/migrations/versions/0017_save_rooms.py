"""Save Rooms replace the house system (the migration's M6c): what the houses' files kept is what Save Rooms keep, so
those tables are renamed (house_files to saved_rooms, house_objects to saved_room_objects and the rest, rows and all),
and the house control file's (house_controls, controlled_houses) go. SQLite renames the foreign keys with the
tables and columns; the indexes are made again by their new names. Downgraded, the house control file comes back
empty."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

# (the old name, the new), parents first
_TABLES = (
    ("house_files", "saved_rooms"),
    ("house_objects", "saved_room_objects"),
    ("house_object_affects", "saved_room_object_affects"),
    ("house_object_extra_descriptions", "saved_room_object_extra_descriptions"),
    ("house_object_spells", "saved_room_object_spells"),
)
# each table's column naming its parent, by the parent's old name and new
_OWNERS = {
    "house_objects": ("house_file_id", "saved_room_id"),
    "house_object_affects": ("house_object_id", "saved_room_object_id"),
    "house_object_extra_descriptions": ("house_object_id", "saved_room_object_id"),
    "house_object_spells": ("house_object_id", "saved_room_object_id"),
}


def _rename(*, up: bool) -> None:
    for old, new in _TABLES if up else reversed(_TABLES):
        before, after = (old, new) if up else (new, old)
        owner = _OWNERS.get(old)
        if owner is None:
            column_before = column_after = "room"
            unique = True
        else:
            column_before, column_after = owner if up else owner[::-1]
            unique = False
        op.drop_index(f"ix_{before}_{column_before}", table_name=before)
        op.rename_table(before, after)
        if column_before != column_after:
            op.execute(f'ALTER TABLE "{after}" RENAME COLUMN "{column_before}" TO "{column_after}"')
        op.create_index(f"ix_{after}_{column_after}", after, [column_after], unique=unique)


def upgrade() -> None:
    _rename(up=True)
    op.drop_index("ix_controlled_houses_house_control_id", table_name="controlled_houses")
    op.drop_table("controlled_houses")
    op.drop_table("house_controls")


def downgrade() -> None:
    op.create_table(
        "house_controls",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "controlled_houses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("house_control_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("room", sa.Integer(), nullable=False),
        sa.Column("atrium", sa.Integer(), nullable=True),
        sa.Column("exit", sa.Text(), nullable=True),
        sa.Column("built_at", sa.Integer(), nullable=False),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("owner", sa.Integer(), nullable=False),
        sa.Column("paid_at", sa.Integer(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("built_by", sa.Integer(), nullable=False),
        sa.Column("guests", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("spare", sa.JSON(none_as_null=True), nullable=True),
        sa.ForeignKeyConstraint(["house_control_id"], ["house_controls.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_controlled_houses_house_control_id", "controlled_houses", ["house_control_id"], unique=False)
    _rename(up=False)
