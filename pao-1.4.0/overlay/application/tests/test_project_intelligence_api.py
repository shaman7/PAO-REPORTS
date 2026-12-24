from __future__ import annotations

import zipfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from pao.project_intelligence.api import router


class FakeDB:
    def __init__(self, data):
        self.data = data

    def load_scan(self, scan_id=None):
        return self.data


class FakeService:
    def __init__(self, data, data_dir):
        self.db = FakeDB(data)
        self.data_dir = data_dir


def _client(source: Path):
    data = {"scan_id": "scan-1", "source": str(source),
            "projects": [{"name": "Demo"}],
            "files": [{"project": "Demo", "rel_path": "old.zip", "sha256": "a" * 64}]}
    app = FastAPI()
    app.state.service = FakeService(data, source.parent / "pao_data")
    app.include_router(router)
    return TestClient(app)


def test_projects_endpoint_returns_source_scoped_ids(tmp_path: Path):
    client = _client(tmp_path)
    response = client.get("/api/intelligence/projects")
    assert response.status_code == 200
    body = response.json()
    assert body["source_id"].startswith("src_")
    assert body["projects"][0]["identity"]["project_id"].startswith("prj_")


def test_compare_endpoint_compares_zip_without_extraction(tmp_path: Path):
    old = tmp_path / "old.zip"
    new = tmp_path / "new.zip"
    with zipfile.ZipFile(old, "w") as z:
        z.writestr("main.py", "def old():\n    return 1\n")
        z.writestr("removed.txt", "old")
    with zipfile.ZipFile(new, "w") as z:
        z.writestr("main.py", "def new():\n    return 2\n")
        z.writestr("added.txt", "new")
    client = _client(tmp_path)
    response = client.post("/api/intelligence/compare", json={
        "old_path": "old.zip", "new_path": "new.zip"
    })
    assert response.status_code == 200
    body = response.json()
    assert body["diff"]["counts"]["added"] == 1
    assert body["diff"]["counts"]["removed"] == 1
    assert body["diff"]["counts"]["changed"] == 1
    assert body["evolution"]["summary"]["changed_files"] == 1


def test_compare_rejects_path_traversal(tmp_path: Path):
    client = _client(tmp_path)
    response = client.post("/api/intelligence/compare", json={
        "old_path": "../outside.zip", "new_path": "inside.zip"
    })
    assert response.status_code == 400


def test_compare_rejects_non_zip(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (tmp_path / "b.txt").write_text("b", encoding="utf-8")
    client = _client(tmp_path)
    response = client.post("/api/intelligence/compare", json={
        "old_path": "a.txt", "new_path": "b.txt"
    })
    assert response.status_code == 400


def test_project_decisions_are_source_scoped_and_listed(tmp_path: Path):
    client = _client(tmp_path)
    projects = client.get("/api/intelligence/projects").json()
    project = projects["projects"][0]
    response = client.put("/api/intelligence/decision", json={
        "scope": "project", "identity_id": project["project_id"],
        "project_name": "Demo", "label": "Demo", "excluded": True, "reason": "не входит в рабочий набор"
    })
    assert response.status_code == 200
    assert response.json()["excluded"] == 1
    excluded = client.get("/api/intelligence/excluded").json()
    assert len(excluded["items"]) == 1
    assert excluded["items"][0]["label"] == "Demo"
    refreshed = client.get("/api/intelligence/projects").json()
    assert refreshed["projects"][0]["excluded"] is True


def test_decision_rejects_identity_from_another_source(tmp_path: Path):
    client = _client(tmp_path)
    response = client.put("/api/intelligence/decision", json={
        "scope": "project", "identity_id": "prj_wrong",
        "project_name": "Demo", "excluded": True
    })
    assert response.status_code == 400


def test_file_exclusion_is_scoped_and_can_be_restored(tmp_path: Path):
    client = _client(tmp_path)
    project = client.get("/api/intelligence/projects").json()["projects"][0]
    file_item = project["files"][0]
    payload = {
        "scope": "file", "identity_id": file_item["file_id"],
        "project_name": "Demo", "item_path": "old.zip", "label": "old.zip",
        "excluded": True
    }
    response = client.put("/api/intelligence/decision", json=payload)
    assert response.status_code == 200
    assert client.get("/api/intelligence/excluded").json()["items"][0]["scope"] == "file"
    payload["excluded"] = False
    response = client.put("/api/intelligence/decision", json=payload)
    assert response.status_code == 200
    assert client.get("/api/intelligence/excluded").json()["items"] == []
