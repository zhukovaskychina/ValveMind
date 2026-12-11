from fastapi.testclient import TestClient

import app.server as server
from tests.support import login_client


class FakeClient:
    def __init__(self, response):
        self.response = response

    def chat(self, messages):
        return self.response


def test_route_requires_login(monkeypatch):
    monkeypatch.setattr(server, "build_client_from_env", lambda: None)
    response = TestClient(server.app).post(
        "/api/route", json={"message": "算一下水力性能"}
    )
    assert response.status_code == 401


def test_route_uses_rules_without_model(monkeypatch):
    monkeypatch.setattr(server, "build_client_from_env", lambda: None)
    client = login_client(monkeypatch)
    response = client.post(
        "/api/route",
        json={"message": "算一下水力性能，水 180 方，出口 0.3 MPa"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == "start_cfd"
    assert body["params"]["flow"] == 180


def test_route_prefers_model_decision(monkeypatch):
    monkeypatch.setattr(
        server,
        "build_client_from_env",
        lambda: FakeClient('{"kind": "rerun", "params": {"opening_pct": 50}}'),
    )
    client = login_client(monkeypatch)
    response = client.post(
        "/api/route", json={"message": "把开度调到一半再跑一遍"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == "rerun"
    assert body["params"]["opening_pct"] == 50


def test_route_rejects_empty_message(monkeypatch):
    client = login_client(monkeypatch)
    response = client.post("/api/route", json={"message": "   "})
    assert response.status_code == 422


def test_route_rejects_bad_report(monkeypatch):
    client = login_client(monkeypatch)
    response = client.post(
        "/api/route", json={"message": "算一下", "report": "not-an-object"}
    )
    assert response.status_code == 422
