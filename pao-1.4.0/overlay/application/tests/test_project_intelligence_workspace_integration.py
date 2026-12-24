from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from pao.project_intelligence.decisions import connect, set_decision
from pao.project_intelligence.identity import identity_record
from pao.web.workspace import filter_scan_for_incoming, incoming_with_exclusions, router


class FakeDB:
    def __init__(self, data):
        self.data = data

    def load_scan(self, scan_id=None):
        return self.data

    def save_scan(self, data):
        self.data = data


class FakeService:
    def __init__(self, data, data_dir):
        self.data = data
        self.data_dir = data_dir
        self.db = FakeDB(data)

    def get_scan(self, scan_id=None):
        return self.data

    def regenerate_reports(self, scan_id=None):
        return {}

    def _snapshot_database(self, output):
        return None

    def _log(self, message, output):
        return None


def _make_data(source: Path, output: Path, *, project="Demo", rel="config.json"):
    source.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    target = source / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("original payload", encoding="utf-8")
    import hashlib
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    return {
        "scan_id": "scan-1",
        "source": str(source),
        "output": str(output),
        "projects": [{"name": project}],
        "files": [{"project": project, "rel_path": rel, "name": target.name,
                   "size": target.stat().st_size, "sha256": digest, "kind": "text"}],
        "counts": {"files": 1, "projects": 1},
    }


def _request(data_dir: Path, data):
    service = FakeService(data, data_dir)
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(service=service))), service


def _exclude_file(data_dir: Path, data, *, project="Demo", rel="config.json"):
    identity = identity_record(data["source"], project, rel, data["files"][0]["sha256"])
    conn = connect(data_dir)
    try:
        set_decision(conn, scope="file", identity_id=identity["file_id"],
                     source_id=identity["source_id"], project_name=project,
                     item_path=rel, label=rel, excluded=True, reason="test")
    finally:
        conn.close()


def _exclude_project(data_dir: Path, data, *, project="Demo"):
    identity = identity_record(data["source"], project, ".")
    conn = connect(data_dir)
    try:
        set_decision(conn, scope="project", identity_id=identity["project_id"],
                     source_id=identity["source_id"], project_name=project,
                     item_path="", label=project, excluded=True, reason="test")
    finally:
        conn.close()


def test_file_exclusion_for_same_project_and_path_isolated_by_source(tmp_path: Path):
    data_dir = tmp_path / "pao_data"
    data_a = _make_data(tmp_path / "source-a", tmp_path / "out-a")
    data_b = _make_data(tmp_path / "source-b", tmp_path / "out-b")
    _exclude_file(data_dir, data_a)

    request_a, _ = _request(data_dir, data_a)
    request_b, _ = _request(data_dir, data_b)
    assert filter_scan_for_incoming(request_a, data_a)["files"] == []
    assert len(filter_scan_for_incoming(request_b, data_b)["files"]) == 1


def test_project_exclusion_isolated_by_source(tmp_path: Path):
    data_dir = tmp_path / "pao_data"
    data_a = _make_data(tmp_path / "source-a", tmp_path / "out-a")
    data_b = _make_data(tmp_path / "source-b", tmp_path / "out-b")
    _exclude_project(data_dir, data_a)

    request_a, _ = _request(data_dir, data_a)
    request_b, _ = _request(data_dir, data_b)
    assert filter_scan_for_incoming(request_a, data_a)["files"] == []
    assert len(filter_scan_for_incoming(request_b, data_b)["files"]) == 1


def test_legacy_exclusion_is_not_applied_and_ready_status_survives(tmp_path: Path):
    source = tmp_path / "source"
    data = _make_data(source, tmp_path / "output")
    request, service = _request(tmp_path / "pao_data", data)
    app = FastAPI()
    app.state.service = service
    app.include_router(router)
    client = TestClient(app)

    from pao.web.workspace import _connect, _set_decision, _db
    legacy = _connect(_db(request))
    try:
        _set_decision(legacy, "file", "config.json", True, "excluded", "old source-less rule")
        legacy.commit()
    finally:
        legacy.close()

    state = client.get("/api/workspace?scan_id=scan-1").json()
    assert state["files"][0]["excluded"] is False
    assert state["files"][0]["status"] == "review"
    assert state["legacy_decisions_pending_review"] == 1

    ready = client.put("/api/workspace/decision", json={
        "scan_id": "scan-1", "scope": "file", "key": "config.json",
        "project_name": "Demo", "status": "ready", "excluded": False,
    })
    assert ready.status_code == 200
    excluded = client.put("/api/workspace/decision", json={
        "scan_id": "scan-1", "scope": "file", "key": "config.json",
        "project_name": "Demo", "status": "excluded", "excluded": True,
        "reason": "manual exclusion",
    })
    assert excluded.status_code == 200
    state = client.get("/api/workspace?scan_id=scan-1").json()
    assert state["files"][0]["excluded"] is True
    assert state["files"][0]["status"] == "excluded"

    restored = client.put("/api/workspace/decision", json={
        "scan_id": "scan-1", "scope": "file", "key": "config.json",
        "project_name": "Demo", "status": "ready", "excluded": False,
    })
    assert restored.status_code == 200
    state = client.get("/api/workspace?scan_id=scan-1").json()
    assert state["files"][0]["excluded"] is False
    assert state["files"][0]["status"] == "ready"


def test_incoming_requires_confirmation_and_copies_only_non_excluded_files(tmp_path: Path):
    source = tmp_path / "source"
    output = tmp_path / "output"
    data = _make_data(source, output, rel="keep.txt")
    excluded_path = source / "skip.txt"
    excluded_path.write_text("must stay untouched", encoding="utf-8")
    import hashlib
    data["files"].append({
        "project": "Demo", "rel_path": "skip.txt", "name": "skip.txt",
        "size": excluded_path.stat().st_size,
        "sha256": hashlib.sha256(excluded_path.read_bytes()).hexdigest(), "kind": "text",
    })
    request, service = _request(tmp_path / "pao_data", data)
    identity = identity_record(str(source), "Demo", "skip.txt", data["files"][1]["sha256"])
    conn = connect(service.data_dir)
    try:
        set_decision(conn, scope="file", identity_id=identity["file_id"],
                     source_id=identity["source_id"], project_name="Demo",
                     item_path="skip.txt", label="skip.txt", excluded=True, reason="skip")
    finally:
        conn.close()

    with pytest.raises(HTTPException) as exc:
        incoming_with_exclusions(service, request, "scan-1", False)
    assert exc.value.status_code == 400

    summary = incoming_with_exclusions(service, request, "scan-1", True)
    copied = list((output / "INCOMING").rglob("*.txt"))
    assert len(copied) == 1
    assert copied[0].read_text(encoding="utf-8") == "original payload"
    assert (source / "keep.txt").read_text(encoding="utf-8") == "original payload"
    assert (source / "skip.txt").read_text(encoding="utf-8") == "must stay untouched"
    assert summary


def test_ready_status_is_also_scoped_by_source(tmp_path: Path):
    data_dir = tmp_path / "pao_data"
    data_a = _make_data(tmp_path / "source-a", tmp_path / "out-a")
    data_b = _make_data(tmp_path / "source-b", tmp_path / "out-b")
    request_a, service_a = _request(data_dir, data_a)
    request_b, service_b = _request(data_dir, data_b)
    app_a = FastAPI()
    app_a.state.service = service_a
    app_a.include_router(router)
    app_b = FastAPI()
    app_b.state.service = service_b
    app_b.include_router(router)

    response = TestClient(app_a).put("/api/workspace/decision", json={
        "scan_id": "scan-1", "scope": "file", "key": "config.json",
        "project_name": "Demo", "status": "ready", "excluded": False,
    })
    assert response.status_code == 200
    state_a = TestClient(app_a).get("/api/workspace?scan_id=scan-1").json()
    state_b = TestClient(app_b).get("/api/workspace?scan_id=scan-1").json()
    assert state_a["files"][0]["status"] == "ready"
    assert state_b["files"][0]["status"] == "review"
