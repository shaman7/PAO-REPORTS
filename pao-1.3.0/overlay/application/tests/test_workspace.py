from pathlib import Path

from pao.web.workspace import _connect, _decision, _set_decision


def test_workspace_decisions_persist_and_keep_history(tmp_path: Path):
    db = tmp_path / "workspace.db"
    conn = _connect(db)
    try:
        before = _decision(conn, "project", "BMS")
        assert before["excluded"] == 0
        assert before["status"] == "review"

        _set_decision(conn, "project", "BMS", True, "excluded", "Не включать")
        conn.commit()
    finally:
        conn.close()

    conn = _connect(db)
    try:
        saved = _decision(conn, "project", "BMS")
        assert saved["excluded"] == 1
        assert saved["status"] == "excluded"
        assert saved["reason"] == "Не включать"
        history = conn.execute(
            "SELECT scope,item_key,excluded,status,reason FROM decision_history"
        ).fetchall()
        assert len(history) == 1
        assert tuple(history[0]) == ("project", "BMS", 1, "excluded", "Не включать")
    finally:
        conn.close()


def test_file_ready_status_is_independent_from_project_decision(tmp_path: Path):
    conn = _connect(tmp_path / "workspace.db")
    try:
        _set_decision(conn, "file", "src/main.py", False, "ready", "Проверено")
        conn.commit()
        file_decision = _decision(conn, "file", "src/main.py")
        project_decision = _decision(conn, "project", "BMS")
        assert file_decision["status"] == "ready"
        assert file_decision["excluded"] == 0
        assert project_decision["excluded"] == 0
    finally:
        conn.close()
