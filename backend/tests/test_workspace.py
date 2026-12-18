import csv
import io
import time

from sqlalchemy.orm import Session

from app.core.security import password_hash
from app.database.models import User
from test_agents import open_dataset
from test_auth import client, credentials


def analyzed_dataset(client):
    dataset_id = open_dataset(client)
    assert client.post(f"/api/analysis/{dataset_id}/run").status_code == 202
    return dataset_id


def test_filters_graph_analytics_and_saved_thresholds(client):
    dataset = analyzed_dataset(client)
    path = f"/api/analysis/{dataset}"
    results = client.get(path + "/transactions", params={
        "account": "CYCLE-31", "query": "CYCLE", "transaction_type": "transfer",
        "from_date": "2026-02-10", "to_date": "2026-02-10", "sort": "amount",
        "min_amount": "776",
    })
    assert results.status_code == 200, results.text
    assert results.json()["total"] == 1
    row = results.json()["items"][0]
    assert row["amount"] == "785" and row["transaction_type"] == "transfer"
    assert client.get(path + f"/transactions/{row['id']}").json() == row
    assert client.get(path + "/transactions", params={"min_amount": 10, "max_amount": 1}).status_code == 422
    accounts = client.get(path + "/accounts", params={"query": "CYCLE-31"}).json()
    assert accounts["total"] == 1
    assert accounts["items"][0]["volumes"] == [{"currency": "USD", "incoming": "775", "outgoing": "785", "average": "780"}]

    graph = client.get(f"/api/network/{dataset}", params={"from_date": "2026-02-10", "to_date": "2026-02-10"})
    assert graph.status_code == 200, graph.text
    view = graph.json()
    node_ids = {node["id"] for node in view["nodes"]}
    transfers = {edge["id"]: edge for edge in view["edges"]}
    assert all(edge["sender"] in node_ids and edge["receiver"] in node_ids for edge in view["edges"])
    cycle = next(path for path in view["paths"] if path["code"] == "circular_flow")
    assert len(cycle["transaction_ids"]) == 3
    assert all(record in transfers for record in cycle["transaction_ids"])
    filtered = client.get(f"/api/network/{dataset}", params={"account": "CYCLE-31", "min_amount": "776"}).json()
    assert len(filtered["edges"]) == 1 and filtered["edges"][0]["sender"] == "CYCLE-31"

    dated = client.get(f"/api/analytics/{dataset}", params={"from_date": "2026-02-10", "to_date": "2026-02-10"})
    assert dated.status_code == 200, dated.text
    chart = dated.json()
    assert 0 < chart["count"] < 138
    assert list(point["period"] for point in chart["timeline"]) == ["2026-02-10"]
    assert sum(chart["risk"].values()) == chart["count"]
    assert chart["evaluation"]["labeled_holdout_rows"] > 0

    settings = client.get("/api/settings").json()
    assert settings["detection"]["medium_threshold"] == 30
    assert client.put("/api/settings/detection", json={"medium_threshold": 40, "high_threshold": 80}).status_code == 200
    assert client.get("/api/settings").json()["detection"]["high_threshold"] == 80
    assert client.get(path + "/results").json()["config"]["high_threshold"] == 70
    assert client.post(path + "/run").status_code == 202
    assert client.get(path + "/results").json()["config"]["high_threshold"] == 80


def test_reports_generate_both_formats_and_download_is_owner_scoped(client):
    dataset = analyzed_dataset(client)
    target = client.get(f"/api/analysis/{dataset}/transactions", params={"flagged": True, "limit": 1}).json()["items"][0]
    case = client.post(f"/api/agents/{dataset}/investigate", json={
        "target_type": "transaction", "target": str(target["id"]),
    }).json()
    report_ids = []
    for kind in ("transactions", "accounts", "network", "investigation", "quality", "evaluation"):
        for file_format in ("pdf", "csv"):
            result = client.post("/api/reports/generate", json={
                "dataset_id": dataset, "kind": kind, "format": file_format,
                "case_id": case["id"] if kind == "investigation" else None,
            })
            assert result.status_code == 201, result.text
            report_ids.append(result.json()["id"])
            response = client.get(f"/api/reports/{report_ids[-1]}/download")
            assert response.status_code == 200, response.text[:200]
            assert response.headers["cache-control"] == "no-store"
            assert f".{file_format}" in response.headers["content-disposition"]
            if file_format == "pdf":
                assert response.content.startswith(b"%PDF")
            else:
                rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
                assert rows[0][0] == "Report" and rows[1] == ["Dataset", "synthetic.csv"]
                assert any(row[0] == "Analysis run" for row in rows if row)
                if kind == "network":
                    assert any("circular_flow" in " ".join(row) for row in rows)
    assert len(client.get("/api/reports", params={"dataset_id": dataset}).json()) == 12
    with Session(client.app.state.engine) as session:
        session.add(User(
            name="Second report user", email="report-test@moneytrace-demo.org", role="demo",
            created_at=int(time.time()), password_hash=password_hash.hash("Report-Test-Password"),
        ))
        session.commit()
    assert client.post("/api/auth/login", json=credentials(
        email="report-test@moneytrace-demo.org", password="Report-Test-Password",
    )).status_code == 200
    assert client.get(f"/api/reports/{report_ids[0]}/download").status_code == 404
    assert client.get("/api/reports", params={"dataset_id": dataset}).status_code == 404
    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    assert client.delete("/api/datasets/" + dataset).status_code == 204
    assert client.get(f"/api/reports/{report_ids[0]}/download").status_code == 404


def test_csv_cells_do_not_execute_user_supplied_formulas():
    from app.services.reports import safe_csv_cell

    assert safe_csv_cell("  =SUM(1,2)") == "'  =SUM(1,2)"
    assert safe_csv_cell("138") == "138"


def test_country_risk_counts_mapped_endpoint_fields_without_double_counting(client):
    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    source = (
        "transaction_id,timestamp,sender_account,receiver_account,amount,from_country,to_country\n"
        "T1,2026-02-01T09:00:00Z,A,B,100,Canada, canada \n"
        "T2,2026-02-02T09:00:00Z,B,C,125,Canada,US\n"
        "T3,2026-02-03T09:00:00Z,C,D,175,,\n"
    )
    upload = client.post("/api/datasets/upload", params={"filename": "countries.csv"}, content=source.encode())
    assert upload.status_code == 201, upload.text
    dataset = upload.json()["id"]
    path = f"/api/datasets/{dataset}"
    preview = client.get(path + "/preview").json()
    mapping = preview["mapping"]
    assert mapping["sender_country"] == "from_country" and mapping["receiver_country"] == "to_country"
    options = {"mapping": mapping}
    assert client.post(path + "/quality", json=options).status_code == 200
    assert client.post(path + "/import", json=options).status_code == 200
    assert client.post(f"/api/analysis/{dataset}/run").status_code == 202
    report = client.get(f"/api/analytics/{dataset}").json()
    assert report["country_coverage"] == 2
    countries = {row["country"].casefold(): row["transfers"] for row in report["countries"]}
    assert countries == {"canada": 2, "us": 1}
