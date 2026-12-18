import json as json_codec
import time

import httpx
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.pipeline import AnomalyDetectionAgent, STAGES
from app.agents.provider import gemini_review
from app.core.config import Settings
from app.core.security import password_hash
from app.database.models import AgentExecution, InvestigationCase, User
from test_analysis import import_sample
from test_auth import client, credentials


def open_dataset(client):
    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    return import_sample(client)[0]


def test_all_six_agents_record_output_and_cases_are_grounded_and_owner_scoped(client):
    dataset = open_dataset(client)
    assert client.get("/api/agents/provider").json()["available"] is False
    agents = f"/api/agents/{dataset}"
    analysis = f"/api/analysis/{dataset}"
    assert client.get(agents + "/status").json() == {"run": None, "stages": []}
    assert client.post(agents + "/investigate", json={"target_type": "transaction", "target": "1"}).status_code == 409
    assert client.post(analysis + "/run").status_code == 202

    stages = client.get(agents + "/status").json()["stages"]
    assert [row["code"] for row in stages] == [code for code, _ in STAGES]
    assert all(row["status"] == "completed" and row["result"] for row in stages)
    assert all(row["started_at_ms"] <= row["finished_at_ms"] for row in stages)
    assert stages[1]["result"]["isolation_forest_fitted"]
    assert stages[2]["result"]["findings"]["circular_flow"]
    assert stages[3]["result"]["findings"]["transaction_burst"]
    assert stages[4]["result"]["transactions_scored"] == 138
    assert stages[5]["result"]["source"] == "evidence_template"

    transactions = client.get(analysis + "/transactions", params={"flagged": True}).json()["items"]
    target = str(transactions[0]["id"])
    opened = client.post(agents + "/investigate", json={"target_type": "transaction", "target": target, "use_gemini": True})
    assert opened.status_code == 201, opened.text
    record = opened.json()
    assert record["report"]["source"] == "local_template"
    assert record["findings"]["focus"]["risk_score"] == transactions[0]["risk_score"]
    assert record["findings"]["evidence"]
    route = agents + "/cases/" + record["id"]
    answer = client.post(route + "/question", json={"question": "Why was this flagged?"}).json()
    assert answer["source"] == "case_evidence"
    assert set(answer["evidence_ids"]) <= {finding["id"] for finding in record["findings"]["evidence"]}
    assert str(transactions[0]["risk_score"]) + "/100" in answer["text"]
    assert client.patch(route, json={"status": "reviewed"}).json()["status"] == "reviewed"
    assert client.get(route).json()["status"] == "reviewed"

    account_id = client.get(analysis + "/accounts").json()["items"][0]["account_identifier"]
    account = client.post(agents + "/investigate", json={"target_type": "account", "target": account_id})
    assert account.status_code == 201, account.text
    assert account.json()["findings"]["connected_accounts"]

    with Session(client.app.state.engine) as session:
        session.add(User(
            name="Other investigator", email="other@moneytrace-demo.org", role="demo",
            created_at=int(time.time()), password_hash=password_hash.hash("Another-Test-Password"),
        ))
        session.commit()
    assert client.post("/api/auth/login", json=credentials(
        email="other@moneytrace-demo.org", password="Another-Test-Password",
    )).status_code == 200
    for path in (agents + "/status", agents + "/cases", route):
        assert client.get(path).status_code == 404
    assert client.post(route + "/question", json={"question": "Why was this flagged?"}).status_code == 404

    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    assert client.delete("/api/datasets/" + dataset).status_code == 204
    with Session(client.app.state.engine) as session:
        assert session.scalar(select(func.count()).select_from(InvestigationCase)) == 0
        assert session.scalar(select(func.count()).select_from(AgentExecution)) == 0


def test_failed_agent_skips_later_stages_and_run_can_be_retried(client, monkeypatch):
    dataset = open_dataset(client)
    path = f"/api/analysis/{dataset}"
    route = f"/api/agents/{dataset}/status"

    def fail(*args):
        raise RuntimeError("Synthetic failure fixture")

    with monkeypatch.context() as patch:
        patch.setattr(AnomalyDetectionAgent, "run", fail)
        assert client.post(path + "/run").status_code == 202
    failed = client.get(route).json()
    assert failed["run"]["status"] == "failed"
    assert [stage["status"] for stage in failed["stages"]] == [
        "completed", "failed", "skipped", "skipped", "skipped", "skipped",
    ]
    assert client.get(path + "/results").json() is None
    assert client.post(path + "/run").status_code == 202
    assert client.get(path + "/results").json()["run"]["status"] == "completed"


def test_provider_receives_only_allowed_signal_types_and_validates_evidence(monkeypatch):
    settings = Settings(gemini_api_key="test-only", gemini_model="test-model", gemini_allow_external=True)
    evidence = [{
        "id": "E01", "code": "circular_flow", "accounts": ["PRIVATE-ACCOUNT"],
        "transaction_ids": [320079], "explanation": "Synthetic evidence test",
    }]

    def response(evidence_id, action):
        def fake_post(url, *, headers, json, timeout):
            prompt = json["contents"][0]["parts"][0]["text"]
            assert "PRIVATE-ACCOUNT" not in prompt
            assert "320079" not in prompt
            assert "Synthetic evidence test" not in prompt
            assert "circular_flow" in prompt and "E01" in prompt
            assert "test-only" not in url and headers["x-goog-api-key"] == "test-only"
            payload = {"observations": [{"evidence_id": evidence_id, "action": action}]}
            return httpx.Response(200, request=httpx.Request("POST", url), json={
                "candidates": [{"content": {"parts": [{"text": json_codec.dumps(payload)}]}}],
            })
        return fake_post

    monkeypatch.setattr(httpx, "post", response("E01", "timing"))
    assert gemini_review(settings, evidence)[0]["evidence_id"] == "E01"
    monkeypatch.setattr(httpx, "post", response("E99", "timing"))
    assert gemini_review(settings, evidence) is None
    monkeypatch.setattr(httpx, "post", response("E01", "model_context"))
    assert gemini_review(settings, evidence) is None

    def timeout(*args, **kwargs):
        raise httpx.ConnectTimeout("Fixture")
    monkeypatch.setattr(httpx, "post", timeout)
    assert gemini_review(settings, evidence) is None


def test_gemini_guidance_requires_case_consent_and_persists_validated_response(client, monkeypatch):
    dataset = open_dataset(client)
    analysis = f"/api/analysis/{dataset}"
    agents = f"/api/agents/{dataset}"
    assert client.post(analysis + "/run").status_code == 202
    result = client.get(analysis + "/transactions", params={"flagged": True}).json()["items"][0]

    settings = client.app.state.settings
    settings.gemini_api_key = SecretStr("test-credential")
    settings.gemini_model = "gemini-3.8-flash"
    settings.gemini_allow_external = True
    calls = []

    def generate_review(url, *, headers, json, timeout):
        text = json["contents"][0]["parts"][0]["text"]
        evidence = json_codec.loads(text[text.index("["):])
        assert all(set(item) == {"evidence_id", "signal_type", "allowed_actions"} for item in evidence)
        choice = evidence[0]
        calls.append(choice["evidence_id"])
        reply = json_codec.dumps({"observations": [{
            "evidence_id": choice["evidence_id"], "action": choice["allowed_actions"][0],
        }]})
        return httpx.Response(
            200, request=httpx.Request("POST", url),
            json={"candidates": [{"content": {"parts": [{"text": reply}]}}]},
        )

    monkeypatch.setattr(httpx, "post", generate_review)
    target = {"target_type": "transaction", "target": str(result["id"])}
    local = client.post(agents + "/investigate", json=target)
    assert local.status_code == 201
    assert local.json()["report"]["source"] == "local_template"
    assert calls == []

    external = client.post(agents + "/investigate", json={**target, "use_gemini": True})
    assert external.status_code == 201
    saved = external.json()
    assert saved["report"]["source"] == "gemini"
    assert len(calls) == 1
    assert saved["report"]["interpretations"][0]["evidence_id"] == calls[0]
    assert client.get(agents + "/cases/" + saved["id"]).json()["report"] == saved["report"]
