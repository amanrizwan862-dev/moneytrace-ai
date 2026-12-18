from io import BytesIO
from pathlib import Path
import time

from openpyxl import Workbook
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.security import password_hash
from app.database.models import AuditLog, Dataset, Transaction, User
from test_auth import client, credentials


COLUMNS = ["Date", "Source Account", "Destination Account", "Transfer Amount", "Ref", "Currency", "is_laundering"]
CSV = (
    ",".join(COLUMNS) + "\n"
    "2026-01-01T08:00:00+05:00,001,002,12.345678,R1,USD,1\n"
    "2026-01-02,002,003,6.25,R2,EUR,0\n"
    "2026-01-03,001,003,14,R1,USD,0\n"
    "01/02/2026,001,003,-14,R4,USD,0\n"
    "2026-01-03,,003,14,R5,USD,yes\n"
).encode()
MAPPING = {
    "timestamp": "Date", "sender_account": "Source Account",
    "receiver_account": "Destination Account", "amount": "Transfer Amount",
    "transaction_id": "Ref", "currency": "Currency", "label": "is_laundering",
}


def upload(client, filename, data):
    return client.post("/api/datasets/upload", params={"filename": filename}, content=data)


def login(client):
    assert client.post("/api/auth/login", json=credentials()).status_code == 200


def test_csv_review_import_retry_selection_and_delete(client):
    assert upload(client, "data.csv", CSV).status_code == 401
    login(client)
    upload_response = upload(client, "data.csv", b"\xef\xbb\xbf" + CSV)
    assert upload_response.status_code == 201, upload_response.text
    dataset = upload_response.json()
    path = "/api/datasets/" + dataset["id"]
    raw = client.get(path + "/preview", params={"limit": 1, "offset": 1}).json()
    assert raw["record_count"] == 5
    assert raw["rows"] == [["2026-01-02", "002", "003", "6.25", "R2", "EUR", "0"]]
    assert raw["mapping"] == MAPPING
    assert client.post(path + "/select").status_code == 409
    invalid_mapping = {**MAPPING, "label": "Ref"}
    assert client.post(path + "/quality", json={"mapping": invalid_mapping}).status_code == 422
    options = {"mapping": MAPPING}
    reviewed = client.post(path + "/quality", json=options)
    assert reviewed.status_code == 200, reviewed.text
    quality = reviewed.json()
    assert (quality["total_rows"], quality["valid_rows"], quality["excluded_rows"]) == (5, 2, 3)
    assert {issue["row"] for issue in quality["issues"]} == {4, 5, 6}
    assert "Duplicate transaction ID" in quality["reasons"]
    assert "Invalid timestamp for the selected format" in quality["reasons"]
    assert client.post(path + "/import", json=options).status_code == 422

    options["exclude_invalid"] = True
    first = client.post(path + "/import", json=options)
    assert first.status_code == 200, first.text
    assert first.json()["record_count"] == 2
    assert client.post(path + "/import", json=options).json() == first.json()
    assert client.get(path + "/quality").json() == quality
    normalized = client.get(path + "/preview").json()
    assert normalized["rows"][0] == [
        2, "R1", "2026-01-01T03:00:00+00:00", "001", "002", "12.345678", "USD", None, True,
    ]
    assert client.post(path + "/select").status_code == 204
    assert client.get("/api/datasets").json()["selected_id"] == dataset["id"]
    with Session(client.app.state.engine) as session:
        assert session.get(Dataset, dataset["id"]).staged_rows is None
        assert session.scalar(select(func.count(Transaction.id))) == 2
    assert client.delete(path).status_code == 204
    assert client.get("/api/datasets").json() == {"items": [], "selected_id": None}
    with Session(client.app.state.engine) as session:
        assert session.scalar(select(func.count(Transaction.id))) == 0
        assert session.scalars(
            select(AuditLog.action).where(AuditLog.dataset_id == dataset["id"]).order_by(AuditLog.id)
        ).all() == ["upload_dataset", "import_dataset", "select_dataset", "delete_dataset"]


def test_excel_formats_and_explicit_date_mapping(client):
    login(client)
    workbook = Workbook()
    workbook.active.append(["Posting Day", "From", "To", "Amount"])
    workbook.active.append(["03/04/2026", "0004", "0005", 100.5])
    workbook.create_sheet("Ignored").append(["Extra sheet"])
    data = BytesIO()
    workbook.save(data)
    xls = Path(__file__).resolve().parent.joinpath("fixtures", "ledger.xls").read_bytes()
    for filename, content in (("ledger.xlsx", data.getvalue()), ("ledger.xls", xls)):
        response = upload(client, filename, content)
        assert response.status_code == 201, response.text
        path = "/api/datasets/" + response.json()["id"]
        preview = client.get(path + "/preview").json()
        assert preview["columns"] == ["Posting Day", "From", "To", "Amount"]
        assert preview["rows"][0][1:3] == ["0004", "0005"]
        options = {"mapping": {**preview["mapping"], "timestamp": "Posting Day"}, "date_format": "day_first"}
        imported = client.post(path + "/import", json=options)
        assert imported.status_code == 200, imported.text
        result = client.get(path + "/preview").json()["rows"][0]
        assert result[2:6] == ["2026-04-03T00:00:00+00:00", "0004", "0005", "100.5"]


def test_upload_limits_and_malformed_files(client):
    login(client)
    files = [
        ("file.txt", CSV),
        ("file.csv", b""),
        ("file.csv", b"date,from,to,amount\n2026-01-01,A,B,10,extra\n"),
        ("file.csv", b"date,same,Same,amount\n2026-01-01,A,B,10\n"),
        ("file.xlsx", CSV),
        ("file.xls", CSV),
    ]
    for filename, content in files:
        assert upload(client, filename, content).status_code == 422
    assert upload(client, "file.csv", b"a" * (8 * 1024 * 1024 + 1)).status_code == 413
    overflow_rows = b"date,from,to,amount\n" + b"2026-01-01,A,B,10\n" * 50_001
    assert upload(client, "file.csv", overflow_rows).status_code == 422
    assert client.get("/api/datasets").json()["items"] == []


def test_datasets_are_isolated_by_owner(client):
    login(client)
    dataset = upload(client, "private.csv", CSV).json()
    path = "/api/datasets/" + dataset["id"]
    with Session(client.app.state.engine) as session:
        session.add(User(
            name="Second investigator", email="second@moneytrace-demo.org",
            password_hash=password_hash.hash("Another-Demo-Password"),
            role="demo", created_at=int(time.time()),
        ))
        session.commit()
    second = credentials(email="second@moneytrace-demo.org", password="Another-Demo-Password")
    assert client.post("/api/auth/login", json=second).status_code == 200
    assert client.get("/api/datasets").json() == {"items": [], "selected_id": None}
    assert client.get(path).status_code == 404
    assert client.get(path + "/preview").status_code == 404
    assert client.post(path + "/quality", json={"mapping": MAPPING}).status_code == 404
    assert client.delete(path).status_code == 404
