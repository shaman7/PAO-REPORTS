"""Тесты конвейера анализа: классификация, версии, дубликаты, HTML, изображения, отчёты."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from pao.core.pipeline import run_analysis
from pao.reports.generator import REPORT_FILES, generate_reports


@pytest.fixture(scope="module")
def analyzed(tmp_path_factory: pytest.TempPathFactory, fixture_source: Path) -> tuple[dict, Path]:
    out = tmp_path_factory.mktemp("pao_out")
    result = run_analysis(fixture_source, out, "scan_test")
    return result, out


def _file(result: dict, rel_path: str) -> dict:
    return next(f for f in result["files"] if f["rel_path"] == rel_path)


def test_overall_status_and_counts(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    assert result["status"] == "completed"
    assert result["total_files"] == 18
    assert result["total_size"] > 0
    assert result["counts"]["archives"] == 7
    assert result["counts"]["html"] == 1
    assert result["counts"]["images"] == 4
    assert result["counts"]["unknown"] >= 1
    assert result["finished_at"] >= result["started_at"]


def test_known_projects_classified(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    names = {p["name"] for p in result["projects"]}
    assert {"BMS", "SMART_MIRROR", "THERMOSTAT"} <= names
    bms_zip = _file(result, "BMS_v5.9.zip")
    assert bms_zip["project"] == "BMS"
    assert bms_zip["confidence"] >= 0.6
    assert bms_zip["needs_review"] is False
    assert "UNKNOWN" not in names


def test_unknown_files_go_to_unknown(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    for rel in ("notes_backup.zip", "empty.txt", "notes.txt", "old_project.rar"):
        record = _file(result, rel)
        assert record["project"] == "UNKNOWN", rel
        assert record["needs_review"] is True


def test_versions_found_and_history_built(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    bms = next(p for p in result["projects"] if p["name"] == "BMS")
    assert {"4.4.5", "5.9"} <= set(bms["version_names"])
    pairs = {(v["project"], v["version"]) for v in result["versions"]}
    assert ("BMS", "4.4.5") in pairs
    assert ("BMS", "5.9") in pairs
    assert ("THERMOSTAT", "1.2") in pairs
    # история не объявляет старшую версию «лучшей»
    assert all("best" not in str(v).lower() for v in result["versions"])


def test_archives_compared_without_calling_newest_best(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    comparison = next((c for c in result["comparisons"] if c.get("project") == "BMS"), None)
    assert comparison is not None
    text = json.dumps(comparison, ensure_ascii=False)
    assert "5.9" in text and "4.4.5" in text
    # сравнение честно указывает, что это не построчное сравнение кода
    assert any("CRC" in note or "построчн" in note or "код" in note.lower() for note in result["notes"])


def test_exact_duplicates_detected_and_kept(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    exact = [g for g in result["duplicates"] if g["kind"] == "exact"]
    assert len(exact) == 1
    members = {m["rel_path"] for m in exact[0]["files"]}
    assert members == {"notes.txt", "nested/deep/копия_notes.txt"}
    # дубликаты не удаляются и остаются в перечне файлов
    assert _file(result, "notes.txt")["size"] > 0
    assert _file(result, "nested/deep/копия_notes.txt")["size"] > 0


def test_similar_archive_versions_detected_as_similar_not_exact(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    similar = [g for g in result["duplicates"] if g["kind"] == "similar_archive"]
    assert len(similar) == 1
    members = {m["rel_path"] for m in similar[0]["files"]}
    assert members == {"BMS_v4.4.5.zip", "BMS_v5.9.zip"}
    assert similar[0]["kind"] != "exact_zip"


def test_html_analysis_and_linking(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    record = _file(result, "smart_mirror/index.html")
    html = record["html"]
    assert record["project"] == "SMART_MIRROR"
    assert html["standalone_app"] is True
    assert html["linked_project"] == "SMART_MIRROR"
    assert html["standalone_project"] is True
    assert html.get("title") == "Smart Mirror" or html.get("interface_name") == "Smart Mirror"
    assert html.get("has_css") is True and html.get("has_js") is True
    # CSS и JS рядом с HTML относятся к тому же проекту, а не считаются отдельными проектами
    assert _file(result, "smart_mirror/style.css")["project"] == "SMART_MIRROR"
    assert _file(result, "smart_mirror/app.js")["project"] == "SMART_MIRROR"


def test_image_categories_and_original_names(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    expected = {
        "images/bms_scheme_diagram.png": "схема",
        "images/photo_device_board.png": "фотография устройства",
        "images/screenshot_dashboard.png": "скриншот интерфейса",
        "images/logo_bms.png": "логотип",
    }
    for rel, category in expected.items():
        record = _file(result, rel)
        assert record["image"]["category"] == category, rel
        assert record["image"]["original_name"] == Path(rel).name
        assert record["name"] == Path(rel).name


def test_corrupt_and_unsupported_archives_reported(analyzed: tuple[dict, Path]) -> None:
    result, _ = analyzed
    corrupt = _file(result, "corrupt.zip")
    assert corrupt["project"] == "UNKNOWN"
    assert corrupt["needs_review"] is True
    assert corrupt["error"]
    stages = {(e["path"], e["stage"]) for e in result["errors"]}
    assert ("corrupt.zip", "archive") in stages
    rar = _file(result, "old_project.rar")
    assert rar["archive"].get("unsupported") is True
    assert ("old_project.rar", "archive") in stages


def test_zip_slip_archive_is_flagged_and_not_extracted(analyzed: tuple[dict, Path]) -> None:
    result, out = analyzed
    record = _file(result, "suspicious_paths.zip")
    archive = record["archive"]
    assert archive["zip_slip_risk"] is True
    assert "../../evil.txt" in archive["suspicious_paths"]
    assert record["needs_review"] is True
    assert any("Zip Slip" in w for w in result["warnings"])
    # ничего не распаковано ни рядом с OUTPUT, ни в родительских каталогах
    assert not any(p.name == "evil.txt" for p in out.parent.rglob("evil.txt"))
    assert not any(p.name == "evil.txt" for p in out.rglob("evil.txt"))


def test_reports_created_with_required_content(analyzed: tuple[dict, Path]) -> None:
    result, out = analyzed
    reports = generate_reports(result, out)
    assert set(reports) == set(REPORT_FILES)
    reports_dir = out / "REPORTS"
    for name in REPORT_FILES:
        assert (reports_dir / name).is_file(), name
    data = json.loads((reports_dir / "MASTER_REPORT.json").read_text(encoding="utf-8"))
    assert data["summary"]["total_files"] == 18
    assert {p["name"] for p in data["projects"]} >= {"BMS", "SMART_MIRROR", "THERMOSTAT"}
    assert data["unknown"]
    assert data["errors"]
    assert data["duplicates"]
    assert data["versions"]
    assert data["recommendations"]
    assert data["incoming"]["copied"] is False
    html = (reports_dir / "MASTER_REPORT.html").read_text(encoding="utf-8")
    assert "BMS" in html and "SMART_MIRROR" in html and "MASTER_REPORT" in html
    with (reports_dir / "FILE_INVENTORY.csv").open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    assert len(rows) == 19  # заголовок + 18 файлов
    assert len(rows[0]) >= 6
    sums = (reports_dir / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    assert len(sums) == 18
    for line in sums:
        digest, rel = line.split("  ", 1)
        assert len(digest) == 64
        assert _file(result, rel)["sha256"] == digest


def test_rescan_gives_same_results_without_changing_originals(source_copy: Path, tmp_path: Path) -> None:
    from pao.tests.conftest import snapshot_tree

    before = snapshot_tree(source_copy)
    out = tmp_path / "out"
    first = run_analysis(source_copy, out, "scan_1")
    second = run_analysis(source_copy, out, "scan_2")
    assert first["counts"] == second["counts"]
    assert [(f["rel_path"], f["sha256"], f["project"]) for f in first["files"]] == [
        (f["rel_path"], f["sha256"], f["project"]) for f in second["files"]
    ]
    assert snapshot_tree(source_copy) == before


def test_output_inside_source_is_rejected(source_copy: Path) -> None:
    from pao.core.config import PaoError
    from pao.core.config import validate_paths

    for output in (source_copy, source_copy / "out", source_copy.parent):
        with pytest.raises(PaoError):
            validate_paths(source_copy, output)
