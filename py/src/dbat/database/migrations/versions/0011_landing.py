"""Landing as data (the migration's M4a): the landing sites, each a place with its name or a ship's pad's code, and a
planet's sky, warp point and one place to fly off from, and whether the shadow dragons may scatter in a zone."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

_PLACES = ("orbit", "warp_point", "launch_from")


def upgrade() -> None:
    op.create_table(
        "landing_sites",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("at_room", sa.Integer(), nullable=True),
        sa.Column("at_grid", sa.Text(), nullable=True),
        sa.Column("at_grid_number", sa.Integer(), nullable=True),
        sa.Column("at_x", sa.Integer(), nullable=True),
        sa.Column("at_y", sa.Integer(), nullable=True),
        sa.Column("at_z", sa.Integer(), nullable=True),
        sa.Column("flyers", sa.Boolean(), nullable=False),
        sa.Column("ships", sa.Boolean(), nullable=False),
        sa.Column("pad", sa.Text(), nullable=True),
        sa.CheckConstraint("at_room IS NOT NULL OR at_grid IS NOT NULL", name="landing_sites_at_somewhere"),
        sa.CheckConstraint("at_room IS NULL OR at_grid IS NULL", name="landing_sites_at_one_place"),
        sa.ForeignKeyConstraint(["at_room"], ["rooms.number"], initially="DEFERRED", deferrable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("landing_sites", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_landing_sites_at_room"), ["at_room"], unique=False)
        batch_op.create_index(batch_op.f("ix_landing_sites_number"), ["number"], unique=True)
    with op.batch_alter_table("zones", schema=None) as batch_op:
        for p in _PLACES:
            batch_op.add_column(sa.Column(f"{p}_room", sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column(f"{p}_grid", sa.Text(), nullable=True))
            batch_op.add_column(sa.Column(f"{p}_grid_number", sa.Integer(), nullable=True))
            for axis in "xyz":
                batch_op.add_column(sa.Column(f"{p}_{axis}", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("dragon_balls", sa.Boolean(), nullable=True))
        for p in _PLACES:
            batch_op.create_index(batch_op.f(f"ix_zones_{p}_room"), [f"{p}_room"], unique=False)
            batch_op.create_foreign_key(
                f"fk_zones_{p}_room", "rooms", [f"{p}_room"], ["number"], ondelete="SET NULL", initially="DEFERRED",
                deferrable=True, use_alter=True,
            )  # fmt: skip
            batch_op.create_check_constraint(f"zones_{p}_one_place", sa.text(f"{p}_room IS NULL OR {p}_grid IS NULL"))


def downgrade() -> None:
    with op.batch_alter_table("zones", schema=None) as batch_op:
        for p in _PLACES:
            batch_op.drop_constraint(f"zones_{p}_one_place", type_="check")
            batch_op.drop_constraint(f"fk_zones_{p}_room", type_="foreignkey")
            batch_op.drop_index(batch_op.f(f"ix_zones_{p}_room"))
        batch_op.drop_column("dragon_balls")
        for p in _PLACES:
            for column in ("room", "grid", "grid_number", "x", "y", "z"):
                batch_op.drop_column(f"{p}_{column}")
    with op.batch_alter_table("landing_sites", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_landing_sites_number"))
        batch_op.drop_index(batch_op.f("ix_landing_sites_at_room"))
    op.drop_table("landing_sites")
