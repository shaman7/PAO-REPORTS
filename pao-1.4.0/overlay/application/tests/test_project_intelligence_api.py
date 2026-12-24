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
    def __init__(self, data):
        self.db = FakeDB(data)


def _client(source: Path):
    data = {"scan_id": "scan-1", "source": str(source),
            "projects": [{"name": "Demo"}],
            "files": [{"project": "Demo", "rel_path": "old.zip", "sha256": "a" * 64}]}
    app = FastAPI()
    app.state.service = FakeService(data)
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
