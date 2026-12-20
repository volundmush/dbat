"""The players in the database (the migration's M2a): each player's file (characters, with their skills, skill
bonuses and affects), the player index, and each player's aliases, script variables, introductions and sense memory,
and the lockout list. Made from dbat.database.state's specs (dbat.database.documents)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alias_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_alias_lists_key"), "alias_lists", ["key"], unique=True)
    op.create_table(
        "characters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("account", sa.Text(), nullable=True),
        sa.Column("voice", sa.Text(), nullable=True),
        sa.Column("feature", sa.Text(), nullable=True),
        sa.Column("ability_trains", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("poofin", sa.Text(), nullable=True),
        sa.Column("poofout", sa.Text(), nullable=True),
        sa.Column("sex", sa.Text(), nullable=True),
        sa.Column("size", sa.Text(), nullable=True),
        sa.Column("sensei", sa.Text(), nullable=True),
        sa.Column("race", sa.Text(), nullable=True),
        sa.Column("racial_preference", sa.Integer(), nullable=True),
        sa.Column("admin_level", sa.Text(), nullable=True),
        sa.Column("level", sa.Integer(), nullable=True),
        sa.Column("race_level", sa.Integer(), nullable=True),
        sa.Column("level_adjustment", sa.Integer(), nullable=True),
        sa.Column("hometown", sa.Text(), nullable=True),
        sa.Column("number", sa.Integer(), nullable=True),
        sa.Column("born", sa.Integer(), nullable=True),
        sa.Column("created", sa.Integer(), nullable=True),
        sa.Column("max_age", sa.Integer(), nullable=True),
        sa.Column("played", sa.Integer(), nullable=True),
        sa.Column("last_logon", sa.Integer(), nullable=True),
        sa.Column("host", sa.Text(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("weight", sa.Integer(), nullable=True),
        sa.Column("alignment", sa.Integer(), nullable=True),
        sa.Column("aura", sa.Text(), nullable=True),
        sa.Column("player_flags", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("affected_by", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("preferences", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("admin_flags", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("wimp_level", sa.Integer(), nullable=True),
        sa.Column("song", sa.Text(), nullable=True),
        sa.Column("freeze_level", sa.Integer(), nullable=True),
        sa.Column("invis_level", sa.Integer(), nullable=True),
        sa.Column("load_room", sa.Text(), nullable=True),
        sa.Column("bad_passwords", sa.Integer(), nullable=True),
        sa.Column("bought_forms", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("practice_points", sa.Integer(), nullable=True),
        sa.Column("hunger", sa.Integer(), nullable=True),
        sa.Column("thirst", sa.Integer(), nullable=True),
        sa.Column("drunk", sa.Integer(), nullable=True),
        sa.Column("strength", sa.Integer(), nullable=True),
        sa.Column("intelligence", sa.Integer(), nullable=True),
        sa.Column("wisdom", sa.Integer(), nullable=True),
        sa.Column("dexterity", sa.Integer(), nullable=True),
        sa.Column("constitution", sa.Integer(), nullable=True),
        sa.Column("charisma", sa.Integer(), nullable=True),
        sa.Column("con_cooldown", sa.Integer(), nullable=True),
        sa.Column("con_sdcooldown", sa.Integer(), nullable=True),
        sa.Column("armor", sa.Integer(), nullable=True),
        sa.Column("absorbs", sa.Integer(), nullable=True),
        sa.Column("ingest_learned", sa.Integer(), nullable=True),
        sa.Column("upgrade", sa.Integer(), nullable=True),
        sa.Column("forgetting", sa.Text(), nullable=True),
        sa.Column("forget_count", sa.Integer(), nullable=True),
        sa.Column("kaioken", sa.Integer(), nullable=True),
        sa.Column("gold", sa.Integer(), nullable=True),
        sa.Column("bank_gold", sa.Integer(), nullable=True),
        sa.Column("exp", sa.Integer(), nullable=True),
        sa.Column("transclass", sa.Integer(), nullable=True),
        sa.Column("molt_exp", sa.Integer(), nullable=True),
        sa.Column("majinizer", sa.Integer(), nullable=True),
        sa.Column("molt_level", sa.Integer(), nullable=True),
        sa.Column("accuracy_mod", sa.Integer(), nullable=True),
        sa.Column("accuracy", sa.Integer(), nullable=True),
        sa.Column("fight_preference", sa.Text(), nullable=True),
        sa.Column("speaking", sa.Text(), nullable=True),
        sa.Column("olc_zone", sa.Integer(), nullable=True),
        sa.Column("gauntlet", sa.Integer(), nullable=True),
        sa.Column("genomes", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("position", sa.Text(), nullable=True),
        sa.Column("life_percent", sa.Integer(), nullable=True),
        sa.Column("base_pl", sa.Integer(), nullable=True),
        sa.Column("base_ki", sa.Integer(), nullable=True),
        sa.Column("base_st", sa.Integer(), nullable=True),
        sa.Column("death_room", sa.Text(), nullable=True),
        sa.Column("hair_length", sa.Text(), nullable=True),
        sa.Column("hair_style", sa.Text(), nullable=True),
        sa.Column("hair_color", sa.Text(), nullable=True),
        sa.Column("skin", sa.Text(), nullable=True),
        sa.Column("eyes", sa.Text(), nullable=True),
        sa.Column("distinguishing_feature", sa.Text(), nullable=True),
        sa.Column("fury", sa.Integer(), nullable=True),
        sa.Column("buoy_1", sa.Text(), nullable=True),
        sa.Column("buoy_2", sa.Text(), nullable=True),
        sa.Column("buoy_3", sa.Text(), nullable=True),
        sa.Column("last_played", sa.Integer(), nullable=True),
        sa.Column("last_interest", sa.Integer(), nullable=True),
        sa.Column("death_time", sa.Integer(), nullable=True),
        sa.Column("reward_time", sa.Integer(), nullable=True),
        sa.Column("boosts", sa.Integer(), nullable=True),
        sa.Column("majinize", sa.Integer(), nullable=True),
        sa.Column("bless_level", sa.Integer(), nullable=True),
        sa.Column("read_mortal_board", sa.Integer(), nullable=True),
        sa.Column("read_immortal_board", sa.Integer(), nullable=True),
        sa.Column("read_request_board", sa.Integer(), nullable=True),
        sa.Column("read_punishment_board", sa.Integer(), nullable=True),
        sa.Column("read_builder_board", sa.Integer(), nullable=True),
        sa.Column("right_arm", sa.Integer(), nullable=True),
        sa.Column("left_arm", sa.Integer(), nullable=True),
        sa.Column("right_leg", sa.Integer(), nullable=True),
        sa.Column("left_leg", sa.Integer(), nullable=True),
        sa.Column("rpp", sa.Integer(), nullable=True),
        sa.Column("rpp_bank", sa.Integer(), nullable=True),
        sa.Column("suppression", sa.Integer(), nullable=True),
        sa.Column("suppressed", sa.Integer(), nullable=True),
        sa.Column("total_rpp", sa.Integer(), nullable=True),
        sa.Column("death_count", sa.Integer(), nullable=True),
        sa.Column("agility_training", sa.Integer(), nullable=True),
        sa.Column("constitution_training", sa.Integer(), nullable=True),
        sa.Column("intelligence_training", sa.Integer(), nullable=True),
        sa.Column("speed_training", sa.Integer(), nullable=True),
        sa.Column("strength_training", sa.Integer(), nullable=True),
        sa.Column("wisdom_training", sa.Integer(), nullable=True),
        sa.Column("star_phase", sa.Integer(), nullable=True),
        sa.Column("mimic", sa.Text(), nullable=True),
        sa.Column("skill_slots", sa.Integer(), nullable=True),
        sa.Column("tail_growth", sa.Integer(), nullable=True),
        sa.Column("rdisplay", sa.Text(), nullable=True),
        sa.Column("relax_count", sa.Integer(), nullable=True),
        sa.Column("has_skills", sa.Boolean(), nullable=False),
        sa.Column("bonuses", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("has_skill_bonuses", sa.Boolean(), nullable=False),
        sa.Column("has_affects", sa.Boolean(), nullable=False),
        sa.Column("colors", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("max_hit", sa.Integer(), nullable=True),
        sa.Column("max_mana", sa.Integer(), nullable=True),
        sa.Column("max_move", sa.Integer(), nullable=True),
        sa.Column("max_ki", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_characters_key"), "characters", ["key"], unique=True)
    op.create_table(
        "intro_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_intro_lists_key"), "intro_lists", ["key"], unique=True)
    op.create_table(
        "lockout_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "player_indexes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "sense_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("sensed", sa.JSON(none_as_null=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sense_lists_key"), "sense_lists", ["key"], unique=True)
    op.create_table(
        "variable_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_variable_lists_key"), "variable_lists", ["key"], unique=True)
    op.create_table(
        "aliases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("alias_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("alias", sa.Text(), nullable=False),
        sa.Column("replacement", sa.Text(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["alias_list_id"], ["alias_lists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_aliases_alias_list_id"), "aliases", ["alias_list_id"], unique=False)
    op.create_table(
        "character_affects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("character_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("duration", sa.Integer(), nullable=False),
        sa.Column("modifier", sa.Integer(), nullable=False),
        sa.Column("location", sa.Text(), nullable=False),
        sa.Column("flag", sa.Text(), nullable=False),
        sa.Column("specific", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_character_affects_character_id"), "character_affects", ["character_id"], unique=False)
    op.create_table(
        "character_skill_bonuses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("character_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("skill", sa.Text(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("perfection", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_character_skill_bonuses_character_id"), "character_skill_bonuses", ["character_id"], unique=False
    )
    op.create_table(
        "character_skills",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("character_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("skill", sa.Text(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("perfection", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["characters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_character_skills_character_id"), "character_skills", ["character_id"], unique=False)
    op.create_table(
        "introductions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("intro_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("called", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["intro_list_id"], ["intro_lists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_introductions_intro_list_id"), "introductions", ["intro_list_id"], unique=False)
    op.create_table(
        "lockout_lines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("lockout_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("line", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["lockout_list_id"], ["lockout_lists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lockout_lines_lockout_list_id"), "lockout_lines", ["lockout_list_id"], unique=False)
    op.create_table(
        "player_index_entries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("player_index_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("flags", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("last_logon", sa.Integer(), nullable=False),
        sa.Column("admin_level", sa.Text(), nullable=False),
        sa.Column("ship", sa.Integer(), nullable=False),
        sa.Column("ship_room", sa.Integer(), nullable=False),
        sa.Column("played", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["player_index_id"], ["player_indexes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_player_index_entries_player_index_id"), "player_index_entries", ["player_index_id"], unique=False
    )
    op.create_table(
        "player_variables",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("variable_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("context", sa.Integer(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["variable_list_id"], ["variable_lists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_player_variables_variable_list_id"), "player_variables", ["variable_list_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_player_variables_variable_list_id"), table_name="player_variables")
    op.drop_table("player_variables")
    op.drop_index(op.f("ix_player_index_entries_player_index_id"), table_name="player_index_entries")
    op.drop_table("player_index_entries")
    op.drop_index(op.f("ix_lockout_lines_lockout_list_id"), table_name="lockout_lines")
    op.drop_table("lockout_lines")
    op.drop_index(op.f("ix_introductions_intro_list_id"), table_name="introductions")
    op.drop_table("introductions")
    op.drop_index(op.f("ix_character_skills_character_id"), table_name="character_skills")
    op.drop_table("character_skills")
    op.drop_index(op.f("ix_character_skill_bonuses_character_id"), table_name="character_skill_bonuses")
    op.drop_table("character_skill_bonuses")
    op.drop_index(op.f("ix_character_affects_character_id"), table_name="character_affects")
    op.drop_table("character_affects")
    op.drop_index(op.f("ix_aliases_alias_list_id"), table_name="aliases")
    op.drop_table("aliases")
    op.drop_index(op.f("ix_variable_lists_key"), table_name="variable_lists")
    op.drop_table("variable_lists")
    op.drop_index(op.f("ix_sense_lists_key"), table_name="sense_lists")
    op.drop_table("sense_lists")
    op.drop_table("player_indexes")
    op.drop_table("lockout_lists")
    op.drop_index(op.f("ix_intro_lists_key"), table_name="intro_lists")
    op.drop_table("intro_lists")
    op.drop_index(op.f("ix_characters_key"), table_name="characters")
    op.drop_table("characters")
    op.drop_index(op.f("ix_alias_lists_key"), table_name="alias_lists")
    op.drop_table("alias_lists")
