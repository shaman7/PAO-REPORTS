"""SQLite-хранилище истории сканирований, результатов, исправлений и настроек."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from pao.core.utils import now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
    id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    source TEXT NOT NULL,
    output TEXT NOT NULL,
    total_files INTEGER DEFAULT 0,
    total_size INTEGER DEFAULT 0,
    projects INTEGER DEFAULT 0,
    versions INTEGER DEFAULT 0,
    duplicates INTEGER DEFAULT 0,
    unknown INTEGER DEFAULT 0,
    needs_review INTEGER DEFAULT 0,
    duration REAL DEFAULT 0,
    result_json TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS files (
    scan_id TEXT NOT NULL,
    file_id TEXT NOT NULL,
    rel_path TEXT NOT NULL,
    name TEXT NOT NULL,
    project TEXT NOT NULL,
    kind TEXT,
    size INTEGER,
    sha256 TEXT,
    needs_review INTEGER,
    confidence REAL,
    classification_source TEXT,
    PRIMARY KEY (scan_id, file_id),
    FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_files_scan_project ON files(scan_id, project);
CREATE TABLE IF NOT EXISTS overrides (
    file_id TEXT PRIMARY KEY,
    rel_path TEXT NOT NULL,
    project TEXT NOT NULL,
    note TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
    scan_id TEXT NOT NULL,
    name TEXT NOT NULL,
    path TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (scan_id, name)
);
"""


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(str(self.path), timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    def save_scan(self, result: dict[str, Any], error: str | None = None) -> None:
        counts = result.get("counts", {})
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO scans (id, started_at, finished_at, status, source, output, total_files, total_size,
                       projects, versions, duplicates, unknown, needs_review, duration, result_json, error)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET started_at=excluded.started_at, finished_at=excluded.finished_at,
                       status=excluded.status, source=excluded.source, output=excluded.output,
                       total_files=excluded.total_files, total_size=excluded.total_size, projects=excluded.projects,
                       versions=excluded.versions, duplicates=excluded.duplicates, unknown=excluded.unknown,
                       needs_review=excluded.needs_review, duration=excluded.duration, result_json=excluded.result_json,
                       error=excluded.error""",
                (
                    result["scan_id"], result.get("started_at", ""), result.get("finished_at") or None,
                    result.get("status", "running"), result.get("source", ""), result.get("output", ""),
                    int(result.get("total_files") or 0), int(result.get("total_size") or 0),
                    int(counts.get("projects") or 0), int(counts.get("versions") or 0),
                    int(counts.get("duplicates") or 0), int(counts.get("unknown") or 0),
                    int(counts.get("needs_review") or 0), float(result.get("duration_seconds") or 0),
                    json.dumps(result, ensure_ascii=False), error,
                ),
            )
            conn.execute("DELETE FROM files WHERE scan_id = ?", (result["scan_id"],))
            conn.executemany(
                """INSERT INTO files (scan_id, file_id, rel_path, name, project, kind, size, sha256, needs_review,
                       confidence, classification_source) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                [
                    (
                        result["scan_id"], f.get("id"), f.get("rel_path"), f.get("name"), f.get("project", "UNKNOWN"),
                        f.get("kind"), int(f.get("size") or 0), f.get("sha256"), int(bool(f.get("needs_review"))),
                        float(f.get("confidence") or 0), f.get("classification_source", "automatic"),
                    )
                    for f in result.get("files", [])
                ],
            )
            for name, path in (result.get("reports") or {}).items():
                conn.execute(
                    "INSERT OR REPLACE INTO reports (scan_id, name, path, created_at) VALUES (?,?,?,?)",
                    (result["scan_id"], name, str(path), now_iso()),
                )

    def _summary(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "scan_id": row["id"], "started_at": row["started_at"], "finished_at": row["finished_at"],
            "status": row["status"], "source": row["source"], "output": row["output"],
            "total_files": row["total_files"], "total_size": row["total_size"], "projects": row["projects"],
            "versions": row["versions"], "duplicates": row["duplicates"], "unknown": row["unknown"],
            "needs_review": row["needs_review"], "duration_seconds": row["duration"], "error": row["error"],
        }

    def list_scans(self, limit: int = 100) -> list[dict[str, Any]]:
        self.initialize()
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM scans ORDER BY started_at DESC, rowid DESC LIMIT ?", (limit,)).fetchall()
        return [self._summary(row) for row in rows]

    def _row(self, scan_id: str | None) -> sqlite3.Row | None:
        self.initialize()
        with self.connect() as conn:
            if scan_id:
                return conn.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
            return conn.execute("SELECT * FROM scans WHERE status IN ('completed','cancelled','failed') AND result_json IS NOT NULL ORDER BY started_at DESC, rowid DESC LIMIT 1").fetchone()

    def load_scan(self, scan_id: str | None = None) -> dict[str, Any] | None:
        row = self._row(scan_id)
        if row is None or not row["result_json"]:
            return None
        try:
            data = json.loads(row["result_json"])
            data["_db_error"] = row["error"]
            return data
        except ValueError:
            return None

    def scan_summary(self, scan_id: str | None = None) -> dict[str, Any] | None:
        row = self._row(scan_id)
        return self._summary(row) if row is not None else None

    # Исправления классификатора переживают повторное сканирование.
    def set_override(self, file_id: str, rel_path: str, project: str, note: str = "") -> None:
        self.initialize()
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO overrides (file_id, rel_path, project, note, updated_at) VALUES (?,?,?,?,?)",
                (file_id, rel_path, project, note, now_iso()),
            )

    def remove_override(self, file_id: str) -> None:
        self.initialize()
        with self.connect() as conn:
            conn.execute("DELETE FROM overrides WHERE file_id = ?", (file_id,))

    def get_overrides(self) -> dict[str, dict[str, Any]]:
        self.initialize()
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM overrides").fetchall()
        return {row["file_id"]: dict(row) for row in rows}

    def get_setting(self, key: str, default: Any = None) -> Any:
        self.initialize()
        with self.connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except ValueError:
            return default

    def set_setting(self, key: str, value: Any) -> None:
        self.initialize()
        with self.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, json.dumps(value, ensure_ascii=False)))

    def clear_history(self) -> None:
        """Удаляет только историю PAO в собственной БД; исходники не затрагиваются."""
        self.initialize()
        with self.connect() as conn:
            conn.execute("DELETE FROM files")
            conn.execute("DELETE FROM reports")
            conn.execute("DELETE FROM scans")
