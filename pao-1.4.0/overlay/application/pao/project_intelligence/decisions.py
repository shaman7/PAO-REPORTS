"""Source-scoped, auditable Project Intelligence decisions."""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any


def connect(data_dir: Path) -> sqlite3.Connection:
    path = Path(data_dir) / "project_intelligence.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS decisions (
        scope TEXT NOT NULL, identity_id TEXT NOT NULL, source_id TEXT NOT NULL,
        project_name TEXT NOT NULL DEFAULT '', item_path TEXT NOT NULL DEFAULT '',
        label TEXT NOT NULL DEFAULT '', excluded INTEGER NOT NULL DEFAULT 0,
        reason TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL,
        PRIMARY KEY(scope, identity_id))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS decision_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT NOT NULL, identity_id TEXT NOT NULL,
        source_id TEXT NOT NULL, excluded INTEGER NOT NULL, reason TEXT NOT NULL,
        changed_at TEXT NOT NULL)""")
    conn.commit()
    return conn


def get_decision(conn: sqlite3.Connection, scope: str, identity_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM decisions WHERE scope=? AND identity_id=?",
                       (scope, identity_id)).fetchone()
    return dict(row) if row else {"scope": scope, "identity_id": identity_id, "excluded": 0, "reason": ""}


def set_decision(conn: sqlite3.Connection, *, scope: str, identity_id: str, source_id: str,
                 project_name: str, item_path: str, label: str, excluded: bool,
                 reason: str = "") -> dict[str, Any]:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    conn.execute("""INSERT OR REPLACE INTO decisions
        (scope,identity_id,source_id,project_name,item_path,label,excluded,reason,updated_at)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        (scope, identity_id, source_id, project_name, item_path, label,
         int(excluded), reason[:2000], now))
    conn.execute("""INSERT INTO decision_history
        (scope,identity_id,source_id,excluded,reason,changed_at) VALUES (?,?,?,?,?,?)""",
        (scope, identity_id, source_id, int(excluded), reason[:2000], now))
    conn.commit()
    return get_decision(conn, scope, identity_id)


def list_excluded(conn: sqlite3.Connection, source_id: str | None = None) -> list[dict[str, Any]]:
    if source_id:
        rows = conn.execute("SELECT * FROM decisions WHERE excluded=1 AND source_id=? ORDER BY scope,label",
                            (source_id,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM decisions WHERE excluded=1 ORDER BY source_id,scope,label").fetchall()
    return [dict(row) for row in rows]
