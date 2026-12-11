from app.knowledge.ingest import KnowledgeService
from app.knowledge.store import KnowledgeStore


class FakeEmbedder:
    """Deterministic topic vectors: semantically similar terms share a dimension."""

    TOPICS = (
        ("结构长度", "面到面", "L280"),
        ("热处理", "正火", "回火"),
        ("无损", "NDT", "探伤"),
        ("粗糙度", "光洁度", "Ra"),
    )

    def embed(self, texts):
        vectors = []
        for text in texts:
            vector = [0.0] * len(self.TOPICS)
            for index, words in enumerate(self.TOPICS):
                if any(word in text for word in words):
                    vector[index] = 1.0
            if not any(vector):
                vector = [0.01] * len(self.TOPICS)
            vectors.append(vector)
        return vectors


def meta(doc_id, *, sensitivity="public", standard="TEST/HYBRID 001"):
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
        "tags": [],
    }


def service(tmp_path, embedder=None):
    store = KnowledgeStore(tmp_path / "knowledge.db")
    return KnowledgeService(store, tmp_path / "files", embedder=embedder)


def test_semantic_query_hits_when_lexical_misses(tmp_path):
    svc = service(tmp_path, FakeEmbedder())
    svc.ingest(
        "a.md",
        "6.2 密封面粗糙度\n密封面 Ra 0.4-0.8，需研磨。".encode(),
        meta("rough-1"),
    )
    hits = svc.search("表面光洁度有什么要求", k=5)
    assert hits and hits[0]["doc_id"] == "rough-1"
    assert hits[0]["clause"] == "6.2"


def test_lexical_only_when_no_embedder(tmp_path):
    svc = service(tmp_path)
    svc.ingest(
        "a.md",
        "6.2 密封面粗糙度\n密封面 Ra 0.4-0.8，需研磨。".encode(),
        meta("rough-2"),
    )
    assert svc.search("表面光洁度有什么要求", k=5) == []


def test_hybrid_fuses_duplicate_hits(tmp_path):
    svc = service(tmp_path, FakeEmbedder())
    svc.ingest(
        "a.md",
        "6.2 密封面粗糙度\n密封面 Ra 0.4-0.8，需研磨。".encode(),
        meta("rough-3"),
    )
    hits = svc.search("密封面粗糙度", k=5)
    assert len(hits) == 1
    assert hits[0]["doc_id"] == "rough-3"


def test_public_hybrid_search_hides_internal(tmp_path):
    svc = service(tmp_path, FakeEmbedder())
    svc.ingest(
        "a.md",
        "6.2 密封面粗糙度\n内部控制值 Ra 0.2。".encode(),
        meta("rough-internal", sensitivity="internal"),
    )
    assert svc.search("表面光洁度", k=5) == []
    assert svc.search("表面光洁度", k=5, public_only=False)


def test_rebuild_vectors_backfills_existing_docs(tmp_path):
    store = KnowledgeStore(tmp_path / "knowledge.db")
    plain = KnowledgeService(store, tmp_path / "files")
    plain.ingest(
        "a.md",
        "6.2 密封面粗糙度\n密封面 Ra 0.4-0.8。".encode(),
        meta("rough-4"),
    )
    hybrid = KnowledgeService(store, tmp_path / "files", embedder=FakeEmbedder())
    assert hybrid.search("表面光洁度", k=5) == []
    assert hybrid.rebuild_vectors() >= 1
    hits = hybrid.search("表面光洁度", k=5)
    assert hits and hits[0]["doc_id"] == "rough-4"


def test_embedder_failure_falls_back_to_lexical(tmp_path):
    class BrokenEmbedder:
        def embed(self, texts):
            raise RuntimeError("embedding endpoint down")

    svc = service(tmp_path, BrokenEmbedder())
    svc.ingest(
        "a.md",
        "6.2 密封面粗糙度\n密封面 Ra 0.4-0.8。".encode(),
        meta("rough-5"),
    )
    hits = svc.search("密封面粗糙度", k=5)
    assert hits and hits[0]["doc_id"] == "rough-5"
