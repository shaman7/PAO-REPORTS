"""Конвейер анализа: ZIP → HTML → изображения → тексты → классификация → версии и дубликаты."""

from __future__ import annotations

import json
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from pao.archive_analyzer.analyzer import analyze_archive
from pao.classifier.engine import ProjectClassifier
from pao.classifier.rules import RULE_BY_NAME
from pao.core.config import LIMITS, ScanCancelled, ensure_output_dirs, validate_paths
from pao.core.models import ScanResult
from pao.core.utils import now_iso
from pao.duplicate_detector.detector import DuplicateDetector, remove_duplicate_groups
from pao.html_analyzer.analyzer import analyze_html
from pao.image_analyzer.analyzer import analyze_image
from pao.scanner.kinds import TEXT_EXTS, UNSUPPORTED_ARCHIVE_EXTS
from pao.scanner.scanner import FolderScanner
from pao.version_analyzer.analyzer import (
    compare_archives, dedupe_versions, extract_versions, version_sort_key,
)

ProgressCallback = Callable[[dict[str, Any]], None]


def _read_text_limited(path: Path, limit: int) -> str:
    try:
        with path.open("rb") as fh:
            raw = fh.read(limit + 1)
        return raw[:limit].decode("utf-8-sig", errors="replace")
    except OSError:
        return ""


def _package_hint(name: str, text: str) -> list[str]:
    if name.lower() != "package.json":
        return []
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if isinstance(data, dict) and isinstance(data.get("name"), str):
        value = data["name"].strip()
        if 2 <= len(value) <= 48:
            return [value]
    return []


def _archive_primary_version(archive: dict[str, Any]) -> str | None:
    versions = archive.get("versions") or []
    for preferred in ("filename", "VERSION", "package.json", "CHANGELOG"):
        for entry in versions:
            if entry.get("source") == preferred and entry.get("version"):
                return entry["version"]
    return versions[0]["version"] if versions and versions[0].get("version") else None


def _project_stats(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in files:
        grouped[record["project"]].append(record)
    projects: list[dict[str, Any]] = []
    for name, records in grouped.items():
        if name == "UNKNOWN":
            continue
        version_entries: dict[str, dict[str, Any]] = {}
        for record in records:
            for entry in record.get("versions", []):
                version = entry.get("version")
                if version and version not in version_entries:
                    version_entries[version] = {
                        "version": version, "source": entry.get("source", ""), "file": record["name"],
                        "rel_path": record["rel_path"], "file_id": record["id"], "evidence": entry.get("evidence", ""),
                    }
        versions = sorted(version_entries.values(), key=lambda item: version_sort_key(item["version"]), reverse=True)
        confidences = [float(r.get("confidence") or 0.0) for r in records if r.get("project") != "UNKNOWN"]
        rule = RULE_BY_NAME.get(name, {})
        projects.append({
            "name": name, "title": rule.get("title", name), "description": rule.get("description", "Проект определён автоматически по содержимому и метаданным."),
            "known": name in RULE_BY_NAME, "files_count": len(records),
            "size": sum(int(r.get("size") or 0) for r in records),
            "zips": sum(1 for r in records if r.get("ext") == ".zip"),
            "html": sum(1 for r in records if r.get("kind") == "html"),
            "images": sum(1 for r in records if r.get("kind") == "image"),
            "versions": versions, "version_names": [v["version"] for v in versions],
            "confidence": round(sum(confidences) / len(confidences), 3) if confidences else 0.0,
            "review_required": any(r.get("needs_review") for r in records),
            "review_count": sum(1 for r in records if r.get("needs_review")),
            "manual_count": sum(1 for r in records if r.get("classification_source") == "manual"),
            "automatic_count": sum(1 for r in records if r.get("classification_source") != "manual"),
            "classification": "mixed" if any(r.get("classification_source") == "manual" for r in records) else "automatic",
        })
    projects.sort(key=lambda p: (-p["files_count"], p["name"]))
    return projects


def _build_version_history(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    history: list[dict[str, Any]] = []
    for record in files:
        for entry in record.get("versions", []):
            history.append({
                "project": record["project"], "version": entry.get("version", ""), "source": entry.get("source", ""),
                "file": record["name"], "rel_path": record["rel_path"], "file_id": record["id"],
                "evidence": entry.get("evidence", ""),
            })
    unique: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for item in history:
        key = (item["project"], item["version"], item["source"], item["rel_path"])
        unique.setdefault(key, item)
    return sorted(unique.values(), key=lambda i: (i["project"], version_sort_key(i["version"]), i["rel_path"]))


def _build_comparisons(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[tuple[tuple, dict[str, Any]]]] = defaultdict(list)
    for record in files:
        archive = record.get("archive")
        if not archive or record.get("project") == "UNKNOWN":
            continue
        primary = _archive_primary_version(archive)
        key = version_sort_key(primary) if primary else (0, tuple(int(x) for x in f"{record.get('mtime_ts', 0):.0f}".split()), "")
        grouped[record["project"]].append((key, record))
    comparisons: list[dict[str, Any]] = []
    for project, items in grouped.items():
        if len(items) < 2:
            continue
        ordered = sorted(items, key=lambda item: (item[0], item[1]["mtime_ts"]))
        # Соседние версии: достаточно для истории и не создаёт квадратичный отчёт.
        for (_, old), (_, new) in zip(ordered, ordered[1:]):
            if not old.get("archive", {}).get("valid") or not new.get("archive", {}).get("valid"):
                continue
            diff = compare_archives(old["name"], old["archive"], new["name"], new["archive"])
            comparisons.append({
                "project": project,
                "from_version": _archive_primary_version(old["archive"]) or "не указана",
                "to_version": _archive_primary_version(new["archive"]) or "не указана",
                "from_file": old["name"], "to_file": new["name"], "from_rel_path": old["rel_path"], "to_rel_path": new["rel_path"],
                **diff,
            })
    return comparisons


def _classify_file(record: dict[str, Any], path: Path, classifier: ProjectClassifier,
                   overrides: dict[str, dict[str, Any]], errors: list[dict[str, str]], warnings: list[str]) -> None:
    name, ext, rel = record["name"], record["ext"], record["rel_path"]
    kind = record["kind"]
    texts: list[str] = []
    libraries: list[str] = []
    hints: list[str] = []
    versions: list[dict[str, str]] = []
    size = int(record.get("size") or 0)

    if kind == "archive":
        archive = analyze_archive(path, ext)
        if archive.get("error"):
            errors.append({"path": rel, "stage": "archive", "message": archive["error"]})
        for warning in archive.get("warnings", []):
            warnings.append(f"{rel}: {warning}")
        # Embedded prose is not a peer signal for the identity of the outer ZIP.
        # Archive metadata/versions are already extracted by analyze_archive.
        archive.pop("texts", None)
        libraries.extend(archive.get("libraries", []))
        hints.extend(h.get("name", "") for h in archive.get("project_hints", []) if h.get("name"))
        versions.extend(archive.get("versions", []))
        archive["projects_detected"] = classifier.detect_projects(rel, name, [], libraries, hints)
        record["archive"] = archive
        if ext not in UNSUPPORTED_ARCHIVE_EXTS and not record.get("error") and not archive.get("valid", True) and archive.get("integrity") == "bad":
            record["error"] = archive.get("error")
    elif kind == "html":
        html = analyze_html(path)
        if html.get("error"):
            errors.append({"path": rel, "stage": "html", "message": html["error"]})
        texts.extend([html.get("interface_name", ""), " ".join(html.get("headings", [])), html.get("text_preview", "")])
        libraries.extend(html.get("libraries", []))
        if html.get("standalone_app") and html.get("interface_name"):
            hints.append(html["interface_name"])
        record["html"] = html
    elif kind == "image":
        image = analyze_image(path)
        if image.get("error"):
            errors.append({"path": rel, "stage": "image", "message": image["error"]})
        record["image"] = image
    elif (ext in TEXT_EXTS or name.lower() in {"version", "platformio.ini", "dockerfile", "makefile", "license"}) and size <= LIMITS.text_analyze_limit:
        text = _read_text_limited(path, LIMITS.text_analyze_limit)
        texts.append(text)
        hints.extend(_package_hint(name, text))
        versions.extend(extract_versions(name, text, rel))
    if kind == "archive" and not versions:
        versions.extend(extract_versions(name))
    if not versions and kind != "archive":
        versions.extend(extract_versions(name))

    override = overrides.get(record["id"])
    manual_project = override["project"] if override else None
    classification = classifier.classify(rel, name, texts, libraries, hints, manual_project)
    record.update({
        "project": classification["project"], "confidence": classification["confidence"],
        "needs_review": classification["needs_review"], "classification_source": classification["source"],
        "evidence": classification["evidence"], "scores": classification.get("scores", []),
        "versions": dedupe_versions(versions),
    })
    if manual_project:
        record["classification_source"] = "manual"
        record["manual_note"] = override.get("note", "")
    archive = record.get("archive")
    if archive is not None:
        detected = archive.get("projects_detected", [])
        if len(detected) > 1 and not manual_project:
            record["needs_review"] = True
            record["evidence"] = list(record["evidence"]) + [f"Внутри архива признаки нескольких проектов: {', '.join(detected)}. Проверьте вручную."]
        elif len(detected) > 1:
            record["evidence"] = list(record["evidence"]) + [f"Примечание: внутри архива также найдены признаки: {', '.join(detected)}."]
        if archive.get("zip_slip_risk") or archive.get("bomb_risk"):
            record["needs_review"] = True
            record["evidence"] = list(record["evidence"]) + ["Архив содержит подозрительные пути (Zip Slip) или превышает лимиты безопасности. Требуется ручная проверка."]
    html = record.get("html")
    if html is not None:
        html["linked_project"] = record["project"]
        html["standalone_project"] = bool(html.get("standalone_app") and record["project"] != "UNKNOWN")
    image = record.get("image")
    if image is not None:
        image["linked_project"] = record["project"]


def run_analysis(source: Path, output: Path, scan_id: str, overrides: dict[str, dict[str, Any]] | None = None,
                 progress: ProgressCallback | None = None, cancel_event: Any | None = None) -> dict[str, Any]:
    """Полный анализ без записи в БД. Оригиналы только читаются."""
    started = time.monotonic()
    started_at = now_iso()
    source_r, output_r = validate_paths(source, output)
    ensure_output_dirs(output_r)
    result = ScanResult(scan_id=scan_id, started_at=started_at, source=str(source_r), output=str(output_r))
    errors: list[dict[str, str]] = []
    warnings: list[str] = []
    try:
        files, scan_errors, total_size = FolderScanner(source_r).scan(cancel_event, progress)
        errors.extend(scan_errors)
        classifier = ProjectClassifier()
        total = len(files)
        for index, record in enumerate(files, start=1):
            if cancel_event is not None and cancel_event.is_set():
                raise ScanCancelled("Анализ остановлен пользователем.")
            try:
                _classify_file(record, source_r / record["rel_path"], classifier, overrides or {}, errors, warnings)
            except Exception as exc:  # ошибка одного файла не должна прерывать весь скан
                record["error"] = f"Ошибка анализа: {exc}"
                record["needs_review"] = True
                errors.append({"path": record["rel_path"], "stage": "analyze", "message": record["error"]})
            if progress and (index % LIMITS.progress_every == 0 or index == total):
                progress({"phase": "analyze", "processed": index, "total": total, "current": record["rel_path"]})
        if progress:
            progress({"phase": "versions", "processed": total, "total": total, "current": "Сравнение версий и поиск дубликатов"})
        result.files = files
        result.total_files = len(files)
        result.total_size = total_size
        result.errors = errors
        result.projects = _project_stats(files)
        result.versions = _build_version_history(files)
        result.comparisons = _build_comparisons(files)
        if progress:
            progress({"phase": "duplicates", "processed": total, "total": total, "current": "Поиск дубликатов"})
        duplicates = DuplicateDetector(source_r).detect(files)
        result.duplicates = remove_duplicate_groups(duplicates)
        result.warnings = list(dict.fromkeys(warnings))[:500]
        result.notes = [
            "Оригиналы не изменялись, не переименовывались и не перемещались.",
            "ZIP-архивы не распаковывались на диск; код из архивов не запускался.",
            "Сравнение версий выполнено по составу архивов (имена, размеры, CRC32), а не построчным сравнением кода.",
            "Автоматическая отправка в GitHub в v1.0 отключена; подготовлены только рекомендации и план.",
        ]
        unknown = sum(1 for r in files if r["project"] == "UNKNOWN")
        review = sum(1 for r in files if r.get("needs_review"))
        project_version_pairs = {(v["project"], v["version"]) for v in result.versions if v["project"] != "UNKNOWN" and v["version"]}
        result.counts = {
            "files": len(files), "size": total_size,
            "projects": len(result.projects), "versions": len(project_version_pairs),
            "duplicates": len(result.duplicates), "duplicate_files": sum(len(g["files"]) for g in result.duplicates),
            "unknown": unknown, "needs_review": review, "errors": len(errors),
            "archives": sum(1 for r in files if r["kind"] == "archive"),
            "html": sum(1 for r in files if r["kind"] == "html"),
            "images": sum(1 for r in files if r["kind"] == "image"),
            "exact_duplicate_groups": sum(1 for g in result.duplicates if g["kind"] in {"exact", "exact_zip"}),
            "similar_groups": sum(1 for g in result.duplicates if g["kind"] not in {"exact", "exact_zip"}),
        }
        result.status = "completed"
    except ScanCancelled as exc:
        partial = getattr(exc, "partial", [])
        result.files = partial
        result.total_files = len(partial)
        result.total_size = sum(int(r.get("size") or 0) for r in partial)
        result.errors = errors + [{"path": "", "stage": "scan", "message": str(exc)}]
        result.status = "cancelled"
        result.counts = {"files": len(partial), "projects": 0, "versions": 0, "duplicates": 0, "unknown": len(partial)}
        result.notes = ["Сканирование остановлено пользователем. Частичный результат сохранён в историю."]
    finally:
        result.finished_at = now_iso()
        result.duration_seconds = round(time.monotonic() - started, 3)
    return result.to_dict()
