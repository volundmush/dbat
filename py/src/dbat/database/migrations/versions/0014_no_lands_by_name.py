"""Every ship lands at a site by name now (the migration's M6a, after Andrew's ruling): a Vehicle prototype's
lands_by_name goes."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("vehicle_prototypes", schema=None) as batch_op:
        batch_op.drop_column("lands_by_name")


def downgrade() -> None:
    with op.batch_alter_table("vehicle_prototypes", schema=None) as batch_op:
        batch_op.add_column(sa.Column("lands_by_name", sa.Boolean(), nullable=False, server_default=sa.false()))
