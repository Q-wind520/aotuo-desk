from fastapi.testclient import TestClient
from app.main import create_app

HEADERS = {"X-Sidecar-Token": "t"}


def test_settings_roundtrip(tmp_path):
    app = create_app(db_path=str(tmp_path / "a.db"), token="t")
    client = TestClient(app)
    assert client.get("/settings", headers=HEADERS).json() == {}
    payload = {"baseUrl": "https://api.example.com/v1", "submitMode": "confirm"}
    assert client.put("/settings", json=payload, headers=HEADERS).status_code == 200
    assert client.get("/settings", headers=HEADERS).json() == payload
