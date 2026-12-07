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


def test_history_from_logs_rebuilds_submit_state():
    from app.runner import history_from_logs

    logs = [
        {
            "step": "step 1",
            "detail": '进入列表 | {"action": "click", "x": 1, "y": 2} | clicked (1, 2)',
        },
        {
            "step": "step 2",
            "detail": '提交 | {"action": "submit", "next": {"action": "click", "x": 9, "y": 9}} | clicked (9, 9)',
        },
    ]
    history, submitted = history_from_logs(logs)
    assert [item["action"] for item in history] == ["click", "submit"]
    assert submitted is True


def test_build_settings_disables_dry_run(tmp_path):
    from app import db, store
    from app.runner import build_settings

    conn = db.connect(str(tmp_path / "a.db"))
    db.init_schema(conn)
    store.init_schema(conn)
    from app import db as database

    database.set_setting(conn, "app_settings", {"dryRun": True})
    settings = build_settings(conn, {"mode": "auto"})
    assert settings["dryRun"] is False
