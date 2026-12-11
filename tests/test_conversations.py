from fastapi.testclient import TestClient

import app.server as server
from app.conversations.store import ConversationStore
from tests.test_audit import FakeAuth

ENGINEER = {
    "id": 2,
    "username": "engineer",
    "role": "engineer",
    "active": True,
    "created_at": "2026-01-01",
    "last_login_at": None,
}
OTHER = {**ENGINEER, "id": 3, "username": "other"}


def test_store_roundtrip(tmp_path):
    store = ConversationStore(tmp_path / "conv.db")
    conv = store.create(owner_id=1, title="DN150 图纸")
    store.append_message(conv["id"], "user", "这张图有什么问题？")
    store.append_message(conv["id"], "assistant", "先说结论。")

    listed = store.list(owner_id=1)
    assert [item["id"] for item in listed] == [conv["id"]]
    assert listed[0]["message_count"] == 2

    detail = store.get(conv["id"], owner_id=1)
    assert detail["title"] == "DN150 图纸"
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert store.get(conv["id"], owner_id=2) is None


def test_delete_removes_messages(tmp_path):
    store = ConversationStore(tmp_path / "conv.db")
    conv = store.create(owner_id=1)
    store.append_message(conv["id"], "user", "你好")
    assert store.delete(conv["id"]) is True
    assert store.get(conv["id"]) is None
    assert store.delete(conv["id"]) is False


def test_append_to_missing_conversation_returns_none(tmp_path):
    store = ConversationStore(tmp_path / "conv.db")
    assert store.append_message("missing", "user", "你好") is None


def test_conversation_api_requires_login(monkeypatch, tmp_path):
    monkeypatch.setattr(
        server, "conversations", ConversationStore(tmp_path / "conv.db")
    )
    assert TestClient(server.app).get("/api/conversations").status_code == 401


def test_conversation_api_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setattr(
        server, "conversations", ConversationStore(tmp_path / "conv.db")
    )
    monkeypatch.setattr(server, "auth", FakeAuth(ENGINEER))
    client = TestClient(server.app)
    assert (
        client.post(
            "/api/auth/login", json={"username": "engineer", "password": "good"}
        ).status_code
        == 200
    )

    created = client.post("/api/conversations", json={"title": "新对话"})
    assert created.status_code == 201
    conv_id = created.json()["id"]

    appended = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"role": "user", "text": "这张图有什么问题？"},
    )
    assert appended.status_code == 200
    assert appended.json()["message_count"] == 1

    listed = client.get("/api/conversations").json()["conversations"]
    assert [item["id"] for item in listed] == [conv_id]

    detail = client.get(f"/api/conversations/{conv_id}").json()
    assert detail["messages"][0]["text"] == "这张图有什么问题？"


def test_other_user_cannot_read_conversation(monkeypatch, tmp_path):
    store = ConversationStore(tmp_path / "conv.db")
    conv = store.create(owner_id=ENGINEER["id"])
    monkeypatch.setattr(server, "conversations", store)
    monkeypatch.setattr(server, "auth", FakeAuth(OTHER))
    client = TestClient(server.app)
    client.post("/api/auth/login", json={"username": "other", "password": "good"})

    assert client.get(f"/api/conversations/{conv['id']}").status_code == 404
    assert client.get("/api/conversations").json()["conversations"] == []
