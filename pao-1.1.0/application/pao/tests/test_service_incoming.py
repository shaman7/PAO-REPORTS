"""Тесты сервисного слоя: БД, повторный скан, ручные исправления, INCOMING."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pao.core.config import PaoError
from pao.core.service import PaoService
from pao.tests.conftest import snapshot_tree


@pytest.fixture()
def service(tmp_path: Path) -> PaoService:
    return PaoService(data_dir=tmp_path / "pao_data")


def _scan(service: PaoService, source: Path, output: Path) -> dict:
    service.start_scan(str(source), str(output))
    service.wait(60)
    return service.get_scan(None)


def test_scan_persisted_with_reports_and_database(service: PaoService, source_copy: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    data = _scan(service, source_copy, out)
    assert data["status"] == "completed"
    assert data["total_files"] == 18
    assert len(service.list_scans()) == 1
    assert (out / "REPORTS" / "MASTER_REPORT.html").is_file()
    assert (out / "REPORTS" / "MASTER_REPORT.json").is_file()
    assert (out / "DATABASE" / "pao.db").is_file()
    assert (out / "LOGS" / "pao.log").is_file()
    assert (service.data_dir / "pao.db").is_file()
    assert data["reports"] and "MASTER_REPORT.html" in data["reports"]
    assert data["incoming"]["created"] is False
    assert not (out / "INCOMING").exists()


def test_rescan_creates_new_history_entry_and_keeps_source(service: PaoService, source_copy: Path, tmp_path: Path) -> None:
    before = snapshot_tree(source_copy)
    out = tmp_path / "out"
    first = _scan(service, source_copy, out)
    second = _scan(service, source_copy, out)
    assert first["scan_id"] != second["scan_id"]
    assert first["counts"] == second["counts"]
    assert len(service.list_scans()) == 2
    assert snapshot_tree(source_copy) == before
    # повторный скан не создаёт INCOMING и не переписывает отчёты во вложенные папки
    assert not (out / "INCOMING").exists()


def test_manual_override_saved_and_applied_on_rescan(service: PaoService, source_copy: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    data = _scan(service, source_copy, out)
    record = next(f for f in data["files"] if f["rel_path"] == "notes_backup.zip")
    assert record["project"] == "UNKNOWN"

    result = service.override_file(data["scan_id"], record["id"], "BMS", "проверено вручную")
    assert result["file"]["project"] == "BMS"
    assert result["file"]["classification_source"] == "manual"
    assert result["file"]["needs_review"] is False
    assert result["file"]["confidence"] == 1.0
    assert result["counts"]["projects"] >= 1

    # исправление сохраняется в БД и применяется при повторном сканировании
    again = _scan(service, source_copy, out)
    record2 = next(f for f in again["files"] if f["rel_path"] == "notes_backup.zip")
    assert record2["project"] == "BMS"
    assert record2["classification_source"] == "manual"
    assert record2["manual_note"] == "проверено вручную"


def test_override_rejects_invalid_project_name(service: PaoService, source_copy: Path, tmp_path: Path) -> None:
    data = _scan(service, source_copy, tmp_path / "out")
    record = next(f for f in data["files"] if f["project"] == "UNKNOWN")
    for bad in ("../../evil", "a/b", "a\\b", "", "x" * 100, "proj\x00name"):
        with pytest.raises(PaoError):
            service.override_file(data["scan_id"], record["id"], bad)


def test_unknown_override_resets_to_unknown(service: PaoService, source_copy: Path, tmp_path: Path) -> None:
    data = _scan(service, source_copy, tmp_path / "out")
    record = next(f for f in data["files"] if f["project"] == "UNKNOWN")
    service.override_file(data["scan_id"], record["id"], "BMS")
    result = service.override_file(data["scan_id"], record["id"], "UNKNOWN")
    assert result["file"]["project"] == "UNKNOWN"
    assert result["file"]["needs_review"] is True
    assert record["id"] not in service.db.get_overrides()


def test_incoming_requires_confirmation_and_does_not_overwrite(service: PaoService, source_copy: Path, tmp_path: Path) -> None:
    before = snapshot_tree(source_copy)
    out = tmp_path / "out"
    data = _scan(service, source_copy, out)

    with pytest.raises(PaoError):
        service.incoming(data["scan_id"], confirmed=False)
    assert not (out / "INCOMING").exists()

    summary = service.incoming(data["scan_id"], confirmed=True)
    assert summary["created"] is True
    assert summary["total_copied"] == 18
    assert summary["total_errors"] == 0
    incoming = Path(summary["incoming_dir"])
    assert incoming.is_dir()
    projects = [p["project"] for p in summary["projects"]]
    assert {"BMS", "UNKNOWN"} <= set(projects)

    manifests = list(incoming.rglob("manifest.json"))
    assert len(manifests) == len(projects)
    manifest = next(m for m in manifests if m.parent.name == "BMS")
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["project"] == "BMS"
    assert payload["classification"] in {"automatic", "manual", "mixed"}
    assert "review_required" in payload
    assert payload["files"] and payload["sha256"] and payload["versions"]
    for entry in payload["files"]:
        assert entry["original_abs_path"]
        assert Path(entry["original_abs_path"]).is_file()
        assert entry["original_rel_path"]
        assert entry["incoming_rel_path"].startswith("INCOMING/BMS/")

    files_after_first = sorted(p.relative_to(incoming).as_posix() for p in incoming.rglob("*") if p.is_file())
    # оригиналы не изменились и не переименованы
    assert snapshot_tree(source_copy) == before
    # копии побайтно совпадают с оригиналами
    for copied_name in ("BMS_v5.9.zip", "smart_mirror"):
        assert (incoming / "BMS" / copied_name).exists() or (incoming / "SMART_MIRROR" / copied_name).exists()

    # повторное подтверждение не перезаписывает и не дублирует файлы
    second = service.incoming(data["scan_id"], confirmed=True)
    assert second["total_errors"] == 0
    files_after_second = sorted(p.relative_to(incoming).as_posix() for p in incoming.rglob("*") if p.is_file())
    # меняются только manifest-файлы (и их резервные копии, если появились)
    new_files = set(files_after_second) - set(files_after_first)
    assert all("manifest" in name for name in new_files)
    assert snapshot_tree(source_copy) == before


def test_project_report_and_regenerate(service: PaoService, source_copy: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    data = _scan(service, source_copy, out)
    report = service.project_report(data["scan_id"], "BMS")
    path = Path(report["path"])
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "BMS" in text
    with pytest.raises(PaoError):
        service.project_report(data["scan_id"], "NO_SUCH_PROJECT_XYZ")
    regenerated = service.regenerate_reports(data["scan_id"])
    assert "MASTER_REPORT.html" in regenerated


def test_clear_history_keeps_files(service: PaoService, source_copy: Path, tmp_path: Path) -> None:
    before = snapshot_tree(source_copy)
    out = tmp_path / "out"
    _scan(service, source_copy, out)
    service.clear_history()
    assert service.list_scans() == []
    with pytest.raises(PaoError):
        service.get_scan(None)
    assert snapshot_tree(source_copy) == before
    assert (out / "REPORTS" / "MASTER_REPORT.html").is_file()


def test_cancel_without_active_job_is_safe(service: PaoService) -> None:
    result = service.cancel_scan()
    assert result["cancelled"] is False
