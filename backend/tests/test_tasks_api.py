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
