"""Persist generated reports and per-user detection preferences."""

import sqlalchemy as sa
from alembic import op


revision = "0005_workspace"
down_revision = "0004_investigations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_settings",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("detection", sa.JSON, nullable=False),
    )
    op.create_table(
        "generated_reports",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("dataset_id", sa.String(32), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(36), nullable=False),
        sa.Column("format", sa.String(6), nullable=False),
        sa.Column("created_at_ms", sa.BigInteger, nullable=False),
        sa.Column("content", sa.LargeBinary, nullable=False),
    )
    op.create_index("ix_generated_reports_dataset_time", "generated_reports", ["dataset_id", "created_at_ms"])


def downgrade():
    op.drop_table("generated_reports")
    op.drop_table("user_settings")
