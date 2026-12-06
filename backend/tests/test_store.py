from app import db, store


def test_task_roundtrip(tmp_path):
    conn = db.connect(str(tmp_path / "a.db"))
    store.init_schema(conn)
    aid = store.create_account(conn, "示例用户", "qingline")
    tid = store.create_task(conn, aid, "https://x", "confirm", None)
    t = store.get_task(conn, tid)
    assert t["status"] == "queued" and t["account_id"] == aid
    store.set_task_status(conn, tid, "running")
    assert store.get_task(conn, tid)["status"] == "running"


def test_memory_is_account_scoped(tmp_path):
    conn = db.connect(str(tmp_path / "a.db"))
    store.init_schema(conn)
    a = store.create_account(conn, "A", "qingline")
    b = store.create_account(conn, "B", "qingline")
    store.upsert_memory(conn, "qingline", "h1", "题目", '["A"]', True, a)
    assert store.find_memory(conn, "qingline", "h1", a) is not None
    assert store.find_memory(conn, "qingline", "h1", b) is None


def test_account_name_required_and_unique(tmp_path):
    import pytest

    conn = db.connect(str(tmp_path / "a.db"))
    store.init_schema(conn)
    with pytest.raises(ValueError):
        store.create_account(conn, "   ", "qingline")
    store.create_account(conn, "示例用户", "qingline")
    with pytest.raises(ValueError):
        store.create_account(conn, " 示例用户 ", "qingline")
    store.create_account(conn, "示例用户", "yuketang")


def test_account_update_and_delete(tmp_path):
    import pytest

    conn = db.connect(str(tmp_path / "a.db"))
    store.init_schema(conn)
    aid = store.create_account(conn, "A", "qingline")
    store.update_account(conn, aid, "B")
    assert store.list_accounts(conn)[0]["name"] == "B"
    with pytest.raises(ValueError):
        store.update_account(conn, aid, "  ")
    other = store.create_account(conn, "C", "qingline")
    with pytest.raises(ValueError):
        store.update_account(conn, other, "B")

    tid = store.create_task(conn, aid, "u", "confirm", None)
    store.add_question(conn, tid, aid, "qingline", "q1", 1, "stem", "[]", '["A"]', 0.9, "llm")
    store.add_log(conn, tid, "step", "info", "x")
    store.upsert_memory(conn, "qingline", "h", "stem", '["A"]', None, aid)
    store.delete_account(conn, aid)
    assert [a["name"] for a in store.list_accounts(conn)] == ["C"]
    assert store.get_task(conn, tid) is None
    assert conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0] == 0
