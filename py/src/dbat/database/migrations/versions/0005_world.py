"""The world in the database (the migration's M1): zones and their rooms, with their exits, extra descriptions,
triggers and resets; Areas and the Structures' and Vehicles' prototypes, with their shapes and overrides; mobs, objects,
shops, guilds and triggers; and the next numbers of the kinds that never use one again. Made from
dbat.database.world's specs (dbat.database.documents)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "counters",
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("next", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("kind"),
    )
    op.create_table(
        "mobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("long_description", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("affect_flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("alignment", sa.Integer(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("accuracy", sa.Integer(), nullable=False),
        sa.Column("armor", sa.Integer(), nullable=False),
        sa.Column("power", sa.Integer(), nullable=False),
        sa.Column("ki", sa.Integer(), nullable=False),
        sa.Column("stamina", sa.Integer(), nullable=False),
        sa.Column("damage_dice", sa.Integer(), nullable=False),
        sa.Column("damage_sides", sa.Integer(), nullable=False),
        sa.Column("gold", sa.Integer(), nullable=False),
        sa.Column("exp", sa.Integer(), nullable=False),
        sa.Column("race", sa.Text(), nullable=False),
        sa.Column("sensei", sa.Text(), nullable=False),
        sa.Column("position", sa.Text(), nullable=False),
        sa.Column("default_position", sa.Text(), nullable=False),
        sa.Column("sex", sa.Text(), nullable=False),
        sa.Column("size", sa.Text(), nullable=True),
        sa.Column("attack_type", sa.Integer(), nullable=False),
        sa.Column("roll_abilities", sa.Boolean(), nullable=False),
        sa.Column("max_hit", sa.Integer(), nullable=False),
        sa.Column("max_mana", sa.Integer(), nullable=False),
        sa.Column("max_move", sa.Integer(), nullable=False),
        sa.Column("personality", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_mobs_number"), "mobs", ["number"], unique=True)
    op.create_table(
        "objects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("long_description", sa.Text(), nullable=False),
        sa.Column("action_description", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("wear", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("affect_flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("unnamed_values", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("weight", sa.Integer(), nullable=False),
        sa.Column("cost", sa.Integer(), nullable=False),
        sa.Column("rent", sa.Integer(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("timer", sa.Integer(), nullable=False),
        sa.Column("size", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_objects_number"), "objects", ["number"], unique=True)
    op.create_table(
        "structure_prototypes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("long_description", sa.Text(), nullable=False),
        sa.Column("outside_description", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tile_name", sa.Text(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=True),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("destination_x", sa.Integer(), nullable=False),
        sa.Column("destination_y", sa.Integer(), nullable=False),
        sa.Column("destination_z", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_structure_prototypes_number"), "structure_prototypes", ["number"], unique=True)
    op.create_table(
        "triggers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("attach", sa.Text(), nullable=False),
        sa.Column("types", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("narg", sa.Integer(), nullable=False),
        sa.Column("argument", sa.Text(), nullable=False),
        sa.Column("script", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_triggers_number"), "triggers", ["number"], unique=True)
    op.create_table(
        "vehicle_prototypes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("long_description", sa.Text(), nullable=False),
        sa.Column("outside_description", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tile_name", sa.Text(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=True),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("destination_x", sa.Integer(), nullable=False),
        sa.Column("destination_y", sa.Integer(), nullable=False),
        sa.Column("destination_z", sa.Integer(), nullable=False),
        sa.Column("controls_x", sa.Integer(), nullable=True),
        sa.Column("controls_y", sa.Integer(), nullable=True),
        sa.Column("controls_z", sa.Integer(), nullable=True),
        sa.Column("fuel", sa.Integer(), nullable=False),
        sa.Column("speed", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_vehicle_prototypes_number"), "vehicle_prototypes", ["number"], unique=True)
    op.create_table(
        "zones",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("builders", sa.Text(), nullable=False),
        sa.Column("lowest", sa.Integer(), nullable=False),
        sa.Column("highest", sa.Integer(), nullable=False),
        sa.Column("lifespan", sa.Integer(), nullable=False),
        sa.Column("reset_mode", sa.Integer(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("min_level", sa.Integer(), nullable=False),
        sa.Column("max_level", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_zones_number"), "zones", ["number"], unique=True)
    op.create_table(
        "areas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("zone", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tile_name", sa.Text(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=True),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("destination_x", sa.Integer(), nullable=False),
        sa.Column("destination_y", sa.Integer(), nullable=False),
        sa.Column("destination_z", sa.Integer(), nullable=False),
        sa.Column("old_rooms", sa.JSON(none_as_null=True), nullable=False),
        sa.ForeignKeyConstraint(["zone"], ["zones.number"], initially="DEFERRED", deferrable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_areas_number"), "areas", ["number"], unique=True)
    op.create_index(op.f("ix_areas_zone"), "areas", ["zone"], unique=False)
    op.create_table(
        "guilds",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("skills", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("feats", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("charge", sa.Float(), nullable=False),
        sa.Column("no_such_skill", sa.Text(), nullable=False),
        sa.Column("not_enough_gold", sa.Text(), nullable=False),
        sa.Column("min_level", sa.Integer(), nullable=False),
        sa.Column("guildmaster", sa.Integer(), nullable=True),
        sa.Column("refuses", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("open", sa.Integer(), nullable=False),
        sa.Column("close", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["guildmaster"], ["mobs.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_guilds_guildmaster"), "guilds", ["guildmaster"], unique=False)
    op.create_index(op.f("ix_guilds_number"), "guilds", ["number"], unique=True)
    op.create_table(
        "mob_affects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("mob_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("ability", sa.Text(), nullable=True),
        sa.Column("duration", sa.Integer(), nullable=False),
        sa.Column("modifier", sa.Integer(), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("specific", sa.Integer(), nullable=False),
        sa.Column("flag", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["mob_id"], ["mobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_mob_affects_mob_id"), "mob_affects", ["mob_id"], unique=False)
    op.create_table(
        "mob_triggers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("mob_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["mob_id"], ["mobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["value"], ["triggers.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_mob_triggers_mob_id"), "mob_triggers", ["mob_id"], unique=False)
    op.create_index(op.f("ix_mob_triggers_value"), "mob_triggers", ["value"], unique=False)
    op.create_table(
        "object_affects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("modifier", sa.Integer(), nullable=False),
        sa.Column("specific", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["object_id"], ["objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_object_affects_object_id"), "object_affects", ["object_id"], unique=False)
    op.create_table(
        "object_extras",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["object_id"], ["objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_object_extras_object_id"), "object_extras", ["object_id"], unique=False)
    op.create_table(
        "object_spells",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("spell", sa.Integer(), nullable=False),
        sa.Column("pages", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["object_id"], ["objects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_object_spells_object_id"), "object_spells", ["object_id"], unique=False)
    op.create_table(
        "object_triggers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("object_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["object_id"], ["objects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["value"], ["triggers.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_object_triggers_object_id"), "object_triggers", ["object_id"], unique=False)
    op.create_index(op.f("ix_object_triggers_value"), "object_triggers", ["value"], unique=False)
    op.create_table(
        "rooms",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("zone_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.ForeignKeyConstraint(["zone_id"], ["zones.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_rooms_number"), "rooms", ["number"], unique=True)
    op.create_index(op.f("ix_rooms_zone_id"), "rooms", ["zone_id"], unique=False)
    op.create_table(
        "shops",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("buy_profit", sa.Float(), nullable=False),
        sa.Column("sell_profit", sa.Float(), nullable=False),
        sa.Column("no_such_item1", sa.Text(), nullable=False),
        sa.Column("no_such_item2", sa.Text(), nullable=False),
        sa.Column("do_not_buy", sa.Text(), nullable=False),
        sa.Column("missing_cash1", sa.Text(), nullable=False),
        sa.Column("missing_cash2", sa.Text(), nullable=False),
        sa.Column("message_buy", sa.Text(), nullable=False),
        sa.Column("message_sell", sa.Text(), nullable=False),
        sa.Column("temper", sa.Integer(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("keeper", sa.Integer(), nullable=True),
        sa.Column("refuses", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("open1", sa.Integer(), nullable=False),
        sa.Column("close1", sa.Integer(), nullable=False),
        sa.Column("open2", sa.Integer(), nullable=False),
        sa.Column("close2", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["keeper"], ["mobs.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_shops_keeper"), "shops", ["keeper"], unique=False)
    op.create_index(op.f("ix_shops_number"), "shops", ["number"], unique=True)
    op.create_table(
        "structure_prototype_overrides",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_prototype_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("at_x", sa.Integer(), nullable=False),
        sa.Column("at_y", sa.Integer(), nullable=False),
        sa.Column("at_z", sa.Integer(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("gravity", sa.Integer(), nullable=True),
        sa.Column("has_extra_descriptions", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["structure_prototype_id"], ["structure_prototypes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_structure_prototype_overrides_structure_prototype_id"),
        "structure_prototype_overrides",
        ["structure_prototype_id"],
        unique=False,
    )
    op.create_table(
        "structure_prototype_shapes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_prototype_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("centre_x", sa.Integer(), nullable=False),
        sa.Column("centre_y", sa.Integer(), nullable=False),
        sa.Column("centre_z", sa.Integer(), nullable=False),
        sa.Column("reach", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("gravity", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["structure_prototype_id"], ["structure_prototypes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_structure_prototype_shapes_structure_prototype_id"),
        "structure_prototype_shapes",
        ["structure_prototype_id"],
        unique=False,
    )
    op.create_table(
        "vehicle_prototype_overrides",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_prototype_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("at_x", sa.Integer(), nullable=False),
        sa.Column("at_y", sa.Integer(), nullable=False),
        sa.Column("at_z", sa.Integer(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("gravity", sa.Integer(), nullable=True),
        sa.Column("has_extra_descriptions", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["vehicle_prototype_id"], ["vehicle_prototypes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_vehicle_prototype_overrides_vehicle_prototype_id"),
        "vehicle_prototype_overrides",
        ["vehicle_prototype_id"],
        unique=False,
    )
    op.create_table(
        "vehicle_prototype_shapes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_prototype_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("centre_x", sa.Integer(), nullable=False),
        sa.Column("centre_y", sa.Integer(), nullable=False),
        sa.Column("centre_z", sa.Integer(), nullable=False),
        sa.Column("reach", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("gravity", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["vehicle_prototype_id"], ["vehicle_prototypes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_vehicle_prototype_shapes_vehicle_prototype_id"),
        "vehicle_prototype_shapes",
        ["vehicle_prototype_id"],
        unique=False,
    )
    op.create_table(
        "area_overrides",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("at_x", sa.Integer(), nullable=False),
        sa.Column("at_y", sa.Integer(), nullable=False),
        sa.Column("at_z", sa.Integer(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("gravity", sa.Integer(), nullable=True),
        sa.Column("has_extra_descriptions", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["area_id"], ["areas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_area_overrides_area_id"), "area_overrides", ["area_id"], unique=False)
    op.create_table(
        "area_shapes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("centre_x", sa.Integer(), nullable=False),
        sa.Column("centre_y", sa.Integer(), nullable=False),
        sa.Column("centre_z", sa.Integer(), nullable=False),
        sa.Column("reach", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("gravity", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["area_id"], ["areas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_area_shapes_area_id"), "area_shapes", ["area_id"], unique=False)
    op.create_table(
        "resets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("do", sa.Text(), nullable=False),
        sa.Column("mob", sa.Integer(), nullable=True),
        sa.Column("limit", sa.Integer(), nullable=True),
        sa.Column("room_limit", sa.Integer(), nullable=True),
        sa.Column("miss", sa.Integer(), nullable=True),
        sa.Column("obj", sa.Integer(), nullable=True),
        sa.Column("slot", sa.Text(), nullable=True),
        sa.Column("way", sa.Text(), nullable=True),
        sa.Column("state", sa.Text(), nullable=True),
        sa.Column("trigger", sa.Integer(), nullable=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column("context", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["mob"], ["mobs.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True),
        sa.ForeignKeyConstraint(["obj"], ["objects.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True),
        sa.ForeignKeyConstraint(["parent_id"], ["resets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["trigger"], ["triggers.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_resets_mob"), "resets", ["mob"], unique=False)
    op.create_index(op.f("ix_resets_obj"), "resets", ["obj"], unique=False)
    op.create_index(op.f("ix_resets_parent_id"), "resets", ["parent_id"], unique=False)
    op.create_index(op.f("ix_resets_room_id"), "resets", ["room_id"], unique=False)
    op.create_index(op.f("ix_resets_trigger"), "resets", ["trigger"], unique=False)
    op.create_table(
        "room_exits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("to_room", sa.Integer(), nullable=True),
        sa.Column("to_grid", sa.Text(), nullable=True),
        sa.Column("to_grid_number", sa.Integer(), nullable=True),
        sa.Column("to_x", sa.Integer(), nullable=True),
        sa.Column("to_y", sa.Integer(), nullable=True),
        sa.Column("to_z", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("door", sa.Boolean(), nullable=False),
        sa.Column("pickproof", sa.Boolean(), nullable=False),
        sa.Column("secret", sa.Boolean(), nullable=False),
        sa.Column("key", sa.Integer(), nullable=True),
        sa.Column("lock_dc", sa.Integer(), nullable=False),
        sa.Column("hide_dc", sa.Integer(), nullable=False),
        sa.Column("skill", sa.Text(), nullable=True),
        sa.Column("move_dc", sa.Integer(), nullable=False),
        sa.Column("save_type", sa.Integer(), nullable=False),
        sa.Column("save_dc", sa.Integer(), nullable=False),
        sa.Column("fail_room_room", sa.Integer(), nullable=True),
        sa.Column("fail_room_grid", sa.Text(), nullable=True),
        sa.Column("fail_room_grid_number", sa.Integer(), nullable=True),
        sa.Column("fail_room_x", sa.Integer(), nullable=True),
        sa.Column("fail_room_y", sa.Integer(), nullable=True),
        sa.Column("fail_room_z", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_room", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_grid", sa.Text(), nullable=True),
        sa.Column("total_fail_room_grid_number", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_x", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_y", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_z", sa.Integer(), nullable=True),
        sa.CheckConstraint("fail_room_room IS NULL OR fail_room_grid IS NULL", name="room_exits_fail_room_one_place"),
        sa.CheckConstraint("to_room IS NULL OR to_grid IS NULL", name="room_exits_to_one_place"),
        sa.CheckConstraint(
            "total_fail_room_room IS NULL OR total_fail_room_grid IS NULL", name="room_exits_total_fail_room_one_place"
        ),
        sa.ForeignKeyConstraint(
            ["fail_room_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["to_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(
            ["total_fail_room_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.CheckConstraint("fail_room_room IS NULL OR fail_room_grid IS NULL", name="room_exits_fail_room_one_place"),
        sa.CheckConstraint(
            "total_fail_room_room IS NULL OR total_fail_room_grid IS NULL", name="room_exits_total_fail_room_one_place"
        ),
        sa.CheckConstraint("to_room IS NULL OR to_grid IS NULL", name="room_exits_to_one_place"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_room_exits_fail_room_room"), "room_exits", ["fail_room_room"], unique=False)
    op.create_index(op.f("ix_room_exits_room_id"), "room_exits", ["room_id"], unique=False)
    op.create_index(op.f("ix_room_exits_to_room"), "room_exits", ["to_room"], unique=False)
    op.create_index(op.f("ix_room_exits_total_fail_room_room"), "room_exits", ["total_fail_room_room"], unique=False)
    op.create_table(
        "room_extras",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_room_extras_room_id"), "room_extras", ["room_id"], unique=False)
    op.create_table(
        "room_triggers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["room_id"], ["rooms.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["value"], ["triggers.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_room_triggers_room_id"), "room_triggers", ["room_id"], unique=False)
    op.create_index(op.f("ix_room_triggers_value"), "room_triggers", ["value"], unique=False)
    op.create_table(
        "shop_buys",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("shop_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_shop_buys_shop_id"), "shop_buys", ["shop_id"], unique=False)
    op.create_table(
        "shop_products",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("shop_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["value"], ["objects.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_shop_products_shop_id"), "shop_products", ["shop_id"], unique=False)
    op.create_index(op.f("ix_shop_products_value"), "shop_products", ["value"], unique=False)
    op.create_table(
        "shop_rooms",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("shop_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("place_room", sa.Integer(), nullable=True),
        sa.Column("place_grid", sa.Text(), nullable=True),
        sa.Column("place_grid_number", sa.Integer(), nullable=True),
        sa.Column("place_x", sa.Integer(), nullable=True),
        sa.Column("place_y", sa.Integer(), nullable=True),
        sa.Column("place_z", sa.Integer(), nullable=True),
        sa.CheckConstraint("place_room IS NOT NULL OR place_grid IS NOT NULL", name="shop_rooms_place_somewhere"),
        sa.CheckConstraint("place_room IS NULL OR place_grid IS NULL", name="shop_rooms_place_one_place"),
        sa.ForeignKeyConstraint(
            ["place_room"], ["rooms.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.CheckConstraint("place_room IS NOT NULL OR place_grid IS NOT NULL", name="shop_rooms_place_somewhere"),
        sa.CheckConstraint("place_room IS NULL OR place_grid IS NULL", name="shop_rooms_place_one_place"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_shop_rooms_place_room"), "shop_rooms", ["place_room"], unique=False)
    op.create_index(op.f("ix_shop_rooms_shop_id"), "shop_rooms", ["shop_id"], unique=False)
    op.create_table(
        "structure_prototype_override_exits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_prototype_override_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("blocked", sa.Boolean(), nullable=False),
        sa.Column("to_room", sa.Integer(), nullable=True),
        sa.Column("to_grid", sa.Text(), nullable=True),
        sa.Column("to_grid_number", sa.Integer(), nullable=True),
        sa.Column("to_x", sa.Integer(), nullable=True),
        sa.Column("to_y", sa.Integer(), nullable=True),
        sa.Column("to_z", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("keyword", sa.Text(), nullable=True),
        sa.Column("door", sa.Boolean(), nullable=True),
        sa.Column("pickproof", sa.Boolean(), nullable=True),
        sa.Column("secret", sa.Boolean(), nullable=True),
        sa.Column("key", sa.Integer(), nullable=True),
        sa.Column("lock_dc", sa.Integer(), nullable=True),
        sa.Column("hide_dc", sa.Integer(), nullable=True),
        sa.Column("skill", sa.Text(), nullable=True),
        sa.Column("move_dc", sa.Integer(), nullable=True),
        sa.Column("save_type", sa.Integer(), nullable=True),
        sa.Column("save_dc", sa.Integer(), nullable=True),
        sa.Column("fail_room_room", sa.Integer(), nullable=True),
        sa.Column("fail_room_grid", sa.Text(), nullable=True),
        sa.Column("fail_room_grid_number", sa.Integer(), nullable=True),
        sa.Column("fail_room_x", sa.Integer(), nullable=True),
        sa.Column("fail_room_y", sa.Integer(), nullable=True),
        sa.Column("fail_room_z", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_room", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_grid", sa.Text(), nullable=True),
        sa.Column("total_fail_room_grid_number", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_x", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_y", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_z", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            'blocked OR ("description" IS NOT NULL AND "keyword" IS NOT NULL AND "door" IS NOT NULL AND "pickproof" IS NOT NULL AND "secret" IS NOT NULL AND "lock_dc" IS NOT NULL AND "hide_dc" IS NOT NULL AND "move_dc" IS NOT NULL AND "save_type" IS NOT NULL AND "save_dc" IS NOT NULL)',
            name="structure_prototype_override_exits_unless_blocked",
        ),
        sa.CheckConstraint(
            "fail_room_room IS NULL OR fail_room_grid IS NULL",
            name="structure_prototype_override_exits_fail_room_one_place",
        ),
        sa.CheckConstraint(
            "to_room IS NULL OR to_grid IS NULL", name="structure_prototype_override_exits_to_one_place"
        ),
        sa.CheckConstraint(
            "total_fail_room_room IS NULL OR total_fail_room_grid IS NULL",
            name="structure_prototype_override_exits_total_fail_room_one_place",
        ),
        sa.ForeignKeyConstraint(
            ["fail_room_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(
            ["structure_prototype_override_id"], ["structure_prototype_overrides.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["to_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(
            ["total_fail_room_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.CheckConstraint(
            "total_fail_room_room IS NULL OR total_fail_room_grid IS NULL",
            name="structure_prototype_override_exits_total_fail_room_one_place",
        ),
        sa.CheckConstraint(
            "to_room IS NULL OR to_grid IS NULL", name="structure_prototype_override_exits_to_one_place"
        ),
        sa.CheckConstraint(
            "fail_room_room IS NULL OR fail_room_grid IS NULL",
            name="structure_prototype_override_exits_fail_room_one_place",
        ),
        sa.CheckConstraint(
            (
                'blocked OR ("description" IS NOT NULL AND '
                '"keyword" IS NOT NULL AND '
                '"door" IS NOT NULL AND '
                '"pickproof" IS NOT NULL AND '
                '"secret" IS NOT NULL AND '
                '"lock_dc" IS NOT NULL AND '
                '"hide_dc" IS NOT NULL AND '
                '"move_dc" IS NOT NULL AND '
                '"save_type" IS NOT NULL AND '
                '"save_dc" IS NOT NULL)'
            ),
            name="structure_prototype_override_exits_unless_blocked",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_structure_prototype_override_exits_fail_room_room"),
        "structure_prototype_override_exits",
        ["fail_room_room"],
        unique=False,
    )
    op.create_index(
        op.f("ix_structure_prototype_override_exits_structure_prototype_override_id"),
        "structure_prototype_override_exits",
        ["structure_prototype_override_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_structure_prototype_override_exits_to_room"),
        "structure_prototype_override_exits",
        ["to_room"],
        unique=False,
    )
    op.create_index(
        op.f("ix_structure_prototype_override_exits_total_fail_room_room"),
        "structure_prototype_override_exits",
        ["total_fail_room_room"],
        unique=False,
    )
    op.create_table(
        "structure_prototype_override_extras",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("structure_prototype_override_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["structure_prototype_override_id"], ["structure_prototype_overrides.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_structure_prototype_override_extras_structure_prototype_override_id"),
        "structure_prototype_override_extras",
        ["structure_prototype_override_id"],
        unique=False,
    )
    op.create_table(
        "vehicle_prototype_override_exits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_prototype_override_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("blocked", sa.Boolean(), nullable=False),
        sa.Column("to_room", sa.Integer(), nullable=True),
        sa.Column("to_grid", sa.Text(), nullable=True),
        sa.Column("to_grid_number", sa.Integer(), nullable=True),
        sa.Column("to_x", sa.Integer(), nullable=True),
        sa.Column("to_y", sa.Integer(), nullable=True),
        sa.Column("to_z", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("keyword", sa.Text(), nullable=True),
        sa.Column("door", sa.Boolean(), nullable=True),
        sa.Column("pickproof", sa.Boolean(), nullable=True),
        sa.Column("secret", sa.Boolean(), nullable=True),
        sa.Column("key", sa.Integer(), nullable=True),
        sa.Column("lock_dc", sa.Integer(), nullable=True),
        sa.Column("hide_dc", sa.Integer(), nullable=True),
        sa.Column("skill", sa.Text(), nullable=True),
        sa.Column("move_dc", sa.Integer(), nullable=True),
        sa.Column("save_type", sa.Integer(), nullable=True),
        sa.Column("save_dc", sa.Integer(), nullable=True),
        sa.Column("fail_room_room", sa.Integer(), nullable=True),
        sa.Column("fail_room_grid", sa.Text(), nullable=True),
        sa.Column("fail_room_grid_number", sa.Integer(), nullable=True),
        sa.Column("fail_room_x", sa.Integer(), nullable=True),
        sa.Column("fail_room_y", sa.Integer(), nullable=True),
        sa.Column("fail_room_z", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_room", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_grid", sa.Text(), nullable=True),
        sa.Column("total_fail_room_grid_number", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_x", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_y", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_z", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            'blocked OR ("description" IS NOT NULL AND "keyword" IS NOT NULL AND "door" IS NOT NULL AND "pickproof" IS NOT NULL AND "secret" IS NOT NULL AND "lock_dc" IS NOT NULL AND "hide_dc" IS NOT NULL AND "move_dc" IS NOT NULL AND "save_type" IS NOT NULL AND "save_dc" IS NOT NULL)',
            name="vehicle_prototype_override_exits_unless_blocked",
        ),
        sa.CheckConstraint(
            "fail_room_room IS NULL OR fail_room_grid IS NULL",
            name="vehicle_prototype_override_exits_fail_room_one_place",
        ),
        sa.CheckConstraint("to_room IS NULL OR to_grid IS NULL", name="vehicle_prototype_override_exits_to_one_place"),
        sa.CheckConstraint(
            "total_fail_room_room IS NULL OR total_fail_room_grid IS NULL",
            name="vehicle_prototype_override_exits_total_fail_room_one_place",
        ),
        sa.ForeignKeyConstraint(
            ["fail_room_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(
            ["to_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(
            ["total_fail_room_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_prototype_override_id"], ["vehicle_prototype_overrides.id"], ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "total_fail_room_room IS NULL OR total_fail_room_grid IS NULL",
            name="vehicle_prototype_override_exits_total_fail_room_one_place",
        ),
        sa.CheckConstraint("to_room IS NULL OR to_grid IS NULL", name="vehicle_prototype_override_exits_to_one_place"),
        sa.CheckConstraint(
            "fail_room_room IS NULL OR fail_room_grid IS NULL",
            name="vehicle_prototype_override_exits_fail_room_one_place",
        ),
        sa.CheckConstraint(
            (
                'blocked OR ("description" IS NOT NULL AND '
                '"keyword" IS NOT NULL AND '
                '"door" IS NOT NULL AND '
                '"pickproof" IS NOT NULL AND '
                '"secret" IS NOT NULL AND '
                '"lock_dc" IS NOT NULL AND '
                '"hide_dc" IS NOT NULL AND '
                '"move_dc" IS NOT NULL AND '
                '"save_type" IS NOT NULL AND '
                '"save_dc" IS NOT NULL)'
            ),
            name="vehicle_prototype_override_exits_unless_blocked",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_vehicle_prototype_override_exits_fail_room_room"),
        "vehicle_prototype_override_exits",
        ["fail_room_room"],
        unique=False,
    )
    op.create_index(
        op.f("ix_vehicle_prototype_override_exits_to_room"),
        "vehicle_prototype_override_exits",
        ["to_room"],
        unique=False,
    )
    op.create_index(
        op.f("ix_vehicle_prototype_override_exits_total_fail_room_room"),
        "vehicle_prototype_override_exits",
        ["total_fail_room_room"],
        unique=False,
    )
    op.create_index(
        op.f("ix_vehicle_prototype_override_exits_vehicle_prototype_override_id"),
        "vehicle_prototype_override_exits",
        ["vehicle_prototype_override_id"],
        unique=False,
    )
    op.create_table(
        "vehicle_prototype_override_extras",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("vehicle_prototype_override_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["vehicle_prototype_override_id"], ["vehicle_prototype_overrides.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_vehicle_prototype_override_extras_vehicle_prototype_override_id"),
        "vehicle_prototype_override_extras",
        ["vehicle_prototype_override_id"],
        unique=False,
    )
    op.create_table(
        "area_override_exits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("area_override_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("blocked", sa.Boolean(), nullable=False),
        sa.Column("to_room", sa.Integer(), nullable=True),
        sa.Column("to_grid", sa.Text(), nullable=True),
        sa.Column("to_grid_number", sa.Integer(), nullable=True),
        sa.Column("to_x", sa.Integer(), nullable=True),
        sa.Column("to_y", sa.Integer(), nullable=True),
        sa.Column("to_z", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("keyword", sa.Text(), nullable=True),
        sa.Column("door", sa.Boolean(), nullable=True),
        sa.Column("pickproof", sa.Boolean(), nullable=True),
        sa.Column("secret", sa.Boolean(), nullable=True),
        sa.Column("key", sa.Integer(), nullable=True),
        sa.Column("lock_dc", sa.Integer(), nullable=True),
        sa.Column("hide_dc", sa.Integer(), nullable=True),
        sa.Column("skill", sa.Text(), nullable=True),
        sa.Column("move_dc", sa.Integer(), nullable=True),
        sa.Column("save_type", sa.Integer(), nullable=True),
        sa.Column("save_dc", sa.Integer(), nullable=True),
        sa.Column("fail_room_room", sa.Integer(), nullable=True),
        sa.Column("fail_room_grid", sa.Text(), nullable=True),
        sa.Column("fail_room_grid_number", sa.Integer(), nullable=True),
        sa.Column("fail_room_x", sa.Integer(), nullable=True),
        sa.Column("fail_room_y", sa.Integer(), nullable=True),
        sa.Column("fail_room_z", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_room", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_grid", sa.Text(), nullable=True),
        sa.Column("total_fail_room_grid_number", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_x", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_y", sa.Integer(), nullable=True),
        sa.Column("total_fail_room_z", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            'blocked OR ("description" IS NOT NULL AND "keyword" IS NOT NULL AND "door" IS NOT NULL AND "pickproof" IS NOT NULL AND "secret" IS NOT NULL AND "lock_dc" IS NOT NULL AND "hide_dc" IS NOT NULL AND "move_dc" IS NOT NULL AND "save_type" IS NOT NULL AND "save_dc" IS NOT NULL)',
            name="area_override_exits_unless_blocked",
        ),
        sa.CheckConstraint(
            "fail_room_room IS NULL OR fail_room_grid IS NULL", name="area_override_exits_fail_room_one_place"
        ),
        sa.CheckConstraint("to_room IS NULL OR to_grid IS NULL", name="area_override_exits_to_one_place"),
        sa.CheckConstraint(
            "total_fail_room_room IS NULL OR total_fail_room_grid IS NULL",
            name="area_override_exits_total_fail_room_one_place",
        ),
        sa.ForeignKeyConstraint(["area_override_id"], ["area_overrides.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["fail_room_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(
            ["to_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.ForeignKeyConstraint(
            ["total_fail_room_room"], ["rooms.number"], ondelete="SET NULL", initially="DEFERRED", deferrable=True
        ),
        sa.CheckConstraint(
            "fail_room_room IS NULL OR fail_room_grid IS NULL", name="area_override_exits_fail_room_one_place"
        ),
        sa.CheckConstraint(
            "total_fail_room_room IS NULL OR total_fail_room_grid IS NULL",
            name="area_override_exits_total_fail_room_one_place",
        ),
        sa.CheckConstraint("to_room IS NULL OR to_grid IS NULL", name="area_override_exits_to_one_place"),
        sa.CheckConstraint(
            (
                'blocked OR ("description" IS NOT NULL AND '
                '"keyword" IS NOT NULL AND '
                '"door" IS NOT NULL AND '
                '"pickproof" IS NOT NULL AND '
                '"secret" IS NOT NULL AND '
                '"lock_dc" IS NOT NULL AND '
                '"hide_dc" IS NOT NULL AND '
                '"move_dc" IS NOT NULL AND '
                '"save_type" IS NOT NULL AND '
                '"save_dc" IS NOT NULL)'
            ),
            name="area_override_exits_unless_blocked",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_area_override_exits_area_override_id"), "area_override_exits", ["area_override_id"], unique=False
    )
    op.create_index(
        op.f("ix_area_override_exits_fail_room_room"), "area_override_exits", ["fail_room_room"], unique=False
    )
    op.create_index(op.f("ix_area_override_exits_to_room"), "area_override_exits", ["to_room"], unique=False)
    op.create_index(
        op.f("ix_area_override_exits_total_fail_room_room"),
        "area_override_exits",
        ["total_fail_room_room"],
        unique=False,
    )
    op.create_table(
        "area_override_extras",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("area_override_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("keyword", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["area_override_id"], ["area_overrides.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_area_override_extras_area_override_id"), "area_override_extras", ["area_override_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_area_override_extras_area_override_id"), table_name="area_override_extras")
    op.drop_table("area_override_extras")
    op.drop_index(op.f("ix_area_override_exits_total_fail_room_room"), table_name="area_override_exits")
    op.drop_index(op.f("ix_area_override_exits_to_room"), table_name="area_override_exits")
    op.drop_index(op.f("ix_area_override_exits_fail_room_room"), table_name="area_override_exits")
    op.drop_index(op.f("ix_area_override_exits_area_override_id"), table_name="area_override_exits")
    op.drop_table("area_override_exits")
    op.drop_index(
        op.f("ix_vehicle_prototype_override_extras_vehicle_prototype_override_id"),
        table_name="vehicle_prototype_override_extras",
    )
    op.drop_table("vehicle_prototype_override_extras")
    op.drop_index(
        op.f("ix_vehicle_prototype_override_exits_vehicle_prototype_override_id"),
        table_name="vehicle_prototype_override_exits",
    )
    op.drop_index(
        op.f("ix_vehicle_prototype_override_exits_total_fail_room_room"), table_name="vehicle_prototype_override_exits"
    )
    op.drop_index(op.f("ix_vehicle_prototype_override_exits_to_room"), table_name="vehicle_prototype_override_exits")
    op.drop_index(
        op.f("ix_vehicle_prototype_override_exits_fail_room_room"), table_name="vehicle_prototype_override_exits"
    )
    op.drop_table("vehicle_prototype_override_exits")
    op.drop_index(
        op.f("ix_structure_prototype_override_extras_structure_prototype_override_id"),
        table_name="structure_prototype_override_extras",
    )
    op.drop_table("structure_prototype_override_extras")
    op.drop_index(
        op.f("ix_structure_prototype_override_exits_total_fail_room_room"),
        table_name="structure_prototype_override_exits",
    )
    op.drop_index(
        op.f("ix_structure_prototype_override_exits_to_room"), table_name="structure_prototype_override_exits"
    )
    op.drop_index(
        op.f("ix_structure_prototype_override_exits_structure_prototype_override_id"),
        table_name="structure_prototype_override_exits",
    )
    op.drop_index(
        op.f("ix_structure_prototype_override_exits_fail_room_room"), table_name="structure_prototype_override_exits"
    )
    op.drop_table("structure_prototype_override_exits")
    op.drop_index(op.f("ix_shop_rooms_shop_id"), table_name="shop_rooms")
    op.drop_index(op.f("ix_shop_rooms_place_room"), table_name="shop_rooms")
    op.drop_table("shop_rooms")
    op.drop_index(op.f("ix_shop_products_value"), table_name="shop_products")
    op.drop_index(op.f("ix_shop_products_shop_id"), table_name="shop_products")
    op.drop_table("shop_products")
    op.drop_index(op.f("ix_shop_buys_shop_id"), table_name="shop_buys")
    op.drop_table("shop_buys")
    op.drop_index(op.f("ix_room_triggers_value"), table_name="room_triggers")
    op.drop_index(op.f("ix_room_triggers_room_id"), table_name="room_triggers")
    op.drop_table("room_triggers")
    op.drop_index(op.f("ix_room_extras_room_id"), table_name="room_extras")
    op.drop_table("room_extras")
    op.drop_index(op.f("ix_room_exits_total_fail_room_room"), table_name="room_exits")
    op.drop_index(op.f("ix_room_exits_to_room"), table_name="room_exits")
    op.drop_index(op.f("ix_room_exits_room_id"), table_name="room_exits")
    op.drop_index(op.f("ix_room_exits_fail_room_room"), table_name="room_exits")
    op.drop_table("room_exits")
    op.drop_index(op.f("ix_resets_trigger"), table_name="resets")
    op.drop_index(op.f("ix_resets_room_id"), table_name="resets")
    op.drop_index(op.f("ix_resets_parent_id"), table_name="resets")
    op.drop_index(op.f("ix_resets_obj"), table_name="resets")
    op.drop_index(op.f("ix_resets_mob"), table_name="resets")
    op.drop_table("resets")
    op.drop_index(op.f("ix_area_shapes_area_id"), table_name="area_shapes")
    op.drop_table("area_shapes")
    op.drop_index(op.f("ix_area_overrides_area_id"), table_name="area_overrides")
    op.drop_table("area_overrides")
    op.drop_index(op.f("ix_vehicle_prototype_shapes_vehicle_prototype_id"), table_name="vehicle_prototype_shapes")
    op.drop_table("vehicle_prototype_shapes")
    op.drop_index(op.f("ix_vehicle_prototype_overrides_vehicle_prototype_id"), table_name="vehicle_prototype_overrides")
    op.drop_table("vehicle_prototype_overrides")
    op.drop_index(op.f("ix_structure_prototype_shapes_structure_prototype_id"), table_name="structure_prototype_shapes")
    op.drop_table("structure_prototype_shapes")
    op.drop_index(
        op.f("ix_structure_prototype_overrides_structure_prototype_id"), table_name="structure_prototype_overrides"
    )
    op.drop_table("structure_prototype_overrides")
    op.drop_index(op.f("ix_shops_number"), table_name="shops")
    op.drop_index(op.f("ix_shops_keeper"), table_name="shops")
    op.drop_table("shops")
    op.drop_index(op.f("ix_rooms_zone_id"), table_name="rooms")
    op.drop_index(op.f("ix_rooms_number"), table_name="rooms")
    op.drop_table("rooms")
    op.drop_index(op.f("ix_object_triggers_value"), table_name="object_triggers")
    op.drop_index(op.f("ix_object_triggers_object_id"), table_name="object_triggers")
    op.drop_table("object_triggers")
    op.drop_index(op.f("ix_object_spells_object_id"), table_name="object_spells")
    op.drop_table("object_spells")
    op.drop_index(op.f("ix_object_extras_object_id"), table_name="object_extras")
    op.drop_table("object_extras")
    op.drop_index(op.f("ix_object_affects_object_id"), table_name="object_affects")
    op.drop_table("object_affects")
    op.drop_index(op.f("ix_mob_triggers_value"), table_name="mob_triggers")
    op.drop_index(op.f("ix_mob_triggers_mob_id"), table_name="mob_triggers")
    op.drop_table("mob_triggers")
    op.drop_index(op.f("ix_mob_affects_mob_id"), table_name="mob_affects")
    op.drop_table("mob_affects")
    op.drop_index(op.f("ix_guilds_number"), table_name="guilds")
    op.drop_index(op.f("ix_guilds_guildmaster"), table_name="guilds")
    op.drop_table("guilds")
    op.drop_index(op.f("ix_areas_zone"), table_name="areas")
    op.drop_index(op.f("ix_areas_number"), table_name="areas")
    op.drop_table("areas")
    op.drop_index(op.f("ix_zones_number"), table_name="zones")
    op.drop_table("zones")
    op.drop_index(op.f("ix_vehicle_prototypes_number"), table_name="vehicle_prototypes")
    op.drop_table("vehicle_prototypes")
    op.drop_index(op.f("ix_triggers_number"), table_name="triggers")
    op.drop_table("triggers")
    op.drop_index(op.f("ix_structure_prototypes_number"), table_name="structure_prototypes")
    op.drop_table("structure_prototypes")
    op.drop_index(op.f("ix_objects_number"), table_name="objects")
    op.drop_table("objects")
    op.drop_index(op.f("ix_mobs_number"), table_name="mobs")
    op.drop_table("mobs")
    op.drop_table("counters")
