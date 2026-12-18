"""Add optional endpoint countries to imported transfers."""

import sqlalchemy as sa
from alembic import op


revision = "0007_transfer_countries"
down_revision = "0006_demo"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("transactions", sa.Column("sender_country", sa.String(80), nullable=True))
    op.add_column("transactions", sa.Column("receiver_country", sa.String(80), nullable=True))


def downgrade():
    op.drop_column("transactions", "receiver_country")
    op.drop_column("transactions", "sender_country")
