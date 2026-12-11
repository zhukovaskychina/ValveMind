from __future__ import annotations

import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth import AuthStore
from app.knowledge.ingest import KnowledgeError, KnowledgeService, chunk_text, validate_meta
from app.knowledge.store import KnowledgeStore
from app.server import app


def meta(doc_id: str, *, sensitivity: str = "public", standard: str = "TEST/QA 001") -> dict:
    return {
        "doc_id": doc_id,
        "title": "测试规范",
        "standard": standard,
        "version": "2026",
        "effective_date": "2026-01-01",
        "source": "test",
        "sensitivity": sensitivity,
        "language": "zh",
        "kind": "standard",
        "tags": ["结构长度", "闸阀"],
    }


@pytest.fixture
def service(tmp_path):
    store = KnowledgeStore(tmp_path / "knowledge.db")
    svc = KnowledgeService(store, tmp_path / "files")
    yield svc
    store.close()


@pytest.fixture
def admin_client(tmp_path, monkeypatch):
    import app.server as server

    auth_store = AuthStore(tmp_path / "auth.db")
    auth_store.ensure_admin("admin", "test-pass")
    monkeypatch.setattr(server, "auth", auth_store)
    client = TestClient(app)
    response = client.post("/api/auth/login", json={"username": "admin", "password": "test-pass"})
    assert response.status_code == 200
    yield client
    auth_store.close()


def test_chunk_preserves_clause_number():
    chunks = chunk_text("5.3 结构长度\n\nDN150 闸阀结构长度按短系列，L280。")
    assert chunks[0]["clause"] == "5.3"
    assert "L280" in chunks[0]["text"]


def test_ingest_rejects_missing_sensitivity(service):
    bad = meta("bad-1")
    bad.pop("sensitivity")
    with pytest.raises(KnowledgeError, match="sensitivity"):
        service.ingest("a.md", b"5.3 \xe7\xbb\x93\xe6\x9e\x84\xe9\x95\xbf\xe5\xba\xa6", bad)


def test_search_returns_citation(service):
    service.ingest(
        "a.md",
        "5.3 结构长度\n\nDN150 闸阀结构长度按短系列，L280。".encode(),
        meta("doc-1"),
    )
    hits = service.search("结构长度", k=5, public_only=True)
    assert hits
    hit = hits[0]
    assert hit["doc_id"] == "doc-1"
    assert hit["clause"] == "5.3"
    assert hit["standard"] == "TEST/QA 001"
    assert hit["version"] == "2026"


def test_public_only_filters_internal_docs(service):
    service.ingest("public.md", "5.3 结构长度\nL280".encode(), meta("public-1"))
    service.ingest(
        "internal.md",
        "5.3 结构长度\nL280 内部版本".encode(),
        meta("internal-1", sensitivity="internal"),
    )
    public_hits = service.search("结构长度", k=10, public_only=True)
    all_hits = service.search("结构长度", k=10, public_only=False)
    assert {hit["doc_id"] for hit in public_hits} == {"public-1"}
    assert {hit["doc_id"] for hit in all_hits} == {"public-1", "internal-1"}


def test_concurrent_reads_are_safe(service):
    from concurrent.futures import ThreadPoolExecutor

    service.ingest("a.md", "5.3 结构长度\nL280".encode(), meta("concurrent-1"))
    with ThreadPoolExecutor(max_workers=8) as pool:
        docs = list(pool.map(lambda _: service.get_doc("concurrent-1"), range(24)))
        listings = list(pool.map(lambda _: service.list_docs(), range(8)))
        hits = list(pool.map(lambda _: service.search("结构长度", k=5), range(8)))
    assert all(doc and doc["doc_id"] == "concurrent-1" for doc in docs)
    assert all(listing for listing in listings)
    assert all(hit and hit[0]["doc_id"] == "concurrent-1" for hit in hits)


def test_ingest_and_delete_doc(service):
    service.ingest("a.md", "6.1 压力试验\n壳体 1.5 PN".encode(), meta("delete-1"))
    assert service.get_doc("delete-1") is not None
    assert service.delete_doc("delete-1") is True
    assert service.get_doc("delete-1") is None
    assert service.delete_doc("delete-1") is False


def test_api_ingest_search_and_delete(admin_client):
    doc_id = f"api-{uuid4().hex[:10]}"
    client = admin_client
    text = "5.3 结构长度\n\nDN150 闸阀结构长度按短系列，L280。".encode()
    response = client.post(
        "/api/knowledge/ingest",
        files={"file": ("api.md", text, "text/markdown")},
        data={"meta": json.dumps(meta(doc_id), ensure_ascii=False)},
    )
    assert response.status_code == 201
    assert response.json()["doc"]["doc_id"] == doc_id
    try:
        response = client.post("/api/knowledge/search", json={"query": "结构长度", "k": 10})
        assert response.status_code == 200
        assert doc_id in {hit["doc_id"] for hit in response.json()["hits"]}
    finally:
        assert client.delete(f"/api/knowledge/docs/{doc_id}").status_code == 200


def test_api_rejects_missing_sensitivity(admin_client):
    bad = meta(f"bad-{uuid4().hex[:8]}")
    bad.pop("sensitivity")
    response = admin_client.post(
        "/api/knowledge/ingest",
        files={"file": ("bad.md", b"5.3 test", "text/markdown")},
        data={"meta": json.dumps(bad, ensure_ascii=False)},
    )
    assert response.status_code == 422
    assert "sensitivity" in response.json()["detail"]


def test_api_search_rejects_empty_query():
    response = TestClient(app).post("/api/knowledge/search", json={"query": "  "})
    assert response.status_code == 422


def test_admin_status_and_protected_ingest(tmp_path, monkeypatch):
    import app.server as server

    auth_store = AuthStore(tmp_path / "auth.db")
    auth_store.ensure_admin("admin", "test-pass")
    monkeypatch.setattr(server, "auth", auth_store)
    anon = TestClient(app)
    assert anon.get("/api/knowledge/admin/status").json() == {
        "required": True,
        "authenticated": False,
        "role": None,
    }

    admin = TestClient(app)
    assert admin.post(
        "/api/auth/login", json={"username": "admin", "password": "test-pass"}
    ).status_code == 200
    status = admin.get("/api/knowledge/admin/status").json()
    assert status["authenticated"] is True
    assert status["role"] == "admin"

    doc_id = f"admin-{uuid4().hex[:8]}"
    payload = {
        "files": {"file": ("admin.md", "5.3 结构长度\nL280".encode(), "text/markdown")},
        "data": {"meta": json.dumps(meta(doc_id), ensure_ascii=False)},
    }
    assert anon.post("/api/knowledge/ingest", **payload).status_code == 401
    assert admin.post("/api/knowledge/ingest", **payload).status_code == 201
    assert admin.delete(f"/api/knowledge/docs/{doc_id}").status_code == 200
    auth_store.close()


def test_validate_meta_normalizes_tags():
    normalized = validate_meta({**meta("tags-1"), "tags": "结构长度, 闸阀"})
    assert normalized["tags"] == ["结构长度", "闸阀"]
