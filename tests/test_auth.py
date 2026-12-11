from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth import AuthError, AuthStore, hash_password, verify_password
from app.server import app


@pytest.fixture
def auth_store(tmp_path):
    store = AuthStore(tmp_path / "auth.db")
    store.ensure_admin("admin", "test-pass")
    yield store
    store.close()


@pytest.fixture
def auth_client(auth_store, monkeypatch):
    import app.server as server

    monkeypatch.setattr(server, "auth", auth_store)
    client = TestClient(app)
    assert client.post(
        "/api/auth/login", json={"username": "admin", "password": "test-pass"}
    ).status_code == 200
    yield client


def test_password_hash_roundtrip():
    stored = hash_password("correct horse")
    assert verify_password("correct horse", stored) is True
    assert verify_password("wrong", stored) is False


def test_store_creates_user_and_session(auth_store):
    user = auth_store.create_user("alice", "alice-pass", role="engineer")
    assert user["role"] == "engineer"
    with pytest.raises(AuthError, match="已存在"):
        auth_store.create_user("Alice", "another-pass")

    token, _ = auth_store.create_session(user["id"], hours=1)
    assert auth_store.get_session(token)["username"] == "alice"
    auth_store.delete_session(token)
    assert auth_store.get_session(token) is None


def test_password_reset_revokes_sessions(auth_store):
    user = auth_store.create_user("bob", "bob-pass")
    token, _ = auth_store.create_session(user["id"], hours=1)
    auth_store.update_user(user["id"], password="new-pass")
    assert auth_store.get_session(token) is None
    assert auth_store.authenticate("bob", "new-pass") is not None
    assert auth_store.authenticate("bob", "bob-pass") is None


def test_auth_api_login_me_and_logout(auth_store, monkeypatch):
    import app.server as server

    monkeypatch.setattr(server, "auth", auth_store)
    client = TestClient(app)
    assert client.get("/api/auth/me").status_code == 401
    assert client.post(
        "/api/auth/login", json={"username": "admin", "password": "wrong"}
    ).status_code == 401
    assert client.post(
        "/api/auth/login", json={"username": "admin", "password": "test-pass"}
    ).status_code == 200
    assert client.get("/api/auth/me").json()["user"]["username"] == "admin"
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_auth_api_requires_login(auth_client):
    me = auth_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "admin"

    created = auth_client.post(
        "/api/users",
        json={"username": "viewer1", "password": "viewer-pass", "role": "viewer"},
    )
    assert created.status_code == 201
    viewer_id = created.json()["user"]["id"]

    viewer = TestClient(app)
    assert viewer.post(
        "/api/auth/login", json={"username": "viewer1", "password": "viewer-pass"}
    ).status_code == 200
    assert viewer.get("/api/auth/me").json()["user"]["role"] == "viewer"
    assert viewer.get("/api/users").status_code == 403
    assert viewer.post(
        "/api/knowledge/ingest",
        files={"file": ("a.md", b"5.3 test", "text/markdown")},
        data={"meta": '{"doc_id":"x"}'},
    ).status_code == 403

    disabled = auth_client.patch(f"/api/users/{viewer_id}", json={"active": False})
    assert disabled.status_code == 200
    assert viewer.get("/api/auth/me").status_code == 401
    assert TestClient(app).post(
        "/api/auth/login", json={"username": "viewer1", "password": "viewer-pass"}
    ).status_code == 401


def test_last_admin_cannot_be_demoted(auth_client):
    me = auth_client.get("/api/auth/me").json()["user"]
    response = auth_client.patch(f"/api/users/{me['id']}", json={"role": "viewer"})
    assert response.status_code == 422
    assert "管理员" in response.json()["detail"]


def test_logout_clears_session(auth_client):
    assert auth_client.post("/api/auth/logout").status_code == 200
    assert auth_client.get("/api/auth/me").status_code == 401
