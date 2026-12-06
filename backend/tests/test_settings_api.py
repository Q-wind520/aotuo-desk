from fastapi.testclient import TestClient
from app.main import create_app

HEADERS = {"X-Sidecar-Token": "t"}


def test_settings_roundtrip(tmp_path, monkeypatch):
    import app.secrets as secrets

    monkeypatch.setattr(secrets, "get_api_key", lambda: "")
    monkeypatch.setattr(secrets, "set_api_key", lambda key: None)
    app = create_app(db_path=str(tmp_path / "a.db"), token="t")
    client = TestClient(app)
    assert client.get("/settings", headers=HEADERS).json() == {}
    payload = {"baseUrl": "https://api.example.com/v1", "submitMode": "confirm"}
    assert client.put("/settings", json=payload, headers=HEADERS).status_code == 200
    assert client.get("/settings", headers=HEADERS).json() == payload


def test_api_key_never_lands_in_sqlite(tmp_path, monkeypatch):
    import app.secrets as secrets

    stored = {}
    monkeypatch.setattr(secrets, "set_api_key", lambda key: stored.__setitem__("k", key))
    monkeypatch.setattr(secrets, "get_api_key", lambda: stored.get("k", ""))

    db = tmp_path / "a.db"
    app = create_app(db_path=str(db), token="t")
    client = TestClient(app)
    client.put("/settings", json={"model": "m", "apiKey": "sk-secret"}, headers=HEADERS)

    body = client.get("/settings", headers=HEADERS).json()
    assert body["apiKey"] == "***"
    assert stored["k"] == "sk-secret"
    assert "sk-secret" not in db.read_bytes().decode("utf-8", "ignore")


def test_cors_preflight_is_allowed(tmp_path):
    app = create_app(db_path=str(tmp_path / "a.db"), token="t")
    client = TestClient(app)
    r = client.options(
        "/settings",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-sidecar-token",
        },
    )
    assert r.status_code in (200, 204)
    assert r.headers.get("access-control-allow-origin") == "*"
