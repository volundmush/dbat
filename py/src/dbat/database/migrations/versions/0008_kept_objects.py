"""What is kept of objects in the database (the migration's M2b): players' rent files, houses' files, and the
Structures and Vehicles with what lies on their tiles, each object record a row with its affects, extra descriptions
and spells. Made from dbat.database.state's specs (dbat.database.documents)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "house_files",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("room", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_house_files_room"), "house_files", ["room"], unique=True)
    op.create_table(
        "rent_files",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("rent_code", sa.Text(), nullable=True),
        sa.Column("saved_at", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False),
        sa.Column("gold", sa.Integer(), nullable=False),
        sa.Column("bank_gold", sa.Integer(), nullable=False),
        sa.Column("items", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_rent_files_key"), "rent_files", ["key"], unique=True)
    op.create_table(
        "house_objects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("house_file_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("object", sa.Integer(), nullable=True),
        sa.Column("worn", sa.Text(), nullable=True),
        sa.Column("inside", sa.Integer(), nullable=False),
        sa.Column("values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("unnamed_values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("long_description", sa.Text(), nullable=False),
        sa.Column("action_description", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("wear", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False),
        sa.Column("rent", sa.Integer(), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=True),
        sa.Column("unique_id", sa.Integer(), nullable=True),
        sa.Column("size", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["house_file_id"], ["house_files.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_house_objects_house_file_id"), "house_objects", ["house_file_id"], unique=False)
    op.create_table(
        "rented_objects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("rent_file_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("object", sa.Integer(), nullable=True),
        sa.Column("worn", sa.Text(), nullable=True),
        sa.Column("inside", sa.Integer(), nullable=False),
        sa.Column("values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("unnamed_values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("long_description", sa.Text(), nullable=False),
        sa.Column("action_description", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("wear", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False),
        sa.Column("rent", sa.Integer(), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=True),
        sa.Column("unique_id", sa.Integer(), nullable=True),
        sa.Column("size", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["rent_file_id"], ["rent_files.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_rented_objects_rent_file_id"), "rented_objects", ["rent_file_id"], unique=False)
    op.create_table(
        "structures",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("prototype", sa.Integer(), nullable=False),
        sa.Column("standing", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("owner", sa.Integer(), nullable=True),
        sa.Column("authorized", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("hatch", sa.Text(), nullable=False),
        sa.Column("fuel", sa.Integer(), nullable=False),
        sa.Column("burned", sa.Integer(), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=True),
        sa.Column("short_description", sa.Text(), nullable=True),
        sa.Column("long_description", sa.Text(), nullable=True),
        sa.Column("stood", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("old_rooms", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("special", sa.JSON(none_as_null=True), nullable=True),
        sa.ForeignKeyConstraint(["prototype"], ["structure_prototypes.number"], initially="DEFERRED", deferrable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_structures_number"), "structures", ["number"], unique=True)
    op.create_index(op.f("ix_structures_prototype"), "structures", ["prototype"], unique=False)
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("prototype", sa.Integer(), nullable=False),
        sa.Column("standing", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("owner", sa.Integer(), nullable=True),
        sa.Column("authorized", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("hatch", sa.Text(), nullable=False),
        sa.Column("fuel", sa.Integer(), nullable=False),
        sa.Column("burned", sa.Integer(), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=True),
        sa.Column("short_description", sa.Text(), nullable=True),
        sa.Column("long_description", sa.Text(), nullable=True),
        sa.Column("stood", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("old_rooms", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("special", sa.JSON(none_as_null=True), nullable=True),
        sa.ForeignKeyConstraint(["prototype"], ["vehicle_prototypes.number"], initially="DEFERRED", deferrable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_vehicles_number"), "vehicles", ["number"], unique=True)
    op.create_index(op.f("ix_vehicles_prototype"), "vehicles", ["prototype"], unique=False)
    op.create_table(
        "house_object_affects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("house_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("modifier", sa.Integer(), nullable=False),
        sa.Column("specific", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["house_object_id"], ["house_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_house_object_affects_house_object_id"), "house_object_affects", ["house_object_id"], unique=False
    )
    op.create_table(
        "house_object_extra_descriptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("house_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["house_object_id"], ["house_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_house_object_extra_descriptions_house_object_id"),
        "house_object_extra_descriptions",
        ["house_object_id"],
        unique=False,
    )
    op.create_table(
        "house_object_spells",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("house_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("spell", sa.Integer(), nullable=False),
        sa.Column("pages", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["house_object_id"], ["house_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_house_object_spells_house_object_id"), "house_object_spells", ["house_object_id"], unique=False
    )
    op.create_table(
        "rented_object_affects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("rented_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("modifier", sa.Integer(), nullable=False),
        sa.Column("specific", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["rented_object_id"], ["rented_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_rented_object_affects_rented_object_id"), "rented_object_affects", ["rented_object_id"], unique=False
    )
    op.create_table(
        "rented_object_extra_descriptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("rented_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["rented_object_id"], ["rented_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_rented_object_extra_descriptions_rented_object_id"),
        "rented_object_extra_descriptions",
        ["rented_object_id"],
        unique=False,
    )
    op.create_table(
        "rented_object_spells",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("rented_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("spell", sa.Integer(), nullable=False),
        sa.Column("pages", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["rented_object_id"], ["rented_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_rented_object_spells_rented_object_id"), "rented_object_spells", ["rented_object_id"], unique=False
    )
    op.create_table(
        "structure_tiles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("tile", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["structure_id"], ["structures.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_structure_tiles_structure_id"), "structure_tiles", ["structure_id"], unique=False)
    op.create_table(
        "vehicle_tiles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("tile", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_vehicle_tiles_vehicle_id"), "vehicle_tiles", ["vehicle_id"], unique=False)
    op.create_table(
        "structure_tile_objects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_tile_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("object", sa.Integer(), nullable=True),
        sa.Column("worn", sa.Text(), nullable=True),
        sa.Column("inside", sa.Integer(), nullable=False),
        sa.Column("values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("unnamed_values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("long_description", sa.Text(), nullable=False),
        sa.Column("action_description", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("wear", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False),
        sa.Column("rent", sa.Integer(), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=True),
        sa.Column("unique_id", sa.Integer(), nullable=True),
        sa.Column("size", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["structure_tile_id"], ["structure_tiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_structure_tile_objects_structure_tile_id"),
        "structure_tile_objects",
        ["structure_tile_id"],
        unique=False,
    )
    op.create_table(
        "vehicle_tile_objects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_tile_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("object", sa.Integer(), nullable=True),
        sa.Column("worn", sa.Text(), nullable=True),
        sa.Column("inside", sa.Integer(), nullable=False),
        sa.Column("values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("unnamed_values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("long_description", sa.Text(), nullable=False),
        sa.Column("action_description", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("wear", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False),
        sa.Column("rent", sa.Integer(), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=True),
        sa.Column("unique_id", sa.Integer(), nullable=True),
        sa.Column("size", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["vehicle_tile_id"], ["vehicle_tiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_vehicle_tile_objects_vehicle_tile_id"), "vehicle_tile_objects", ["vehicle_tile_id"], unique=False
    )
    op.create_table(
        "structure_tile_object_affects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_tile_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("modifier", sa.Integer(), nullable=False),
        sa.Column("specific", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["structure_tile_object_id"], ["structure_tile_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_structure_tile_object_affects_structure_tile_object_id"),
        "structure_tile_object_affects",
        ["structure_tile_object_id"],
        unique=False,
    )
    op.create_table(
        "structure_tile_object_extra_descriptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_tile_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["structure_tile_object_id"], ["structure_tile_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_structure_tile_object_extra_descriptions_structure_tile_object_id"),
        "structure_tile_object_extra_descriptions",
        ["structure_tile_object_id"],
        unique=False,
    )
    op.create_table(
        "structure_tile_object_spells",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_tile_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("spell", sa.Integer(), nullable=False),
        sa.Column("pages", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["structure_tile_object_id"], ["structure_tile_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_structure_tile_object_spells_structure_tile_object_id"),
        "structure_tile_object_spells",
        ["structure_tile_object_id"],
        unique=False,
    )
    op.create_table(
        "vehicle_tile_object_affects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_tile_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("modifier", sa.Integer(), nullable=False),
        sa.Column("specific", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["vehicle_tile_object_id"], ["vehicle_tile_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_vehicle_tile_object_affects_vehicle_tile_object_id"),
        "vehicle_tile_object_affects",
        ["vehicle_tile_object_id"],
        unique=False,
    )
    op.create_table(
        "vehicle_tile_object_extra_descriptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_tile_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["vehicle_tile_object_id"], ["vehicle_tile_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_vehicle_tile_object_extra_descriptions_vehicle_tile_object_id"),
        "vehicle_tile_object_extra_descriptions",
        ["vehicle_tile_object_id"],
        unique=False,
    )
    op.create_table(
        "vehicle_tile_object_spells",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_tile_object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("spell", sa.Integer(), nullable=False),
        sa.Column("pages", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["vehicle_tile_object_id"], ["vehicle_tile_objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_vehicle_tile_object_spells_vehicle_tile_object_id"),
        "vehicle_tile_object_spells",
        ["vehicle_tile_object_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_vehicle_tile_object_spells_vehicle_tile_object_id"), table_name="vehicle_tile_object_spells")
    op.drop_table("vehicle_tile_object_spells")
    op.drop_index(
        op.f("ix_vehicle_tile_object_extra_descriptions_vehicle_tile_object_id"),
        table_name="vehicle_tile_object_extra_descriptions",
    )
    op.drop_table("vehicle_tile_object_extra_descriptions")
    op.drop_index(
        op.f("ix_vehicle_tile_object_affects_vehicle_tile_object_id"), table_name="vehicle_tile_object_affects"
    )
    op.drop_table("vehicle_tile_object_affects")
    op.drop_index(
        op.f("ix_structure_tile_object_spells_structure_tile_object_id"), table_name="structure_tile_object_spells"
    )
    op.drop_table("structure_tile_object_spells")
    op.drop_index(
        op.f("ix_structure_tile_object_extra_descriptions_structure_tile_object_id"),
        table_name="structure_tile_object_extra_descriptions",
    )
    op.drop_table("structure_tile_object_extra_descriptions")
    op.drop_index(
        op.f("ix_structure_tile_object_affects_structure_tile_object_id"), table_name="structure_tile_object_affects"
    )
    op.drop_table("structure_tile_object_affects")
    op.drop_index(op.f("ix_vehicle_tile_objects_vehicle_tile_id"), table_name="vehicle_tile_objects")
    op.drop_table("vehicle_tile_objects")
    op.drop_index(op.f("ix_structure_tile_objects_structure_tile_id"), table_name="structure_tile_objects")
    op.drop_table("structure_tile_objects")
    op.drop_index(op.f("ix_vehicle_tiles_vehicle_id"), table_name="vehicle_tiles")
    op.drop_table("vehicle_tiles")
    op.drop_index(op.f("ix_structure_tiles_structure_id"), table_name="structure_tiles")
    op.drop_table("structure_tiles")
    op.drop_index(op.f("ix_rented_object_spells_rented_object_id"), table_name="rented_object_spells")
    op.drop_table("rented_object_spells")
    op.drop_index(
        op.f("ix_rented_object_extra_descriptions_rented_object_id"), table_name="rented_object_extra_descriptions"
    )
    op.drop_table("rented_object_extra_descriptions")
    op.drop_index(op.f("ix_rented_object_affects_rented_object_id"), table_name="rented_object_affects")
    op.drop_table("rented_object_affects")
    op.drop_index(op.f("ix_house_object_spells_house_object_id"), table_name="house_object_spells")
    op.drop_table("house_object_spells")
    op.drop_index(
        op.f("ix_house_object_extra_descriptions_house_object_id"), table_name="house_object_extra_descriptions"
    )
    op.drop_table("house_object_extra_descriptions")
    op.drop_index(op.f("ix_house_object_affects_house_object_id"), table_name="house_object_affects")
    op.drop_table("house_object_affects")
    op.drop_index(op.f("ix_vehicles_prototype"), table_name="vehicles")
    op.drop_index(op.f("ix_vehicles_number"), table_name="vehicles")
    op.drop_table("vehicles")
    op.drop_index(op.f("ix_structures_prototype"), table_name="structures")
    op.drop_index(op.f("ix_structures_number"), table_name="structures")
    op.drop_table("structures")
    op.drop_index(op.f("ix_rented_objects_rent_file_id"), table_name="rented_objects")
    op.drop_table("rented_objects")
    op.drop_index(op.f("ix_house_objects_house_file_id"), table_name="house_objects")
    op.drop_table("house_objects")
    op.drop_index(op.f("ix_rent_files_key"), table_name="rent_files")
    op.drop_table("rent_files")
    op.drop_index(op.f("ix_house_files_room"), table_name="house_files")
    op.drop_table("house_files")
