"""Vercel Python function for login-free synthetic analysis."""

from pathlib import Path
import sys
from urllib.parse import parse_qsl, urlencode


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.public_demo import app as demo_app


async def app(scope, receive, send):
    if scope["type"] == "http" and scope["path"] in {"/api/index", "/api/index.py"}:
        params = parse_qsl(scope["query_string"].decode("ascii"), keep_blank_values=True)
        path = next((value for key, value in params if key == "__demo_path"), "")
        scope = {
            **scope,
            "path": "/api/" + path.lstrip("/"),
            "raw_path": ("/api/" + path.lstrip("/")).encode("utf-8"),
            "query_string": urlencode([(key, value) for key, value in params if key != "__demo_path"]).encode(),
        }
    await demo_app(scope, receive, send)
