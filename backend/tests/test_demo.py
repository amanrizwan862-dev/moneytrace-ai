import csv
import io
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis.contracts import DetectionConfig
from app.core.security import password_hash
from app.database.models import AgentExecution, AnalysisRun, Dataset, Transaction, User
from test_analysis import import_sample
from test_auth import client, credentials


def test_demo_loading_is_owner_scoped_idempotent_and_labeled_in_exports(client):
    assert client.post("/api/datasets/demo").status_code == 401
    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    original, _ = import_sample(client)
    first = client.post("/api/datasets/demo")
    assert first.status_code == 200, first.text
    demo = first.json()
    assert demo["is_demo"] and demo["record_count"] == 138 and demo["status"] == "ready"
    assert demo["id"] != original
    assert client.post("/api/datasets/demo").json() == demo
    library = client.get("/api/datasets").json()
    assert library["selected_id"] == demo["id"]
    assert {item["id"]: item["is_demo"] for item in library["items"]} == {original: False, demo["id"]: True}

    generated = client.post("/api/reports/generate", json={"dataset_id": demo["id"], "kind": "quality", "format": "csv"})
    assert generated.status_code == 201, generated.text
    exported = client.get(f"/api/reports/{generated.json()['id']}/download")
    rows = list(csv.reader(io.StringIO(exported.content.decode("utf-8-sig"))))
    assert any("Synthetic demo data." in column for row in rows for column in row)

    with Session(client.app.state.engine) as session:
        session.add(User(
            name="Second demo user", email="another-demo@moneytrace-demo.org",
            role="demo", password_hash=password_hash.hash("Demo-Owner-Password"), created_at=int(time.time()),
        ))
        session.commit()
    assert client.post("/api/auth/login", json=credentials(
        email="another-demo@moneytrace-demo.org", password="Demo-Owner-Password",
    )).status_code == 200
    other = client.post("/api/datasets/demo").json()
    assert other["is_demo"] and other["id"] != demo["id"]
    assert client.get("/api/datasets/" + demo["id"]).status_code == 404
    with Session(client.app.state.engine) as session:
        assert session.scalar(select(func.count(Transaction.id)).where(Transaction.dataset_id == demo["id"])) == 138
        assert session.scalar(select(func.count(Dataset.id)).where(Dataset.demo_key.is_not(None))) == 2


def test_interrupted_run_can_be_replaced_and_preserves_its_stage_history(client):
    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    demo = client.post("/api/datasets/demo").json()
    dataset_id = demo["id"]
    old_id = "a" * 32
    with Session(client.app.state.engine) as session:
        session.add(AnalysisRun(
            id=old_id, dataset_id=dataset_id, active_dataset=dataset_id, status="running",
            config=DetectionConfig().model_dump(), started_at_ms=(time.time_ns() // 1_000_000) - 35 * 60 * 1000,
        ))
        session.flush()
        session.add(AgentExecution(run_id=old_id, code="data_processing", position=1, status="running"))
        session.add(AgentExecution(run_id=old_id, code="anomaly_detection", position=2, status="queued"))
        session.commit()

    path = f"/api/analysis/{dataset_id}"
    assert client.get(path + "/status").json()["status"] == "failed"
    retry = client.post(path + "/run")
    assert retry.status_code == 202, retry.text
    assert retry.json()["id"] != old_id
    assert client.get(path + "/results").json()["run"]["status"] == "completed"
    with Session(client.app.state.engine) as session:
        assert session.get(AnalysisRun, old_id).status == "failed"
        assert session.get(AgentExecution, (old_id, "data_processing")).status == "failed"
        assert session.get(AgentExecution, (old_id, "anomaly_detection")).status == "skipped"
