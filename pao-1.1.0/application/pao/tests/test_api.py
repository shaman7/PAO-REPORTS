"""Тесты HTTP API (FastAPI TestClient): интерфейс, сканирование, отчёты, INCOMING."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pao.web.app import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(data_dir=tmp_path / "pao_data"))


def _wait(client: TestClient, timeout: float = 60.0) -> dict:
    deadline = time.time() + timeout
    done = {"completed", "failed", "cancelled", "cancelled_partial"}
    while time.time() < deadline:
        progress = client.get("/api/progress").json()
        job = progress.get("job") or {}
        if job.get("status") in done:
            return job
        if not progress.get("running") and progress.get("latest_scan"):
            latest = client.get("/api/scan/latest")
            if latest.status_code == 200 and latest.json().get("status") in done:
                return latest.json()
        time.sleep(0.1)
    raise AssertionError("Сканирование не завершилось вовремя")


def test_index_and_static_served(client: TestClient) -> None:
    index = client.get("/")
    assert index.status_code == 200
    assert "text/html" in index.headers["content-type"]
    assert "PAO" in index.text or "Project Archive Organizer" in index.text
    for asset in ("js/core.js", "js/views1.js", "js/views2.js", "js/actions.js", "styles.css"):
        response = client.get(f"/static/{asset}")
        assert response.status_code == 200, asset


def test_state_before_scan_is_clean(client: TestClient) -> None:
    assert client.get("/api/scan/latest").status_code == 400
    assert client.get("/api/reports").status_code == 400
    progress = client.get("/api/progress")
    assert progress.status_code == 200
    assert client.get("/api/settings").status_code == 200


def test_scan_validation_errors(client: TestClient, tmp_path: Path) -> None:
    assert client.post("/api/scan", json={"source": "", "output": ""}).status_code in {400, 422}
    assert client.post("/api/scan", json={"source": str(tmp_path / "nope"), "output": str(tmp_path / "out")}).status_code == 400
    src = tmp_path / "src"
    src.mkdir()
    assert client.post("/api/scan", json={"source": str(src), "output": str(src / "out")}).status_code == 400
    assert client.post("/api/scan", json={"source": str(src), "output": str(src)}).status_code == 400


def test_full_scan_flow_via_api(client: TestClient, source_copy: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    response = client.post("/api/scan", json={"source": str(source_copy), "output": str(out)})
    assert response.status_code == 200
    _wait(client)

    latest = client.get("/api/scan/latest")
    assert latest.status_code == 200
    data = latest.json()
    assert data["status"] == "completed"
    assert data["total_files"] == 18
    assert data["counts"]["projects"] >= 3

    files = client.get("/api/files").json()
    assert len(files["files"]) == 18
    assert client.get("/api/files?project=BMS").json()["files"]
    assert client.get("/api/projects").json()["projects"]
    versions = client.get("/api/versions").json()
    assert versions["versions"]
    assert client.get("/api/duplicates").json()["duplicates"]
    reports = client.get("/api/reports").json()
    assert "MASTER_REPORT.html" in reports["reports"]
    html = client.get("/api/reports/file/MASTER_REPORT.html")
    assert html.status_code == 200 and "BMS" in html.text
    assert client.get("/api/reports/file/..%2F..%2Fpao.db").status_code in {400, 404}
    assert client.get("/api/reports/file/pao.db").status_code in {400, 403}
    github = client.get("/api/github/plan").json()
    assert github["mode"] == "plan_only" and github["github_write_allowed"] is False


def test_override_via_api(client: TestClient, source_copy: Path, tmp_path: Path) -> None:
    client.post("/api/scan", json={"source": str(source_copy), "output": str(tmp_path / "out")})
    _wait(client)
    data = client.get("/api/scan/latest").json()
    record = next(f for f in data["files"] if f["project"] == "UNKNOWN")
    bad = client.post(f"/api/files/{record['id']}/override", json={"scan_id": data["scan_id"], "project": "../evil"})
    assert bad.status_code == 400
    good = client.post(f"/api/files/{record['id']}/override", json={"scan_id": data["scan_id"], "project": "BMS", "note": "api"})
    assert good.status_code == 200
    assert good.json()["file"]["project"] == "BMS"


def test_incoming_requires_confirmed_flag_over_api(client: TestClient, source_copy: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    client.post("/api/scan", json={"source": str(source_copy), "output": str(out)})
    _wait(client)
    data = client.get("/api/scan/latest").json()
    plan = client.get("/api/incoming/plan").json()
    assert plan["created"] is False
    assert not (out / "INCOMING").exists()

    refused = client.post("/api/incoming", json={"scan_id": data["scan_id"]})
    assert refused.status_code == 400
    refused2 = client.post("/api/incoming", json={"scan_id": data["scan_id"], "confirmed": "yes"})
    assert refused2.status_code == 400
    assert not (out / "INCOMING").exists()

    created = client.post("/api/incoming", json={"scan_id": data["scan_id"], "confirmed": True})
    assert created.status_code == 200
    assert created.json()["total_copied"] == 18
    assert (out / "INCOMING").is_dir()


def test_history_clear_requires_confirmation(client: TestClient, source_copy: Path, tmp_path: Path) -> None:
    client.post("/api/scan", json={"source": str(source_copy), "output": str(tmp_path / "out")})
    _wait(client)
    assert client.post("/api/history/clear", json={}).status_code == 400
    assert client.post("/api/history/clear", json={"confirmed": True}).status_code == 200
    assert client.get("/api/scan/latest").status_code == 400


def test_settings_roundtrip(client: TestClient) -> None:
    settings = client.get("/api/settings").json()
    assert "BMS" in settings.get("known_projects", [])
    updated = client.put("/api/settings", json={"default_output": "/tmp/pao"})
    assert updated.json().get("default_output") == "/tmp/pao"
    assert client.get("/api/settings").json().get("default_output") == "/tmp/pao"
