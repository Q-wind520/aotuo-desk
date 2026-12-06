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
