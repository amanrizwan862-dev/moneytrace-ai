"""Persist the optional holdout AI review-priority score."""

import sqlalchemy as sa
from alembic import op


revision = "0008_ai_review_priority"
down_revision = "0007_transfer_countries"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("transaction_results", sa.Column("ai_priority", sa.Float(), nullable=True))


def downgrade():
    op.drop_column("transaction_results", "ai_priority")
