"""Track agent stages and persist investigation cases."""

import sqlalchemy as sa
from alembic import op


revision = "0004_investigations"
down_revision = "0003_analysis"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "agent_executions",
        sa.Column("run_id", sa.String(32), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("code", sa.String(40), primary_key=True),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("started_at_ms", sa.BigInteger),
        sa.Column("finished_at_ms", sa.BigInteger),
        sa.Column("result", sa.JSON(none_as_null=True)),
        sa.Column("failure", sa.String(255)),
    )
    op.create_table(
        "investigation_cases",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("run_id", sa.String(32), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_id", sa.String(32), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_type", sa.String(20), nullable=False),
        sa.Column("target", sa.String(255), nullable=False),
        sa.Column("title", sa.String(280), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at_ms", sa.BigInteger, nullable=False),
        sa.Column("findings", sa.JSON, nullable=False),
        sa.Column("report", sa.JSON, nullable=False),
    )
    op.create_index("ix_investigation_cases_dataset_time", "investigation_cases", ["dataset_id", "created_at_ms"])


def downgrade():
    op.drop_table("investigation_cases")
    op.drop_table("agent_executions")
