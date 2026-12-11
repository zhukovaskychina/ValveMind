from fastapi.testclient import TestClient

import app.server as server

HIT = {
    "standard": "GB/T 12234-2019",
    "clause": "5.3",
    "version": "2019",
    "effective_date": "2020-07-01",
    "title": "钢制闸阀",
    "excerpt": "WCB 阀体应进行正火或回火处理。",
    "doc_id": "doc-1",
    "chunk_id": 1,
}


class FakeClient:
    def __init__(self, text):
        self.text = text

    def chat(self, messages):
        return self.text


def _client():
    return TestClient(server.app)


def test_answer_without_hits_says_not_found(monkeypatch):
    monkeypatch.setattr(server.knowledge, "search", lambda *a, **k: [])
    response = _client().post("/api/knowledge/answer", json={"query": "不存在的条款 9.9"})
    assert response.status_code == 200
    body = response.json()
    assert "未收录" in body["answer"]
    assert body["hits"] == []
    assert body["grounded"] is True


def test_answer_falls_back_to_template_without_llm(monkeypatch):
    monkeypatch.setattr(server.knowledge, "search", lambda *a, **k: [HIT])
    monkeypatch.setattr(server, "build_client_from_env", lambda: None)
    body = _client().post(
        "/api/knowledge/answer", json={"query": "WCB 热处理怎么说？"}
    ).json()
    assert "GB/T 12234-2019 §5.3" in body["answer"]
    assert body["grounded"] is True
    assert body["hits"]


def test_answer_rejects_ungrounded_llm_text(monkeypatch):
    monkeypatch.setattr(server.knowledge, "search", lambda *a, **k: [HIT])
    monkeypatch.setattr(
        server, "build_client_from_env", lambda: FakeClient("按 GB/T 12234 §9.9 执行。")
    )
    body = _client().post(
        "/api/knowledge/answer", json={"query": "WCB 热处理怎么说？"}
    ).json()
    assert "§9.9" not in body["answer"]
    assert "§5.3" in body["answer"]
    assert body["grounded"] is True


def test_answer_keeps_grounded_llm_text(monkeypatch):
    monkeypatch.setattr(server.knowledge, "search", lambda *a, **k: [HIT])
    text = "按 GB/T 12234-2019 §5.3，WCB 阀体需正火或回火。"
    monkeypatch.setattr(server, "build_client_from_env", lambda: FakeClient(text))
    body = _client().post(
        "/api/knowledge/answer", json={"query": "WCB 热处理怎么说？"}
    ).json()
    assert body["answer"] == text
    assert body["grounded"] is True


def test_answer_internal_search_requires_admin(monkeypatch):
    monkeypatch.setattr(server, "ADMIN_TOKEN", "secret")
    response = _client().post(
        "/api/knowledge/answer",
        json={"query": "WCB 热处理", "public_only": False},
    )
    assert response.status_code == 401
