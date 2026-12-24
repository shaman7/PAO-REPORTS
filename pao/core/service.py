"""Сервисный слой PAO: управление сканированиями, историей, исправлениями и INCOMING."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any

from pao.classifier.engine import ProjectClassifier
from pao.classifier.rules import PROJECT_RULES, known_project_name
from pao.core.config import LIMITS
from pao.core import pipeline
from pao.core.config import PaoError, ensure_output_dirs, validate_paths
from pao.core.incoming import build_incoming, incoming_plan
from pao.core.utils import now_iso
from pao.duplicate_detector.actions import perform_duplicate_action, restore_duplicate
from pao.reports.generator import generate_reports
from pao.reports.project_report import generate_project_report
from pao.storage.database import Database

APP_ROOT = Path(__file__).resolve().parents[2]


class PaoService:
    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else APP_ROOT / "pao_data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "logs").mkdir(exist_ok=True)
        self.db = Database(self.data_dir / "pao.db")
        self.db.initialize()
        self._lock = threading.RLock()
        self._job: dict[str, Any] | None = None
        self._cancel_event: threading.Event | None = None
        self._thread: threading.Thread | None = None
        self.logger = logging.getLogger("pao")
        if not self.logger.handlers:
            self.logger.setLevel(logging.INFO)
            handler = logging.FileHandler(self.data_dir / "logs" / "pao.log", encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            self.logger.addHandler(handler)

    # ---------- журналирование ----------
    def _log(self, message: str, output: Path | None = None) -> None:
        self.logger.info(message)
        if output is not None:
            try:
                logs = output / "LOGS"
                logs.mkdir(parents=True, exist_ok=True)
                with (logs / "pao.log").open("a", encoding="utf-8") as fh:
                    fh.write(f"{now_iso()} {message}\n")
            except OSError:
                pass

    # ---------- состояние задания ----------
    def public_job(self) -> dict[str, Any]:
        with self._lock:
            if not self._job:
                latest = self.db.scan_summary()
                return {"running": False, "job": None, "latest_scan": latest}
            job = {k: v for k, v in self._job.items() if k != "cancel_event"}
            job["running"] = bool(self._thread and self._thread.is_alive())
            return {"running": job["running"], "job": job, "latest_scan": self.db.scan_summary(job.get("scan_id"))}

    def start_scan(self, source: str, output: str) -> dict[str, Any]:
        if not source or not output:
            raise PaoError("Укажите папку SOURCE и папку OUTPUT.")
        source_p, output_p = validate_paths(Path(source).expanduser(), Path(output).expanduser())
        with self._lock:
            if self._thread and self._thread.is_alive():
                raise PaoError("Сканирование уже выполняется. Дождитесь завершения или остановите его.")
            scan_id = f"scan_{uuid.uuid4().hex[:12]}"
            cancel_event = threading.Event()
            self._cancel_event = cancel_event
            self._job = {
                "scan_id": scan_id, "status": "running", "source": str(source_p), "output": str(output_p),
                "started_at": now_iso(), "phase": "prepare", "processed": 0, "total": 0, "current": "",
                "percent": 0.0, "message": "Подготовка к сканированию", "error": None, "cancel_requested": False,
            }
            self._log(f"Старт сканирования {scan_id}: SOURCE={source_p}; OUTPUT={output_p}", output_p)
            self._thread = threading.Thread(
                target=self._run_job, args=(scan_id, source_p, output_p, cancel_event), name=f"pao-{scan_id}", daemon=True
            )
            self._thread.start()
            return self.public_job()

    def _progress(self, update: dict[str, Any]) -> None:
        with self._lock:
            if not self._job:
                return
            processed = int(update.get("processed") or 0)
            total = int(update.get("total") or 0)
            self._job.update({
                "phase": update.get("phase", self._job.get("phase")),
                "processed": processed, "total": total, "current": update.get("current", ""),
                "percent": round(processed / total * 100, 1) if total else 0.0,
                "message": _phase_message(update.get("phase", "")),
            })

    def _run_job(self, scan_id: str, source: Path, output: Path, cancel_event: threading.Event) -> None:
        try:
            overrides = self.db.get_overrides()
            result = pipeline.run_analysis(source, output, scan_id, overrides=overrides, progress=self._progress, cancel_event=cancel_event)
            reports = generate_reports(result, output)
            result["reports"] = reports
            result["incoming"] = incoming_plan(result)
            self.db.save_scan(result)
            self._snapshot_database(output)
            self._log(
                f"Сканирование {scan_id} завершено: статус={result.get('status')}, файлов={result.get('total_files')}, "
                f"проектов={(result.get('counts') or {}).get('projects')}, ошибок={len(result.get('errors') or [])}",
                output,
            )
            with self._lock:
                if self._job and self._job.get("scan_id") == scan_id:
                    self._job.update({"status": result.get("status"), "phase": "done", "percent": 100.0, "message": "Сканирование завершено", "finished_at": result.get("finished_at")})
        except Exception as exc:  # задание не должно ронять сервер
            message = str(exc)
            self._log(f"Ошибка сканирования {scan_id}: {message}", output)
            try:
                failed = {
                    "scan_id": scan_id, "started_at": now_iso(), "finished_at": now_iso(), "status": "failed",
                    "source": str(source), "output": str(output), "total_files": 0, "total_size": 0,
                    "counts": {"files": 0, "projects": 0, "versions": 0, "duplicates": 0, "unknown": 0},
                    "files": [], "errors": [{"path": "", "stage": "scan", "message": message}],
                    "projects": [], "versions": [], "comparisons": [], "duplicates": [], "reports": {},
                    "warnings": [], "notes": ["Сканирование не выполнено."], "incoming": {},
                }
                self.db.save_scan(failed, error=message)
            except Exception:
                pass
            with self._lock:
                if self._job and self._job.get("scan_id") == scan_id:
                    self._job.update({"status": "failed", "phase": "failed", "message": "Ошибка сканирования", "error": message, "finished_at": now_iso()})

    def cancel_scan(self) -> dict[str, Any]:
        with self._lock:
            if not (self._thread and self._thread.is_alive()) or not self._cancel_event:
                return {"cancelled": False, "message": "Активного сканирования нет."}
            self._cancel_event.set()
            if self._job:
                self._job["cancel_requested"] = True
                self._job["message"] = "Запрошена остановка…"
            self._log(f"Запрошена остановка сканирования {self._job.get('scan_id') if self._job else ''}")
            return {"cancelled": True, "message": "Запрошена безопасная остановка. Частичный результат будет сохранён."}

    def wait(self, timeout: float | None = None) -> None:
        thread = self._thread
        if thread:
            thread.join(timeout)

    # ---------- чтение истории и результатов ----------
    def list_scans(self) -> list[dict[str, Any]]:
        return self.db.list_scans()

    def get_scan(self, scan_id: str | None = None) -> dict[str, Any]:
        data = self.db.load_scan(scan_id)
        if data is None:
            raise PaoError("Скан не найден. Сначала выполните сканирование.")
        current = self.db.scan_summary(scan_id)
        if current:
            data["summary"] = current
        return data

    def project_files(self, scan_id: str | None, project: str) -> list[dict[str, Any]]:
        data = self.get_scan(scan_id)
        return [f for f in data.get("files", []) if f.get("project") == project]

    # ---------- ручное исправление классификации ----------
    def override_file(self, scan_id: str, file_id: str, project: str, note: str = "") -> dict[str, Any]:
        data = self.get_scan(scan_id)
        file_record = next((f for f in data.get("files", []) if f.get("id") == file_id), None)
        if file_record is None:
            raise PaoError("Файл не найден в указанном скане.")
        project = (project or "").strip()
        if project == "UNKNOWN":
            normalized = "UNKNOWN"
        else:
            normalized = known_project_name(project) or project
            if not ProjectClassifier.valid_project_value(normalized):
                raise PaoError("Недопустимое имя проекта. Используйте буквы, цифры, пробел, дефис или подчёркивание (до 64 символов).")
            normalized = normalized.upper() if normalized in {"UNKNOWN"} else known_project_name(normalized) or normalized
            # Сохраняем каноническое имя известного проекта (например, BMS, SMART_MIRROR)
            canonical = next((r["name"] for r in PROJECT_RULES if r["name"].lower() == normalized.lower()), None)
            if canonical:
                normalized = canonical
            elif normalized.isascii():
                normalized = normalized.upper()
        previous = file_record.get("project")
        file_record["project"] = normalized
        file_record["confidence"] = 0.0 if normalized == "UNKNOWN" else 1.0
        file_record["needs_review"] = normalized == "UNKNOWN"
        file_record["classification_source"] = "manual"
        file_record["manual_note"] = note
        evidence = list(file_record.get("evidence") or [])
        evidence.append(f"Ручное исправление классификатора: {previous} → {normalized}" + (f" ({note})" if note else ""))
        file_record["evidence"] = evidence
        if normalized == "UNKNOWN":
            self.db.remove_override(file_id)
        else:
            self.db.set_override(file_id, file_record.get("rel_path", ""), normalized, note)
        self._recompute_after_override(data)
        output = Path(data.get("output", ""))
        if data.get("output") and output.exists():
            try:
                data["reports"] = generate_reports(data, output)
            except OSError as exc:
                data.setdefault("warnings", []).append(f"Не удалось обновить отчёты: {exc}")
        self.db.save_scan(data)
        if data.get("output") and output.exists():
            self._snapshot_database(output)
        self._log(f"Ручное исправление: {file_record.get('rel_path')} → {normalized} (скан {scan_id})", output if output.exists() else None)
        return {"file": file_record, "reports": data.get("reports", {}), "counts": data.get("counts", {})}

    def _recompute_after_override(self, data: dict[str, Any]) -> None:
        files = data.get("files", [])
        data["projects"] = pipeline._project_stats(files)
        old_projects = {p["name"]: p for p in data.get("projects", [])}
        for record in files:
            for version in record.get("versions", []):
                version["project"] = record.get("project")
        for version in data.get("versions", []):
            # версии, привязанные к файлу, получают проект файла
            owners = [f for f in files if f.get("rel_path") == version.get("rel_path")]
            if owners:
                version["project"] = owners[0].get("project")
        for group in data.get("duplicates", []):
            for member in group.get("files", []):
                owner = next((f for f in files if f.get("rel_path") == member.get("rel_path")), None)
                if owner:
                    member["project"] = owner.get("project")
        data["versions"] = pipeline._build_version_history(files) if hasattr(pipeline, "_build_version_history") else data.get("versions", [])
        counts = dict(data.get("counts", {}))
        counts.update({
            "files": len(files), "projects": len(data["projects"]),
            "unknown": sum(1 for f in files if f.get("project") == "UNKNOWN"),
            "needs_review": sum(1 for f in files if f.get("needs_review")),
            "versions": len({(v.get("project"), v.get("version")) for v in data.get("versions", []) if v.get("project") != "UNKNOWN"}),
        })
        data["counts"] = counts

    # ---------- отчёты ----------
    def regenerate_reports(self, scan_id: str | None = None) -> dict[str, Any]:
        data = self.get_scan(scan_id)
        output = Path(data.get("output", ""))
        if not output.exists():
            raise PaoError("Папка OUTPUT недоступна. Отчёты не сформированы.")
        data["reports"] = generate_reports(data, output)
        self.db.save_scan(data)
        self._snapshot_database(output)
        return data["reports"]

    def project_report(self, scan_id: str | None, project: str) -> dict[str, Any]:
        data = self.get_scan(scan_id)
        output = Path(data.get("output", ""))
        if not output.exists():
            raise PaoError("Папка OUTPUT недоступна. Отчёт по проекту не сформирован.")
        try:
            path = generate_project_report(data, project, output)
        except ValueError as exc:
            raise PaoError(str(exc)) from exc
        return {"path": str(path), "project": project}

    # ---------- управление точными дубликатами ----------
    def duplicate_action(
        self, scan_id: str | None, group_id: str, keep_file_id: str,
        selected_file_ids: list[str], action: str, confirmed: bool,
    ) -> dict[str, Any]:
        data = self.get_scan(scan_id)
        result = perform_duplicate_action(
            data, group_id, keep_file_id, selected_file_ids, action, confirmed
        )
        self.db.save_scan(data)
        self._snapshot_database(Path(data["output"]))
        self._log(
            f"Дубли: действие={action}; группа={group_id}; файлов={result['processed']}; байт={result['bytes']}",
            Path(data["output"]),
        )
        return {k: v for k, v in result.items() if k != "duplicates"}

    def duplicate_restore(self, scan_id: str | None, file_id: str, confirmed: bool) -> dict[str, Any]:
        data = self.get_scan(scan_id)
        result = restore_duplicate(data, file_id, confirmed)
        for group in data.get("duplicates", []):
            for member in group.get("files", []):
                if str(member.get("id")) == str(file_id):
                    member["action_status"] = "restored"
                    member.pop("action_path", None)
        self.db.save_scan(data)
        self._snapshot_database(Path(data["output"]))
        self._log(f"Дубликат восстановлен: {result['rel_path']}", Path(data["output"]))
        return result

    # ---------- INCOMING ----------
    def incoming(self, scan_id: str | None, confirmed: bool) -> dict[str, Any]:
        data = self.get_scan(scan_id)
        if not confirmed:
            raise PaoError("Создание копий в INCOMING требует отдельного подтверждения (confirmed=true).")
        output = Path(data.get("output", ""))
        if not output.exists():
            raise PaoError("Папка OUTPUT недоступна.")
        self._log(f"Подтверждено создание INCOMING (скан {data.get('scan_id')})", output)
        summary = build_incoming(data, output, confirmed=True)
        data["incoming"] = summary
        try:
            data["reports"] = generate_reports(data, output)
        except OSError:
            pass
        self.db.save_scan(data)
        self._snapshot_database(output)
        self._log(f"INCOMING сформирован: скопировано={summary.get('total_copied')}, уже было={summary.get('total_already_present')}, ошибок={summary.get('total_errors')}", output)
        return summary

    # ---------- настройки и БД ----------
    def get_settings(self) -> dict[str, Any]:
        return {
            "known_projects": [r["name"] for r in PROJECT_RULES],
            "data_dir": str(self.data_dir), "database": str(self.data_dir / "pao.db"),
            "default_source": self.db.get_setting("default_source", ""), "default_output": self.db.get_setting("default_output", ""),
            "limits": {k: getattr(LIMITS, k) for k in
                       ("archive_max_members", "archive_max_uncompressed", "archive_max_ratio", "hash_chunk_size")},
        }

    def save_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        if "default_source" in payload:
            self.db.set_setting("default_source", str(payload["default_source"] or ""))
        if "default_output" in payload:
            self.db.set_setting("default_output", str(payload["default_output"] or ""))
        return self.get_settings()

    def snapshot_database(self, output: str) -> dict[str, Any]:
        output_p = Path(output).expanduser()
        output_p.mkdir(parents=True, exist_ok=True)
        self._snapshot_database(output_p)
        return {"database": str(output_p / "DATABASE" / "pao.db")}

    def _snapshot_database(self, output: Path) -> None:
        try:
            db_dir = output / "DATABASE"
            db_dir.mkdir(parents=True, exist_ok=True)
            target = db_dir / "pao.db"
            with self.db.connect() as conn:
                dest = sqlite3.connect(str(target))
                try:
                    conn.backup(dest)
                finally:
                    dest.close()
        except Exception as exc:
            self._log(f"Не удалось сохранить снимок базы в OUTPUT/DATABASE: {exc}", output)

    def clear_history(self) -> dict[str, Any]:
        self.db.clear_history()
        return {"cleared": True, "message": "История сканирований очищена. Файлы в SOURCE и OUTPUT не затронуты."}


def _phase_message(phase: str) -> str:
    return {
        "prepare": "Подготовка к сканированию", "scan": "Сканирование файлов и расчёт SHA-256",
        "analyze": "Анализ содержимого файлов", "versions": "Определение и сравнение версий",
        "duplicates": "Поиск дубликатов", "done": "Сканирование завершено", "failed": "Ошибка сканирования",
    }.get(phase, "Обработка")
