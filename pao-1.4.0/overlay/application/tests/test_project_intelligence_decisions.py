from pathlib import Path

from pao.project_intelligence.decisions import connect, get_decision, list_excluded, set_decision


def test_decisions_are_persisted_and_scoped_by_identity(tmp_path: Path):
    conn = connect(tmp_path)
    first = set_decision(conn, scope="project", identity_id="prj_a", source_id="src_a",
                         project_name="Demo", item_path="", label="Demo",
                         excluded=True, reason="test exclusion")
    assert first["excluded"] == 1
    assert get_decision(conn, "project", "prj_a")["reason"] == "test exclusion"
    assert get_decision(conn, "project", "prj_b")["excluded"] == 0
    assert len(list_excluded(conn, "src_a")) == 1
    assert list_excluded(conn, "src_b") == []
    set_decision(conn, scope="project", identity_id="prj_a", source_id="src_a",
                 project_name="Demo", item_path="", label="Demo",
                 excluded=False, reason="returned")
    assert list_excluded(conn, "src_a") == []
    history = conn.execute("SELECT COUNT(*) FROM decision_history").fetchone()[0]
    assert history == 2
    conn.close()
