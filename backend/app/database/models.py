from sqlalchemy import BigInteger, ForeignKey, Index, JSON, LargeBinary, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[int] = mapped_column(BigInteger)


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(80))
    timestamp: Mapped[int] = mapped_column(BigInteger)
    dataset_id: Mapped[str | None] = mapped_column(String(32))


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (Index("uq_datasets_owner_demo", "owner_id", "demo_key", unique=True),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    demo_key: Mapped[str | None] = mapped_column(String(40))
    uploaded_at: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(16))
    record_count: Mapped[int]
    columns: Mapped[list] = mapped_column(JSON)
    staged_rows: Mapped[list | None] = mapped_column(JSON(none_as_null=True))
    processing_summary: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    row_issues: Mapped[list | None] = mapped_column(JSON(none_as_null=True))
    import_options: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint("dataset_id", "source_row", name="uq_transactions_source"),
        Index("ix_transactions_dataset_time", "dataset_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    source_row: Mapped[int]
    transaction_id: Mapped[str | None] = mapped_column(String(255))
    timestamp: Mapped[str] = mapped_column(String(40))
    sender_account: Mapped[str] = mapped_column(String(255))
    receiver_account: Mapped[str] = mapped_column(String(255))
    sender_country: Mapped[str | None] = mapped_column(String(80))
    receiver_country: Mapped[str | None] = mapped_column(String(80))
    amount: Mapped[str] = mapped_column(String(24))
    amount_units: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str | None] = mapped_column(String(3))
    transaction_type: Mapped[str | None] = mapped_column(String(255))
    balances: Mapped[dict] = mapped_column(JSON)
    label: Mapped[bool | None]


class DatasetPreference(Base):
    __tablename__ = "dataset_preferences"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    __table_args__ = (Index("ix_analysis_runs_dataset_time", "dataset_id", "started_at_ms"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    active_dataset: Mapped[str | None] = mapped_column(String(32), unique=True)
    status: Mapped[str] = mapped_column(String(16))
    config: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    failure: Mapped[str | None] = mapped_column(String(255))
    started_at_ms: Mapped[int] = mapped_column(BigInteger)
    finished_at_ms: Mapped[int | None] = mapped_column(BigInteger)


class TransactionResult(Base):
    __tablename__ = "transaction_results"
    __table_args__ = (
        UniqueConstraint("run_id", "transaction_id", name="uq_transaction_results_run"),
        Index("ix_transaction_results_risk", "run_id", "risk_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"))
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"))
    risk_score: Mapped[int]
    risk_band: Mapped[str] = mapped_column(String(16))
    anomaly_score: Mapped[float | None]
    ai_priority: Mapped[float | None]
    flagged: Mapped[bool]
    method_flags: Mapped[dict] = mapped_column(JSON)
    components: Mapped[dict] = mapped_column(JSON)
    evidence: Mapped[list] = mapped_column(JSON)


class AccountResult(Base):
    __tablename__ = "account_results"
    __table_args__ = (
        UniqueConstraint("run_id", "account_identifier", name="uq_account_results_run"),
        Index("ix_account_results_risk", "run_id", "score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"))
    account_identifier: Mapped[str] = mapped_column(String(255))
    score: Mapped[int]
    category: Mapped[str] = mapped_column(String(16))
    transaction_count: Mapped[int]
    flagged_count: Mapped[int]



class AgentExecution(Base):
    __tablename__ = "agent_executions"

    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), primary_key=True)
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    position: Mapped[int]
    status: Mapped[str] = mapped_column(String(16))
    started_at_ms: Mapped[int | None] = mapped_column(BigInteger)
    finished_at_ms: Mapped[int | None] = mapped_column(BigInteger)
    result: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    failure: Mapped[str | None] = mapped_column(String(255))


class InvestigationCase(Base):
    __tablename__ = "investigation_cases"
    __table_args__ = (Index("ix_investigation_cases_dataset_time", "dataset_id", "created_at_ms"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"))
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    target_type: Mapped[str] = mapped_column(String(20))
    target: Mapped[str] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(280))
    status: Mapped[str] = mapped_column(String(16))
    created_at_ms: Mapped[int] = mapped_column(BigInteger)
    findings: Mapped[dict] = mapped_column(JSON)
    report: Mapped[dict] = mapped_column(JSON)



class UserSettings(Base):
    __tablename__ = "user_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    detection: Mapped[dict] = mapped_column(JSON)


class GeneratedReport(Base):
    __tablename__ = "generated_reports"
    __table_args__ = (Index("ix_generated_reports_dataset_time", "dataset_id", "created_at_ms"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(36))
    format: Mapped[str] = mapped_column(String(6))
    created_at_ms: Mapped[int] = mapped_column(BigInteger)
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
