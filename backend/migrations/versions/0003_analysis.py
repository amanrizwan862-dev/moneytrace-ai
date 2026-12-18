"""Persist analysis runs with transaction and account risk results."""

import sqlalchemy as sa
from alembic import op


revision = "0003_analysis"
down_revision = "0002_datasets"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("dataset_id", sa.String(32), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("active_dataset", sa.String(32), unique=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("config", sa.JSON, nullable=False),
        sa.Column("summary", sa.JSON(none_as_null=True)),
        sa.Column("failure", sa.String(255)),
        sa.Column("started_at_ms", sa.BigInteger, nullable=False),
        sa.Column("finished_at_ms", sa.BigInteger),
    )
    op.create_index("ix_analysis_runs_dataset_time", "analysis_runs", ["dataset_id", "started_at_ms"])
    op.create_table(
        "transaction_results",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("run_id", sa.String(32), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("transaction_id", sa.Integer, sa.ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("risk_score", sa.Integer, nullable=False),
        sa.Column("risk_band", sa.String(16), nullable=False),
        sa.Column("anomaly_score", sa.Float),
        sa.Column("flagged", sa.Boolean, nullable=False),
        sa.Column("method_flags", sa.JSON, nullable=False),
        sa.Column("components", sa.JSON, nullable=False),
        sa.Column("evidence", sa.JSON, nullable=False),
        sa.UniqueConstraint("run_id", "transaction_id", name="uq_transaction_results_run"),
    )
    op.create_index("ix_transaction_results_risk", "transaction_results", ["run_id", "risk_score"])

    op.create_table(
        "account_results",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("run_id", sa.String(32), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("account_identifier", sa.String(255), nullable=False),
        sa.Column("score", sa.Integer, nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("transaction_count", sa.Integer, nullable=False),
        sa.Column("flagged_count", sa.Integer, nullable=False),
        sa.UniqueConstraint("run_id", "account_identifier", name="uq_account_results_run"),
    )
    op.create_index("ix_account_results_risk", "account_results", ["run_id", "score"])


def downgrade():
    op.drop_table("account_results")
    op.drop_table("transaction_results")
    op.drop_table("analysis_runs")
