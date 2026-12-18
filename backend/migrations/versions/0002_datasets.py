"""Store owner-scoped uploads and normalized transaction records."""

import sqlalchemy as sa
from alembic import op


revision = "0002_datasets"
down_revision = "0001_authentication"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "datasets",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("uploaded_at", sa.BigInteger, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("record_count", sa.Integer, nullable=False),
        sa.Column("columns", sa.JSON, nullable=False),
        sa.Column("staged_rows", sa.JSON(none_as_null=True)),
        sa.Column("processing_summary", sa.JSON(none_as_null=True)),
        sa.Column("row_issues", sa.JSON(none_as_null=True)),
        sa.Column("import_options", sa.JSON(none_as_null=True)),
    )
    op.create_index("ix_datasets_owner_id", "datasets", ["owner_id"])
    op.create_table(
        "transactions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dataset_id", sa.String(32), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_row", sa.Integer, nullable=False),
        sa.Column("transaction_id", sa.String(255)),
        sa.Column("timestamp", sa.String(40), nullable=False),
        sa.Column("sender_account", sa.String(255), nullable=False),
        sa.Column("receiver_account", sa.String(255), nullable=False),
        sa.Column("amount", sa.String(24), nullable=False),
        sa.Column("amount_units", sa.BigInteger, nullable=False),
        sa.Column("currency", sa.String(3)),
        sa.Column("transaction_type", sa.String(255)),
        sa.Column("balances", sa.JSON, nullable=False),
        sa.Column("label", sa.Boolean),
        sa.UniqueConstraint("dataset_id", "source_row", name="uq_transactions_source"),
    )
    op.create_index("ix_transactions_dataset_time", "transactions", ["dataset_id", "timestamp"])
    op.create_table(
        "dataset_preferences",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("dataset_id", sa.String(32), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
    )
    with op.batch_alter_table("audit_logs") as batch:
        batch.add_column(sa.Column("dataset_id", sa.String(32)))


def downgrade():
    with op.batch_alter_table("audit_logs") as batch:
        batch.drop_column("dataset_id")
    op.drop_table("dataset_preferences")
    op.drop_table("transactions")
    op.drop_table("datasets")
