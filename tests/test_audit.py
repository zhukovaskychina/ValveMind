from fastapi.testclient import TestClient

import app.server as server
from app.audit import AuditStore


class FakeAuth:
    def __init__(self, user=None):
        self.user = user or {
            "id": 1,
            "username": "tester",
            "role": "admin",
            "active": True,
            "created_at": "2026-01-01",
            "last_login_at": None,
        }

    def authenticate(self, username, password):
        return self.user if password == "good" else None

    def create_session(self, user_id, hours=12):
        return "tok", "2026-01-02"

    def get_session(self, token):
        return self.user if token == "tok" else None

    def delete_session(self, token):
        return None


def test_audit_store_roundtrip(tmp_path):
    store = AuditStore(tmp_path / "audit.db")
    store.log("alice", "login", "session", {"ip": "127.0.0.1"})
    store.log("alice", "ingest", "doc-1")
    store.log("bob", "delete", "doc-2")

    assert store.count() == 3
    assert [entry["action"] for entry in store.list(actor="alice")] == ["ingest", "login"]
    entry = store.list(action="login")[0]
    assert entry["detail"]["ip"] == "127.0.0.1"


def test_login_success_and_failure_are_audited(tmp_path, monkeypatch):
    audit = AuditStore(tmp_path / "audit.db")
    monkeypatch.setattr(server, "audit", audit)
    monkeypatch.setattr(server, "auth", FakeAuth())
    client = TestClient(server.app)

    assert client.post("/api/auth/login", json={"username": "tester", "password": "bad"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "tester", "password": "good"}).status_code == 200

    actions = [entry["action"] for entry in audit.list()]
    assert "login_failed" in actions
    assert "login" in actions


def test_audit_endpoint_requires_admin(tmp_path, monkeypatch):
    audit = AuditStore(tmp_path / "audit.db")
    audit.log("tester", "login")
    monkeypatch.setattr(server, "audit", audit)
    monkeypatch.setattr(server, "ADMIN_TOKEN", "secret")
    client = TestClient(server.app)

    assert client.get("/api/audit").status_code == 401
    response = client.get("/api/audit", headers={"X-Admin-Token": "secret"})
    assert response.status_code == 200
    assert response.json()["entries"][0]["action"] == "login"
