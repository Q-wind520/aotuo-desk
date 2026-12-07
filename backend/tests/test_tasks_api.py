from fastapi.testclient import TestClient
from app.main import create_app

H = {"X-Sidecar-Token": "t"}


def test_create_and_list_tasks(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    aid = client.post("/accounts", json={"name": "A", "platform": "fixture"}, headers=H).json()["id"]
    tid = client.post("/tasks", json={"account_id": aid, "url": "https://x", "mode": "confirm"}, headers=H).json()["id"]
    tasks = client.get("/tasks", headers=H).json()
    assert tasks[0]["id"] == tid


def test_task_requires_token(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    assert client.get("/tasks").status_code == 401


def test_abort_marks_failed(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    aid = client.post("/accounts", json={"name": "A", "platform": "fixture"}, headers=H).json()["id"]
    tid = client.post("/tasks", json={"account_id": aid, "url": "https://x", "mode": "confirm"}, headers=H).json()["id"]
    client.post(f"/tasks/{tid}/abort", json={"error": "no target"}, headers=H)
    assert client.get("/tasks", headers=H).json()[0]["status"] == "failed"


def test_account_limit_unlocks_with_supporter(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    first = client.post("/accounts", json={"name": "A", "platform": "qingline"}, headers=H)
    assert first.status_code == 200
    second = client.post("/accounts", json={"name": "B", "platform": "qingline"}, headers=H)
    assert second.status_code == 403
    client.put("/settings", json={"supporter": True}, headers=H)
    third = client.post("/accounts", json={"name": "B", "platform": "qingline"}, headers=H)
    assert third.status_code == 200


def test_start_accepts_goal_and_start_url(tmp_path, monkeypatch):
    from app import api_tasks

    captured = {}

    class FakeRunner:
        def __init__(self, conn, task_id, target_ws_url, start_url, goal):
            captured.update(
                task_id=task_id,
                target_ws_url=target_ws_url,
                start_url=start_url,
                goal=goal,
            )

        async def run(self):
            return None

    monkeypatch.setattr(api_tasks, "Runner", FakeRunner)
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    aid = client.post("/accounts", json={"name": "A", "platform": "x"}, headers=H).json()["id"]
    tid = client.post(
        "/tasks",
        json={"account_id": aid, "url": "最新的作业", "mode": "auto"},
        headers=H,
    ).json()["id"]
    resp = client.post(
        f"/tasks/{tid}/start",
        json={"target_ws_url": "ws://x", "start_url": "https://x", "goal": "最新的作业"},
        headers=H,
    )
    assert resp.status_code == 200
    assert captured["start_url"] == "https://x"
    assert captured["goal"] == "最新的作业"


def test_cancel_marks_cancelled(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    aid = client.post("/accounts", json={"name": "A", "platform": "x"}, headers=H).json()["id"]
    tid = client.post(
        "/tasks",
        json={"account_id": aid, "url": "x", "mode": "auto"},
        headers=H,
    ).json()["id"]
    client.post(f"/tasks/{tid}/cancel", headers=H)
    assert client.get("/tasks", headers=H).json()[0]["status"] == "cancelled"
    events = client.get(f"/tasks/{tid}/events", headers=H).json()
    assert any(event["step"] == "cancel" for event in events)


def test_abort_cancels_runner(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    aid = client.post("/accounts", json={"name": "A", "platform": "x"}, headers=H).json()["id"]
    tid = client.post(
        "/tasks",
        json={"account_id": aid, "url": "x", "mode": "auto"},
        headers=H,
    ).json()["id"]

    class FakeTask:
        def __init__(self):
            self.cancelled = False

        def done(self):
            return False

        def cancel(self):
            self.cancelled = True

    fake = FakeTask()
    client.app.state.runners[tid] = fake
    client.post(f"/tasks/{tid}/abort", json={"error": "stop"}, headers=H)
    assert fake.cancelled is True
