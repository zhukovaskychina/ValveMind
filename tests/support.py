from fastapi.testclient import TestClient

import app.server as server

DEFAULT_USER = {
    "id": 1,
    "username": "tester",
    "role": "admin",
    "active": True,
    "created_at": "2026-01-01",
    "last_login_at": None,
}


class FakeAuth:
    def __init__(self, user=None):
        self.user = user or DEFAULT_USER

    def authenticate(self, username, password):
        return self.user if password == "good" else None

    def create_session(self, user_id, hours=12):
        return "tok", "2026-01-02"

    def get_session(self, token):
        return self.user if token == "tok" else None

    def delete_session(self, token):
        return None


def login_client(monkeypatch, user=None):
    user = user or DEFAULT_USER
    monkeypatch.setattr(server, "auth", FakeAuth(user))
    client = TestClient(server.app)
    response = client.post(
        "/api/auth/login", json={"username": user["username"], "password": "good"}
    )
    assert response.status_code == 200
    return client
