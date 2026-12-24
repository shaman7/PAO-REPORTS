"""Cross-platform startup smoke test for the packaged PAO application.

Run from any directory with:
    python tests/runtime_smoke.py
"""
from __future__ import annotations

import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]


def main() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    with tempfile.TemporaryDirectory(prefix="pao-runtime-smoke-") as data_dir:
        command = [
            sys.executable, "-m", "pao.main",
            "--host", "127.0.0.1",
            "--port", str(port),
            "--no-browser",
            "--data-dir", data_dir,
        ]
        process = subprocess.Popen(
            command,
            cwd=APP_DIR,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        base_url = f"http://127.0.0.1:{port}"
        try:
            health = None
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen(base_url + "/api/health", timeout=1) as response:
                        if response.status == 200:
                            health = json.loads(response.read().decode("utf-8"))
                            break
                except (OSError, urllib.error.URLError, TimeoutError):
                    time.sleep(0.25)

            if process.poll() is not None or health is None:
                output = ""
                if process.stdout:
                    output = process.stdout.read()
                raise RuntimeError(
                    "PAO server did not become healthy. "
                    f"exit={process.poll()} output={output[-4000:]}"
                )

            if health.get("status") != "ok" or health.get("version") != "1.2.0-dev":
                raise RuntimeError(f"Unexpected health payload: {health!r}")

            for endpoint in ("/", "/api/state", "/api/progress"):
                with urllib.request.urlopen(base_url + endpoint, timeout=5) as response:
                    if response.status != 200:
                        raise RuntimeError(f"{endpoint} returned HTTP {response.status}")
                    response.read()

            print("PAO runtime smoke test: OK")
            print(f"Health: {health}")
            print("Endpoints: /, /api/health, /api/state, /api/progress — HTTP 200")
            return 0
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
