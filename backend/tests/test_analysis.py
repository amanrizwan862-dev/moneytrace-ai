from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.analysis.contracts import DetectionConfig, Transfer, evidence
from app.analysis.engine import account_risk_score, analyze, feature_and_evidence, fused_score
from app.analysis.review_priority import validate_priority
from app.database.models import AccountResult, AnalysisRun, TransactionResult
from test_auth import client, credentials


BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)
SAMPLE = Path(__file__).resolve().parents[2] / "demo" / "synthetic-detection-sample.csv"


def tx(index, minutes, sender="A", receiver="B", amount=100, currency="USD", label=None):
    return Transfer(
        index, index + 1, f"T{index}", BASE + timedelta(minutes=minutes),
        sender, receiver, amount * 1_000_000, str(amount), currency, label,
    )


def test_high_account_risk_requires_specific_evidence_linked_to_the_account():
    config = DetectionConfig()
    transfer = tx(1, 0)
    amount = evidence("unusual_amount", "rules", "amount", 1, (transfer,), "Amount")
    connectivity = evidence("high_connectivity", "graph", "connectivity", 1, (transfer,), "Context", ("A",))
    anomaly = evidence("isolation_forest", "ml", "anomaly", 1, (transfer,), "Anomaly", ("A",))
    score, _ = fused_score([amount, connectivity, anomaly], config)
    assert score >= config.high_threshold
    assert account_risk_score("A", score, [amount, connectivity, anomaly], config) == score
    assert account_risk_score("B", score, [amount, connectivity, anomaly], config) == config.high_threshold - 1
    assert account_risk_score("B", 48, [amount], config) == 48


def test_ai_priority_requires_supported_holdout_and_improvement_at_an_equal_budget():
    labels = [(index, 20 <= index < 40) for index in range(100)]
    hybrid = [90 if index < 20 else 60 if index < 40 else 0 for index in range(100)]
    forest = [1.0 if label else 0.0 for _, label in labels]
    result, priorities = validate_priority(labels, hybrid, forest)
    assert result["enabled"] and result["budget"] == 5
    assert result["baseline"]["true_positives"] == 0
    assert result["candidate"]["true_positives"] == 5
    assert priorities is not None and priorities[20] > priorities[0]

    same, priorities = validate_priority(labels, hybrid, hybrid)
    assert not same["enabled"] and priorities is None
    sparse, priorities = validate_priority(labels[:50], hybrid, forest)
    assert not sparse["enabled"] and "80%" in sparse["reason"] and priorities is None


def test_graph_temporal_cycles_rapid_flows_and_correlated_evidence():
    config = DetectionConfig()
    ordered = [tx(1, 0), tx(2, 8, "B", "C"), tx(3, 12, "C", "A")]
    _, evidence, graph = feature_and_evidence(ordered, config)
    assert graph.graph.number_of_edges() == 3
    assert graph.summary()["cyclic_components"] == 1
    assert {finding.code for finding in evidence[2]} == {"circular_flow", "rapid_movement"}
    assert evidence[2][0].transaction_ids == (1, 2, 3)
    score, components = fused_score(evidence[2], config)
    assert score == 65
    assert components == {"flow": 0.646}

    same_time = [tx(1, 0), tx(2, 0, "B", "C"), tx(3, 0, "C", "A")]
    _, findings, graph = feature_and_evidence(same_time, config)
    assert graph.summary()["cyclic_components"] == 1
    assert all(not row for row in findings)


def test_chronological_features_and_rule_signals():
    config = DetectionConfig()
    baseline = [tx(index, index * 1440) for index in range(1, 7)]
    repeated = [tx(7 + index, 10_000 + index * 4, amount=80) for index in range(3)]
    burst = [tx(10 + index, 11_000 + index, "FAST", f"N{index}", 22) for index in range(6)]
    unusual = tx(16, 12_000, amount=3000)
    transfers = [*baseline, *repeated, *burst, unusual]
    trimmed_features, _, _ = feature_and_evidence(baseline, config)
    features, findings, _ = feature_and_evidence(transfers, config)
    np.testing.assert_array_equal(features[:len(baseline)], trimmed_features)
    assert not any(findings[:len(baseline)])
    assert "possible_structuring" in {signal.code for signal in findings[8]}
    assert "transaction_burst" in {signal.code for signal in findings[14]}
    assert "unusual_amount" in {signal.code for signal in findings[15]}


def test_sparse_dataset_model_is_unavailable():
    summary, results, accounts = analyze([tx(1, 0)], DetectionConfig())
    assert summary["isolation_forest"] == {"available": False, "minimum_rows": 12}
    assert summary["graph"]["account_count"] == 2
    assert results[0]["anomaly_score"] is None and results[0]["risk_score"] == 0
    assert len(accounts) == 2
    assert not summary["evaluation"]["available"]


def test_measured_classification_and_deterministic_results():
    dataset = [tx(i + 1, i * 1440, amount=1200 if i % 3 == 0 else 80 + i % 12, label=i % 3 == 0) for i in range(60)]
    config = DetectionConfig(seed=77)
    first = analyze(dataset, config)
    second = analyze(dataset, config)
    assert first == second
    evaluation = first[0]["evaluation"]
    assert evaluation["available"]
    assert evaluation["training_rows"] == 42 and evaluation["labeled_holdout_rows"] == 18
    assert set(evaluation["methods"]) == {"rules", "isolation_forest", "graph", "hybrid", "random_forest"}
    assert first[0]["isolation_forest"]["available"]
    for metrics in evaluation["methods"].values():
        assert sum(sum(line) for line in metrics["confusion_matrix"]) == 18
        assert all(0 <= metrics[key] <= 1 for key in ("accuracy", "precision", "recall", "f1", "false_positive_rate", "false_negative_rate"))
    assert all(-1 <= result["anomaly_score"] <= 0 for result in first[1])


def import_sample(client):
    upload = client.post("/api/datasets/upload?filename=synthetic.csv", content=SAMPLE.read_bytes())
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["id"]
    path = "/api/datasets/" + dataset_id
    preview = client.get(path + "/preview").json()
    imported = client.post(path + "/import", json={"mapping": preview["mapping"]})
    assert imported.status_code == 200, imported.text
    return dataset_id, imported.json()["record_count"]


def test_analysis_results_are_real_persisted_owner_scoped_and_deleted(client):
    assert client.post("/api/analysis/unavailable/run").status_code == 401
    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    dataset_id, rows = import_sample(client)
    path = "/api/analysis/" + dataset_id
    assert client.get(path + "/results").json() is None
    invalid = client.post(path + "/run", json={"medium_threshold": 80, "high_threshold": 50})
    assert invalid.status_code == 422
    queued = client.post(path + "/run")
    assert queued.status_code == 202, queued.text
    assert queued.json()["status"] == "queued"
    assert client.get(path + "/status").json()["status"] == "completed"
    result = client.get(path + "/results").json()
    assert result["run"]["id"] == queued.json()["id"]
    assert result["summary"]["total_transactions"] == rows
    assert result["summary"]["pattern_counts"]["circular_flow"] >= 1
    assert result["summary"]["volumes"].keys() == {"EUR", "USD"}
    assert result["summary"]["evaluation"]["available"]
    transaction_page = client.get(path + "/transactions", params={"limit": 1, "flagged": True}).json()
    assert transaction_page["total"] == result["summary"]["method_counts"]["hybrid"] > 0
    assert transaction_page["items"][0]["evidence"]
    assert client.get(path + "/accounts", params={"limit": 1}).json()["total"] == result["summary"]["graph"]["account_count"]
    assert client.delete("/api/datasets/" + dataset_id).status_code == 204
    assert client.get(path + "/results").status_code == 404
    with Session(client.app.state.engine) as session:
        for model in (AnalysisRun, TransactionResult, AccountResult):
            assert session.scalar(select(func.count()).select_from(model)) == 0
