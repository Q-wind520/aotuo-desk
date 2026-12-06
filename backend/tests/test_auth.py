from fastapi.testclient import TestClient
from app.main import create_app, handshake_line


def test_handshake_line_is_one_json_line():
    line = handshake_line(1234, "abc")
    assert "\n" not in line
    assert line.startswith("{") and '"port": 1234' in line


def test_requests_without_token_are_rejected():
    client = TestClient(create_app(token="secret"))
    assert client.get("/accounts").status_code == 401
    assert client.get("/accounts", headers={"X-Sidecar-Token": "secret"}).status_code == 200
