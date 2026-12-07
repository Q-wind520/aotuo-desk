from app.runner import build_settings


def test_build_settings_uses_task_mode(tmp_path):
    from app import db, store

    conn = db.connect(str(tmp_path / "a.db"))
    db.init_schema(conn)
    store.init_schema(conn)
    task = {"mode": "hybrid"}
    settings = build_settings(conn, task)
    assert settings["submitMode"] == "hybrid"
    assert settings["confidenceThreshold"] == 0.6


def test_build_settings_defaults_max_agent_steps(tmp_path):
    from app import db, store
    from app.runner import build_settings

    conn = db.connect(str(tmp_path / "a.db"))
    db.init_schema(conn)
    store.init_schema(conn)
    settings = build_settings(conn, {"mode": "auto"})
    assert settings["maxAgentSteps"] == 120
