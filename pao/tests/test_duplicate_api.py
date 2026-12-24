from pathlib import Path

from fastapi.testclient import TestClient

from pao.web.app import create_app


def test_duplicate_action_api_requires_explicit_confirmation(tmp_path: Path):
    app = create_app(data_dir=tmp_path / "data")
    client = TestClient(app)
    source = tmp_path / "SOURCE"
    output = tmp_path / "OUTPUT"
    (source / "a").mkdir(parents=True)
    (source / "b").mkdir()
    output.mkdir()
    (source / "a" / "one.txt").write_text("identical", encoding="utf-8")
    (source / "b" / "two.txt").write_text("identical", encoding="utf-8")
    # Persist a minimal, completed scan with two exact file references.
    import hashlib
    digest = hashlib.sha256(b"identical").hexdigest()
    data = {
        "scan_id": "scan_api", "status": "completed", "source": str(source), "output": str(output),
        "started_at": "2026-12-24T00:00:00+00:00", "finished_at": "2026-12-24T00:00:01+00:00",
        "total_files": 2, "total_size": 18, "counts": {"files": 2, "projects": 1, "versions": 0, "duplicates": 1, "unknown": 2},
        "files": [], "projects": [], "versions": [], "comparisons": [],
        "duplicates": [{"id": "dup-1", "kind": "exact", "sha256": digest, "files": [
            {"id": "f1", "name": "one.txt", "rel_path": "a/one.txt", "size": 9, "sha256": digest},
            {"id": "f2", "name": "two.txt", "rel_path": "b/two.txt", "size": 9, "sha256": digest},
        ]}],
        "errors": [], "warnings": [], "notes": [], "reports": {},
    }
    app.state.service.db.save_scan(data)
    refused = client.post("/api/duplicates/action", json={
        "scan_id": "scan_api", "group_id": "dup-1", "keep_file_id": "f1", "file_ids": ["f2"],
        "action": "move", "confirmed": False,
    })
    assert refused.status_code == 400
    assert (source / "b" / "two.txt").exists()
    success = client.post("/api/duplicates/action", json={
        "scan_id": "scan_api", "group_id": "dup-1", "keep_file_id": "f1", "file_ids": ["f2"],
        "action": "move", "confirmed": True,
    })
    assert success.status_code == 200
    assert success.json()["processed"] == 1
    assert not (source / "b" / "two.txt").exists()
    restore = client.post("/api/duplicates/restore", json={"scan_id": "scan_api", "file_id": "f2", "confirmed": True})
    assert restore.status_code == 200
    assert (source / "b" / "two.txt").read_text(encoding="utf-8") == "identical"
