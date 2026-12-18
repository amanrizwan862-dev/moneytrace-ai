from sqlalchemy import insert, update
from sqlalchemy.orm import Session


from app.database.models import AgentExecution


STAGES = (
    ("data_processing", "Data processing"),
    ("anomaly_detection", "Anomaly detection"),
    ("graph_analysis", "Graph analysis"),
    ("pattern_detection", "Pattern detection"),
    ("risk_assessment", "Risk assessment"),
    ("investigation", "Investigation and reporting"),
)


def queue_stages(session: Session, run_id: str):
    session.execute(insert(AgentExecution), [
        {"run_id": run_id, "code": code, "position": index, "status": "queued"}
        for index, (code, _) in enumerate(STAGES, start=1)
    ])


def finish_unresolved_stages(session: Session, run_id: str, now: int, message: str):
    session.execute(
        update(AgentExecution)
        .where(AgentExecution.run_id == run_id, AgentExecution.status == "running")
        .values(status="failed", finished_at_ms=now, failure=message)
    )
    session.execute(
        update(AgentExecution)
        .where(AgentExecution.run_id == run_id, AgentExecution.status == "queued")
        .values(status="skipped", finished_at_ms=now)
    )
