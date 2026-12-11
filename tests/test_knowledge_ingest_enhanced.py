import pytest
from fastapi.testclient import TestClient

import app.server as server
from app.knowledge.ingest import KnowledgeError, KnowledgeService
from app.knowledge.store import KnowledgeStore


def meta(doc_id="dup-1"):
    return {
        "doc_id": doc_id,
        "title": "测试规范",
        "standard": "TEST/DUP 001",
        "version": "2026",
        "effective_date": "2026-01-01",
        "source": "test",
        "sensitivity": "public",
        "language": "zh",
        "kind": "standard",
        "tags": ["结构长度"],
    }


@pytest.fixture
def service(tmp_path):
    store = KnowledgeStore(tmp_path / "knowledge.db")
    return KnowledgeService(store, tmp_path / "files")


DATA = "5.3 结构长度\nDN150 闸阀按短系列，L280。".encode()


def test_duplicate_content_rejected(service):
    service.ingest("a.md", DATA, meta())
    with pytest.raises(KnowledgeError, match="duplicate"):
        service.ingest("a.md", DATA, meta())


def test_force_reingest_overwrites(service):
    service.ingest("a.md", DATA, meta())
    doc = service.ingest("a.md", DATA, meta(), force=True)
    assert doc["doc_id"] == "dup-1"
    assert service.store.count_docs() == 1


def test_list_docs_paginates_and_filters(service):
    service.ingest("a.md", DATA, meta("page-1"))
    service.ingest("b.md", "6.1 压力试验\n壳体 1.5 PN。".encode(), meta("page-2"))
    service.ingest("c.md", "7.1 标志\n铭牌应标注流向。".encode(), meta("page-3"))

    page = service.list_docs(offset=0, limit=2)
    assert len(page) == 2
    rest = service.list_docs(offset=2, limit=2)
    assert len(rest) == 1
    assert {doc["doc_id"] for doc in page} | {doc["doc_id"] for doc in rest} == {
        "page-1",
        "page-2",
        "page-3",
    }

    filtered = service.list_docs(query="压力试验")
    assert [doc["doc_id"] for doc in filtered] == ["page-2"]


def test_rebuild_endpoint_requires_admin(monkeypatch):
    monkeypatch.setattr(server, "ADMIN_TOKEN", "secret")
    client = TestClient(server.app)
    assert client.post("/api/knowledge/rebuild").status_code == 401
    response = client.post(
        "/api/knowledge/rebuild", headers={"X-Admin-Token": "secret"}
    )
    assert response.status_code == 200
    assert response.json()["docs"] >= 1


def test_docs_endpoint_supports_paging(monkeypatch):
    client = TestClient(server.app)
    response = client.get("/api/knowledge/docs?offset=0&limit=2")
    assert response.status_code == 200
    assert len(response.json()) <= 2
