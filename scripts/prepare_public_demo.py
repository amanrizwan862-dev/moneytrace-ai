"""Generate a clean synthetic snapshot for the public deployment."""

import secrets
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings
from app.core.security import password_hash
from app.database.models import Base, User
from app.main import create_app
from app.public_demo import GUEST_EMAIL, SNAPSHOT


def verify(response, expected):
    if response.status_code != expected:
        raise RuntimeError(f"Synthetic demo request failed ({response.status_code}): {response.text}")
    return response.json() if expected != 204 else None


def main():
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    # Use an empty database. Never copy the developer database or load its environment.
    with tempfile.TemporaryDirectory(dir=SNAPSHOT.parent) as directory:
        source = Path(directory) / "public-demo.sqlite3"
        settings = Settings(
            _env_file=None, database_url="sqlite:///" + source.as_posix(),
            gemini_api_key=None, gemini_model="", gemini_allow_external=False, cookie_secure=False,
        )
        app = create_app(settings)
        secret = secrets.token_urlsafe(32)
        with TestClient(app) as client:
            Base.metadata.create_all(app.state.engine)
            with Session(app.state.engine) as session:
                session.add(User(
                    name="Demo Investigator", email=GUEST_EMAIL, role="demo",
                    created_at=int(time.time()), password_hash=password_hash.hash(secret),
                ))
                session.commit()
            verify(client.post("/api/auth/login", json={"email": GUEST_EMAIL, "password": secret}), 200)
            dataset = verify(client.post("/api/datasets/demo"), 200)
            dataset_id = dataset["id"]
            verify(client.post(f"/api/analysis/{dataset_id}/run"), 202)

            tx = verify(client.get(f"/api/analysis/{dataset_id}/transactions",
                                   params={"flagged": True, "limit": 1}), 200)["items"][0]
            case = verify(client.post(f"/api/agents/{dataset_id}/investigate", json={
                "target_type": "transaction", "target": str(tx["id"]), "use_gemini": False,
            }), 201)
            for kind in ("transactions", "accounts", "network", "investigation", "evaluation"):
                for output_format in ("pdf", "csv"):
                    verify(client.post("/api/reports/generate", json={
                        "dataset_id": dataset_id, "kind": kind, "format": output_format,
                        **({"case_id": case["id"]} if kind == "investigation" else {}),
                    }), 201)
            verify(client.post("/api/auth/logout"), 204)
        source.replace(SNAPSHOT)
        print(f"Generated public demo from {dataset['record_count']} bundled synthetic transfers and saved analysis.")


if __name__ == "__main__":
    main()
