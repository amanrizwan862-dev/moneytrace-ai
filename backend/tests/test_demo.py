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


def test_public_demo_recomputes_only_the_bundled_sample():
    from fastapi.testclient import TestClient

    from app.public_demo import create_public_demo

    with TestClient(create_public_demo()) as demo:
        current = demo.get("/api/auth/me")
        assert current.json()["public_demo"]
        assert "set-cookie" not in current.headers

        library = demo.get("/api/datasets").json()
        assert len(library["items"]) == 1 and library["items"][0]["is_demo"]
        dataset = library["selected_id"]
        results = f"/api/analysis/{dataset}/results"
        saved = demo.get(results).json()

        response = demo.post("/api/public-demo/run")
        assert response.status_code == 200, response.text
        summary = response.json()
        assert summary["total_transactions"] == 138
        assert summary["isolation_forest"]["available"]
        assert summary["method_counts"] == saved["summary"]["method_counts"]
        assert summary["investigation_summary"] == saved["summary"]["investigation_summary"]
        assert demo.get(results).json() == saved

        assert demo.post(f"/api/analysis/{dataset}/run").status_code == 405
        assert demo.post("/api/datasets/upload").status_code == 405


def test_public_demo_generates_fresh_reports_without_saving_them():
    from fastapi.testclient import TestClient

    from app.public_demo import create_public_demo
    from app.services.reports import TITLES

    with TestClient(create_public_demo()) as demo:
        dataset_id = demo.get("/api/datasets").json()["selected_id"]
        case_id = demo.get(f"/api/agents/{dataset_id}/cases").json()[0]["id"]
        history_url = f"/api/reports?dataset_id={dataset_id}"
        history = demo.get(history_url).json()
        endpoint = "/api/public-demo/reports"

        for kind, title in TITLES.items():
            for format in ("pdf", "csv"):
                report = demo.post(endpoint, json={
                    "dataset_id": dataset_id, "kind": kind, "format": format, "case_id": case_id,
                })
                assert report.status_code == 200, report.text
                assert report.headers["cache-control"] == "no-store"
                if format == "pdf":
                    assert report.headers["content-type"] == "application/pdf"
                    assert report.content.startswith(b"%PDF") and len(report.content) > 1000
                else:
                    assert report.headers["content-type"].startswith("text/csv")
                    csv_report = report.content.decode("utf-8-sig")
                    assert title in csv_report and "Synthetic demo data" in csv_report

        payload = {"dataset_id": dataset_id, "kind": "investigation", "format": "pdf", "case_id": "0" * 32}
        assert demo.post(endpoint, json=payload).status_code == 422
        assert demo.post(endpoint, json={**payload, "dataset_id": "0" * 32}).status_code == 404
        assert demo.post("/api/reports/generate", json=payload).status_code == 405
        assert demo.get(history_url).json() == history


def test_public_demo_opens_cases_answers_questions_and_exports_evidence():
    from fastapi.testclient import TestClient

    from app.public_demo import create_public_demo

    with TestClient(create_public_demo()) as demo:
        dataset_id = demo.get("/api/datasets").json()["selected_id"]
        agents = f"/api/agents/{dataset_id}"
        saved = demo.get(agents + "/cases").json()
        flagged = demo.get(f"/api/analysis/{dataset_id}/transactions?flagged=true&limit=1").json()["items"][0]
        account = demo.get(f"/api/analysis/{dataset_id}/accounts?limit=1").json()["items"][0]
        url = "/api/public-demo/cases"
        for subject in (
            {"target_type": "transaction", "target": str(flagged["id"])},
            {"target_type": "account", "target": account["account_identifier"]},
        ):
            opened = demo.post(url, json={"dataset_id": dataset_id, **subject})
            assert opened.status_code == 201, opened.text
            assert opened.json()["findings"]["evidence"]
            assert opened.json()["report"]["source"] == "local_template"
            answer = demo.post(url + "/question", json={
                "dataset_id": dataset_id, "case_subject": subject, "question": "Why was this flagged?",
            })
            assert answer.status_code == 200 and answer.json()["evidence_ids"]
            exported = demo.post("/api/public-demo/reports", json={
                "dataset_id": dataset_id, "case_subject": subject, "kind": "investigation", "format": "csv",
            })
            assert exported.status_code == 200 and opened.json()["title"] in exported.content.decode("utf-8-sig")

        original_answer = demo.post(url + "/question", json={
            "dataset_id": dataset_id, "case_id": saved[0]["id"], "question": "Which accounts are connected?",
        })
        assert original_answer.status_code == 200 and original_answer.json()["source"] == "case_evidence"
        assert demo.post(url, json={"dataset_id": "0" * 32, **subject}).status_code == 404
        assert demo.post(url, json={"dataset_id": dataset_id, "target_type": "account", "target": "absent"}).status_code == 404
        assert demo.post(agents + "/investigate", json=subject).status_code == 405
        assert demo.get(agents + "/cases").json() == saved
