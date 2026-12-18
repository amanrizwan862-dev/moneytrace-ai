"""Run MoneyTrace AI checks against a disposable local SQLite database."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def node_path() -> str:
    portable = sorted((ROOT / ".tools").glob("node-v24*-win-x64/node.exe"))
    if portable:
        return str(portable[-1])
    executable = shutil.which("node")
    if executable:
        return executable
    raise RuntimeError("Install Node.js 24 or use the project-local copy under .tools.")


def local_ports() -> tuple[int, int]:
    with socket.socket() as first, socket.socket() as second:
        first.bind(("127.0.0.1", 0))
        second.bind(("127.0.0.1", 0))
        return first.getsockname()[1], second.getsockname()[1]


def stop_process(process: subprocess.Popen):
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        process.terminate()
    process.wait(timeout=10)


def wait_for_proxy(url: str, processes: list[subprocess.Popen], logs: Path):
    for _ in range(30):
        if any(process.poll() is not None for process in processes):
            raise RuntimeError(f"A verification server exited. See logs in {logs}.")
        try:
            with urlopen(url + "/api/health", timeout=2) as response:
                if json.load(response).get("status") == "ok":
                    return
        except (URLError, TimeoutError):
            time.sleep(0.5)
    raise RuntimeError(f"The isolated frontend proxy did not become reachable. See logs in {logs}.")


def main():
    node = node_path()
    playwright = FRONTEND / "node_modules" / "@playwright" / "test" / "cli.js"
    if not playwright.exists():
        raise RuntimeError("Run npm ci in frontend before verification.")
    output = ROOT / "data" / "verification" / uuid4().hex
    output.mkdir(parents=True)
    api_port, ui_port = local_ports()
    env = {
        **os.environ,
        "MONEYTRACE_GEMINI_ALLOW_EXTERNAL": "false",
        "MONEYTRACE_DATABASE_URL": f"sqlite:///{(output / 'browser.sqlite3').as_posix()}",
        "MONEYTRACE_DEV_API_ORIGIN": f"http://127.0.0.1:{api_port}",
        "MONEYTRACE_TEST_URL": f"http://127.0.0.1:{ui_port}",
    }
    subprocess.run([sys.executable, "-m", "pytest", "--basetemp", str(output / "pytest")], cwd=BACKEND, env=env, check=True)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, check=True)
    subprocess.run([sys.executable, "-m", "app.seed"], cwd=BACKEND, env=env, check=True)
    for command in (
        [node, "node_modules/typescript/bin/tsc", "--noEmit"],
        [node, "node_modules/vite/bin/vite.js", "build"],
        [node, "node_modules/vitest/vitest.mjs", "run"],
    ):
        subprocess.run(command, cwd=FRONTEND, env=env, check=True)

    servers = (
        ("api", BACKEND, [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(api_port), "--no-access-log"]),
        ("ui", FRONTEND, [node, "node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", str(ui_port), "--strictPort"]),
    )
    processes = []
    try:
        for name, directory, command in servers:
            with (output / f"{name}.log").open("wb") as log:
                processes.append(subprocess.Popen(
                    command, cwd=directory, env=env, stdout=log, stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                ))
        wait_for_proxy(env["MONEYTRACE_TEST_URL"], processes, output)
        subprocess.run(
            [node, str(playwright), "test", "--workers=1", "--output", str(output / "edge")],
            cwd=FRONTEND, env=env, check=True,
        )
    finally:
        for process in reversed(processes):
            stop_process(process)
    print(f"Verification passed. Browser artifacts and logs are in {output}.", flush=True)


if __name__ == "__main__":
    main()
