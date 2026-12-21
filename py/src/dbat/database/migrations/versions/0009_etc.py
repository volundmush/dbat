"""The rest of etc (the migration's M2c): the clock, the toplist, the bans, the disabled commands, the house control
file, the mail, the auction, the bulletin boards and the logs players write to; and what the game only reads: the
level tables, the OLC's context help and the invalid names."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auctions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "ban_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "boards",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("board", sa.Integer(), nullable=False),
        sa.Column("read_level", sa.Integer(), nullable=False),
        sa.Column("write_level", sa.Integer(), nullable=False),
        sa.Column("remove_level", sa.Integer(), nullable=False),
        sa.Column("saved_at", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_boards_board"), "boards", ["board"], unique=True)
    op.create_table(
        "context_help_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "disabled_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "game_clocks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("began", sa.Integer(), nullable=False),
        sa.Column("news_update", sa.Integer(), nullable=False),
        sa.Column("board_new_mort", sa.Integer(), nullable=False),
        sa.Column("board_new_duo", sa.Integer(), nullable=False),
        sa.Column("board_new_cod", sa.Integer(), nullable=False),
        sa.Column("board_new_bui", sa.Integer(), nullable=False),
        sa.Column("board_new_imm", sa.Integer(), nullable=False),
        sa.Column("interest_time", sa.Integer(), nullable=False),
        sa.Column("last_interest", sa.Integer(), nullable=False),
        sa.Column("high_player_count", sa.Integer(), nullable=False),
        sa.Column("player_count_date", sa.Integer(), nullable=False),
        sa.Column("wish_time", sa.Integer(), nullable=False),
        sa.Column("player_count", sa.Integer(), nullable=False),
        sa.Column("last_payout", sa.Integer(), nullable=False),
        sa.Column("last_pay_type", sa.Integer(), nullable=False),
        sa.Column("last_news", sa.Integer(), nullable=False),
        sa.Column("dragon_ball_time", sa.Integer(), nullable=False),
        sa.Column("selfish_meter", sa.Integer(), nullable=False),
        sa.Column("shadow_dragon_1", sa.Text(), nullable=True),
        sa.Column("shadow_dragon_2", sa.Text(), nullable=True),
        sa.Column("shadow_dragon_3", sa.Text(), nullable=True),
        sa.Column("shadow_dragon_4", sa.Text(), nullable=True),
        sa.Column("shadow_dragon_5", sa.Text(), nullable=True),
        sa.Column("shadow_dragon_6", sa.Text(), nullable=True),
        sa.Column("shadow_dragon_7", sa.Text(), nullable=True),
        sa.Column("era_players", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "house_controls",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "invalid_name_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "level_tables",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("experience", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "mailboxes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "report_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_report_logs_name"), "report_logs", ["name"], unique=True)
    op.create_table(
        "toplists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "auction_lots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("auction_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("object", sa.Integer(), nullable=False),
        sa.Column("seller", sa.Text(), nullable=True),
        sa.Column("seller_id", sa.Integer(), nullable=False),
        sa.Column("bidder_id", sa.Integer(), nullable=False),
        sa.Column("starting_bid", sa.Integer(), nullable=False),
        sa.Column("bid", sa.Integer(), nullable=False),
        sa.Column("ends_at", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["auction_id"], ["auctions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_auction_lots_auction_id"), "auction_lots", ["auction_id"], unique=False)
    op.create_table(
        "bans",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ban_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("site", sa.Text(), nullable=False),
        sa.Column("banned_at", sa.Integer(), nullable=False),
        sa.Column("banned_by", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["ban_list_id"], ["ban_lists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_bans_ban_list_id"), "bans", ["ban_list_id"], unique=False)
    op.create_table(
        "board_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("board_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("poster", sa.Text(), nullable=False),
        sa.Column("posted_at", sa.Integer(), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_board_messages_board_id"), "board_messages", ["board_id"], unique=False)
    op.create_table(
        "board_readers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("board_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("slot", sa.Integer(), nullable=False),
        sa.Column("reader", sa.Text(), nullable=False),
        sa.Column("read_at", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_board_readers_board_id"), "board_readers", ["board_id"], unique=False)
    op.create_table(
        "context_help",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("context_help_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("context", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("before", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["context_help_list_id"], ["context_help_lists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_context_help_context_help_list_id"), "context_help", ["context_help_list_id"], unique=False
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
    op.create_index(
        op.f("ix_controlled_houses_house_control_id"), "controlled_houses", ["house_control_id"], unique=False
    )
    op.create_table(
        "disabled_commands",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("disabled_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("command", sa.Text(), nullable=False),
        sa.Column("subcommand", sa.Integer(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("disabled_by", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["disabled_list_id"], ["disabled_lists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_disabled_commands_disabled_list_id"), "disabled_commands", ["disabled_list_id"], unique=False
    )
    op.create_table(
        "invalid_names",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("invalid_name_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["invalid_name_list_id"], ["invalid_name_lists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_invalid_names_invalid_name_list_id"), "invalid_names", ["invalid_name_list_id"], unique=False
    )
    op.create_table(
        "letters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("mailboxe_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("to", sa.Integer(), nullable=False),
        sa.Column("sender", sa.Integer(), nullable=False),
        sa.Column("sent_at", sa.Integer(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["mailboxe_id"], ["mailboxes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_letters_mailboxe_id"), "letters", ["mailboxe_id"], unique=False)
    op.create_table(
        "level_classes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("level_table_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("sensei", sa.Text(), nullable=False),
        sa.Column("base_hit", sa.Integer(), nullable=False),
        sa.Column("fortitude", sa.Integer(), nullable=False),
        sa.Column("reflex", sa.Integer(), nullable=False),
        sa.Column("will", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["level_table_id"], ["level_tables.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_level_classes_level_table_id"), "level_classes", ["level_table_id"], unique=False)
    op.create_table(
        "report_entries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("report_log_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("entry", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["report_log_id"], ["report_logs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_report_entries_report_log_id"), "report_entries", ["report_log_id"], unique=False)
    op.create_table(
        "toplist_places",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("toplist_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["toplist_id"], ["toplists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_toplist_places_toplist_id"), "toplist_places", ["toplist_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_toplist_places_toplist_id"), table_name="toplist_places")
    op.drop_table("toplist_places")
    op.drop_index(op.f("ix_report_entries_report_log_id"), table_name="report_entries")
    op.drop_table("report_entries")
    op.drop_index(op.f("ix_level_classes_level_table_id"), table_name="level_classes")
    op.drop_table("level_classes")
    op.drop_index(op.f("ix_letters_mailboxe_id"), table_name="letters")
    op.drop_table("letters")
    op.drop_index(op.f("ix_invalid_names_invalid_name_list_id"), table_name="invalid_names")
    op.drop_table("invalid_names")
    op.drop_index(op.f("ix_disabled_commands_disabled_list_id"), table_name="disabled_commands")
    op.drop_table("disabled_commands")
    op.drop_index(op.f("ix_controlled_houses_house_control_id"), table_name="controlled_houses")
    op.drop_table("controlled_houses")
    op.drop_index(op.f("ix_context_help_context_help_list_id"), table_name="context_help")
    op.drop_table("context_help")
    op.drop_index(op.f("ix_board_readers_board_id"), table_name="board_readers")
    op.drop_table("board_readers")
    op.drop_index(op.f("ix_board_messages_board_id"), table_name="board_messages")
    op.drop_table("board_messages")
    op.drop_index(op.f("ix_bans_ban_list_id"), table_name="bans")
    op.drop_table("bans")
    op.drop_index(op.f("ix_auction_lots_auction_id"), table_name="auction_lots")
    op.drop_table("auction_lots")
    op.drop_table("toplists")
    op.drop_index(op.f("ix_report_logs_name"), table_name="report_logs")
    op.drop_table("report_logs")
    op.drop_table("mailboxes")
    op.drop_table("level_tables")
    op.drop_table("invalid_name_lists")
    op.drop_table("house_controls")
    op.drop_table("game_clocks")
    op.drop_table("disabled_lists")
    op.drop_table("context_help_lists")
    op.drop_index(op.f("ix_boards_board"), table_name="boards")
    op.drop_table("boards")
    op.drop_table("ban_lists")
    op.drop_table("auctions")
