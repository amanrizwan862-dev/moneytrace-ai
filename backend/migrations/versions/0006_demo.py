"""Identify the versioned synthetic demonstration per owner."""

import sqlalchemy as sa
from alembic import op


revision = "0006_demo"
down_revision = "0005_workspace"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("datasets", sa.Column("demo_key", sa.String(40), nullable=True))
    op.create_index("uq_datasets_owner_demo", "datasets", ["owner_id", "demo_key"], unique=True)


def downgrade():
    op.drop_index("uq_datasets_owner_demo", table_name="datasets")
    op.drop_column("datasets", "demo_key")
