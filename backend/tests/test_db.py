import os
from app.db import connect, init_schema, get_setting, set_setting


def test_setting_roundtrip(tmp_path):
    conn = connect(str(tmp_path / "a.db"))
    init_schema(conn)
    assert get_setting(conn, "submit_mode", "confirm") == "confirm"
    set_setting(conn, "submit_mode", "hybrid")
    assert get_setting(conn, "submit_mode") == "hybrid"


def test_db_file_is_private(tmp_path):
    p = tmp_path / "a.db"
    conn = connect(str(p))
    init_schema(conn)
    assert oct(os.stat(p).st_mode & 0o777) == "0o600"


def test_db_dir_is_private(tmp_path):
    p = tmp_path / "nested" / "a.db"
    connect(str(p))
    assert oct(os.stat(p.parent).st_mode & 0o777) == "0o700"


def test_memory_database_creates_no_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    conn = connect(":memory:")
    init_schema(conn)
    assert not (tmp_path / ":memory:").exists()
