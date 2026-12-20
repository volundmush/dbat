"""The game's tables in the database (the migration's M1b): help entries, socials, assemblies with their components,
the configuration (one row: cedit's options) and the text pages (each as its file had it). Made from
dbat.database.world's specs (dbat.database.documents)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "config",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("pk_allowed", sa.Boolean(), nullable=False),
        sa.Column("pt_allowed", sa.Boolean(), nullable=False),
        sa.Column("level_can_shout", sa.Integer(), nullable=False),
        sa.Column("holler_move_cost", sa.Integer(), nullable=False),
        sa.Column("tunnel_size", sa.Integer(), nullable=False),
        sa.Column("max_exp_gain", sa.Integer(), nullable=False),
        sa.Column("max_exp_loss", sa.Integer(), nullable=False),
        sa.Column("max_npc_corpse_time", sa.Integer(), nullable=False),
        sa.Column("max_pc_corpse_time", sa.Integer(), nullable=False),
        sa.Column("idle_void", sa.Integer(), nullable=False),
        sa.Column("idle_rent_time", sa.Integer(), nullable=False),
        sa.Column("idle_max_level", sa.Integer(), nullable=False),
        sa.Column("dts_are_dumps", sa.Boolean(), nullable=False),
        sa.Column("load_into_inventory", sa.Boolean(), nullable=False),
        sa.Column("track_through_doors", sa.Boolean(), nullable=False),
        sa.Column("level_cap", sa.Integer(), nullable=False),
        sa.Column("stack_mobs", sa.Boolean(), nullable=False),
        sa.Column("stack_objs", sa.Boolean(), nullable=False),
        sa.Column("mob_fighting", sa.Boolean(), nullable=False),
        sa.Column("disp_closed_doors", sa.Boolean(), nullable=False),
        sa.Column("reroll_stats", sa.Boolean(), nullable=False),
        sa.Column("initial_points", sa.Integer(), nullable=False),
        sa.Column("compression", sa.Boolean(), nullable=False),
        sa.Column("enable_languages", sa.Boolean(), nullable=False),
        sa.Column("all_items_unique", sa.Boolean(), nullable=False),
        sa.Column("exp_multiplier", sa.Float(), nullable=False),
        sa.Column("combat_lessons", sa.Boolean(), nullable=False),
        sa.Column("ok", sa.Text(), nullable=False),
        sa.Column("noperson", sa.Text(), nullable=False),
        sa.Column("noeffect", sa.Text(), nullable=False),
        sa.Column("free_rent", sa.Boolean(), nullable=False),
        sa.Column("max_obj_save", sa.Integer(), nullable=False),
        sa.Column("min_rent_cost", sa.Integer(), nullable=False),
        sa.Column("auto_save", sa.Boolean(), nullable=False),
        sa.Column("autosave_time", sa.Integer(), nullable=False),
        sa.Column("crash_file_timeout", sa.Integer(), nullable=False),
        sa.Column("rent_file_timeout", sa.Integer(), nullable=False),
        sa.Column("mortal_start_room", sa.Integer(), nullable=False),
        sa.Column("immort_start_room", sa.Integer(), nullable=False),
        sa.Column("frozen_start_room", sa.Integer(), nullable=False),
        sa.Column("donation_room_1", sa.Integer(), nullable=False),
        sa.Column("donation_room_2", sa.Integer(), nullable=False),
        sa.Column("donation_room_3", sa.Integer(), nullable=False),
        sa.Column("DFLT_PORT", sa.Integer(), nullable=False),
        sa.Column("DFLT_IP", sa.Text(), nullable=False),
        sa.Column("DFLT_DIR", sa.Text(), nullable=False),
        sa.Column("LOGNAME", sa.Text(), nullable=False),
        sa.Column("max_playing", sa.Integer(), nullable=False),
        sa.Column("max_filesize", sa.Integer(), nullable=False),
        sa.Column("max_bad_pws", sa.Integer(), nullable=False),
        sa.Column("siteok_everyone", sa.Boolean(), nullable=False),
        sa.Column("use_new_socials", sa.Boolean(), nullable=False),
        sa.Column("nameserver_is_slow", sa.Boolean(), nullable=False),
        sa.Column("auto_save_olc", sa.Boolean(), nullable=False),
        sa.Column("MENU", sa.Text(), nullable=False),
        sa.Column("WELC_MESSG", sa.Text(), nullable=False),
        sa.Column("START_MESSG", sa.Text(), nullable=False),
        sa.Column("use_autowiz", sa.Boolean(), nullable=False),
        sa.Column("min_wizlist_lev", sa.Integer(), nullable=False),
        sa.Column("allow_multiclass", sa.Boolean(), nullable=False),
        sa.Column("allow_prestige", sa.Boolean(), nullable=False),
        sa.Column("pulse_viol", sa.Integer(), nullable=False),
        sa.Column("pulse_mobile", sa.Integer(), nullable=False),
        sa.Column("pulse_zone", sa.Integer(), nullable=False),
        sa.Column("pulse_autosave", sa.Integer(), nullable=False),
        sa.Column("pulse_idlepwd", sa.Integer(), nullable=False),
        sa.Column("pulse_sanity", sa.Integer(), nullable=False),
        sa.Column("pulse_usage", sa.Integer(), nullable=False),
        sa.Column("pulse_timesave", sa.Integer(), nullable=False),
        sa.Column("pulse_current", sa.Integer(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "help_entries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("keywords", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("min_level", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "socials",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("command", sa.Text(), nullable=False),
        sa.Column("sort_as", sa.Text(), nullable=False),
        sa.Column("hide", sa.Boolean(), nullable=False),
        sa.Column("min_char_position", sa.Text(), nullable=False),
        sa.Column("min_victim_position", sa.Text(), nullable=False),
        sa.Column("min_level_char", sa.Integer(), nullable=False),
        sa.Column("char_no_arg", sa.Text(), nullable=True),
        sa.Column("others_no_arg", sa.Text(), nullable=True),
        sa.Column("not_found", sa.Text(), nullable=True),
        sa.Column("char_auto", sa.Text(), nullable=True),
        sa.Column("others_auto", sa.Text(), nullable=True),
        sa.Column("char_found", sa.Text(), nullable=True),
        sa.Column("others_found", sa.Text(), nullable=True),
        sa.Column("vict_found", sa.Text(), nullable=True),
        sa.Column("char_body_found", sa.Text(), nullable=True),
        sa.Column("others_body_found", sa.Text(), nullable=True),
        sa.Column("vict_body_found", sa.Text(), nullable=True),
        sa.Column("char_obj_found", sa.Text(), nullable=True),
        sa.Column("others_obj_found", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "text_pages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_text_pages_name"), "text_pages", ["name"], unique=True)
    op.create_table(
        "assemblies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("product", sa.Integer(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["product"], ["objects.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_assemblies_product"), "assemblies", ["product"], unique=False)
    op.create_table(
        "assembly_components",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("assembly_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("object", sa.Integer(), nullable=False),
        sa.Column("extract", sa.Boolean(), nullable=False),
        sa.Column("in_the_room", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["assembly_id"], ["assemblies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["object"], ["objects.number"], ondelete="CASCADE", initially="DEFERRED", deferrable=True
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_assembly_components_assembly_id"), "assembly_components", ["assembly_id"], unique=False)
    op.create_index(op.f("ix_assembly_components_object"), "assembly_components", ["object"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_assembly_components_object"), table_name="assembly_components")
    op.drop_index(op.f("ix_assembly_components_assembly_id"), table_name="assembly_components")
    op.drop_table("assembly_components")
    op.drop_index(op.f("ix_assemblies_product"), table_name="assemblies")
    op.drop_table("assemblies")
    op.drop_index(op.f("ix_text_pages_name"), table_name="text_pages")
    op.drop_table("text_pages")
    op.drop_table("socials")
    op.drop_table("help_entries")
    op.drop_table("config")
