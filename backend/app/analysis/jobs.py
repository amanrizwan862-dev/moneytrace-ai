import logging
import time
from collections.abc import Callable
from typing import TypeVar

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from app.agents.pipeline import (
    AnomalyDetectionAgent, DataProcessingAgent, GraphAnalysisAgent, InvestigationAgent,
    PatternDetectionAgent, RiskAssessmentAgent, evidence_counts,
)
from app.agents.records import finish_unresolved_stages
from app.analysis.contracts import DetectionConfig
from app.analysis.run_timing import STALE_RUN_MS, timestamp_ms
from app.database.models import AccountResult, AgentExecution, AnalysisRun, AuditLog, Dataset, TransactionResult


logger = logging.getLogger(__name__)
StageResult = TypeVar("StageResult")


class InactiveRun(Exception):
    pass


def stage(
    engine, run_id: str, code: str, work: Callable[[], StageResult],
    summary: Callable[[StageResult], dict],
) -> StageResult:
    with Session(engine) as session:
        count = session.execute(
            update(AgentExecution)
            .where(AgentExecution.run_id == run_id, AgentExecution.code == code, AgentExecution.status == "queued")
            .values(status="running", started_at_ms=timestamp_ms())
        ).rowcount
        if count != 1:
            raise InactiveRun
        session.commit()
    result = work()
    with Session(engine) as session:
        count = session.execute(
            update(AgentExecution)
            .where(AgentExecution.run_id == run_id, AgentExecution.code == code, AgentExecution.status == "running")
            .values(status="completed", finished_at_ms=timestamp_ms(), result=summary(result))
        ).rowcount
        if count != 1:
            raise InactiveRun
        session.commit()
    return result


def run_analysis(engine, run_id):
    try:
        with Session(engine) as session:
            changed = session.execute(
                update(AnalysisRun).where(AnalysisRun.id == run_id, AnalysisRun.status == "queued")
                .values(status="running")
            )
            if changed.rowcount != 1:
                return
            session.commit()
            run = session.get(AnalysisRun, run_id)
            if run is None:
                return
            dataset_id = run.dataset_id
            config = DetectionConfig.model_validate(run.config)

        def prepare():
            with Session(engine) as session:
                return DataProcessingAgent().run(session, dataset_id)

        data = stage(engine, run_id, "data_processing", prepare, lambda output: {
            "records_prepared": len(output.transfers), "excluded_during_import": output.quality.get("excluded_rows", 0),
        })
        anomaly = stage(engine, run_id, "anomaly_detection", lambda: AnomalyDetectionAgent().run(data, config), lambda output: {
            "isolation_forest_fitted": any(score is not None for score in output.scores),
            "anomalies": sum(finding is not None for finding in output.evidence),
            "random_forest_evaluated": not isinstance(output.evaluation, str) and output.evaluation.random_forest is not None,
        })
        graph = stage(engine, run_id, "graph_analysis", lambda: GraphAnalysisAgent().run(data, config), lambda output: {
            **output.statistics, **evidence_counts(output.evidence),
        })
        patterns = stage(engine, run_id, "pattern_detection", lambda: PatternDetectionAgent().run(data, config), lambda output: (
            evidence_counts(output.evidence)
        ))
        risk = stage(engine, run_id, "risk_assessment", lambda: RiskAssessmentAgent().run(data, anomaly, graph, patterns, config), lambda output: {
            "transactions_scored": len(output.transactions), "accounts_scored": len(output.accounts),
            "flagged_transactions": output.summary["method_counts"]["hybrid"],
        })
        report = stage(engine, run_id, "investigation", lambda: InvestigationAgent().run(risk), lambda output: output)
        publish(engine, run_id, dataset_id, {**risk.summary, "investigation_summary": report}, risk.transactions, risk.accounts)
    except InactiveRun:
        return
    except Exception as error:
        logger.error("Analysis run %s failed (%s).", run_id, type(error).__name__)
        mark_failed(engine, run_id, "An agent could not complete the analysis. Retry the dataset analysis.")


def publish(engine, run_id, dataset_id, summary, transactions, accounts):
    with Session(engine) as session:
        changed = session.execute(
            update(AnalysisRun).where(AnalysisRun.id == run_id, AnalysisRun.status == "running")
            .values(status="completed", active_dataset=None, summary=summary, finished_at_ms=timestamp_ms())
        )
        if changed.rowcount != 1:
            return
        for results, model in ((transactions, TransactionResult), (accounts, AccountResult)):
            for offset in range(0, len(results), 1000):
                session.execute(insert(model), [{**item, "run_id": run_id} for item in results[offset:offset + 1000]])
        owner_id = session.scalar(select(Dataset.owner_id).where(Dataset.id == dataset_id))
        session.add(AuditLog(
            user_id=owner_id, action="complete_analysis", timestamp=int(time.time()), dataset_id=dataset_id,
        ))
        session.commit()


def mark_failed(engine, run_id, message):
    now = timestamp_ms()
    with Session(engine) as session:
        changed = session.execute(
            update(AnalysisRun).where(AnalysisRun.id == run_id, AnalysisRun.status.in_(("queued", "running")))
            .values(status="failed", active_dataset=None, finished_at_ms=now, failure=message)
        )
        if changed.rowcount == 1:
            finish_unresolved_stages(session, run_id, now, message)
            session.commit()
