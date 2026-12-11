import pytest

from app.knowledge.ingest import KnowledgeService
from app.knowledge.seed import seed_demo
from app.knowledge.store import KnowledgeStore

GOLDEN = [
    ("DN150 闸阀结构长度怎么选", "kb-12234-5-3", "5.3"),
    ("WCB 阀体材料与压力等级", "kb-12234-4-2", "4.2"),
    ("壳体强度试验压力多少", "kb-13927-6-1", "6.1"),
    ("铭牌要标哪些信息", "kb-12220-7-1", "7.1"),
    ("WCB 热处理正火回火", "rule-r07", "R-07"),
    ("焊缝无损检测 RT 抽检比例", "rule-r09", "R-09"),
    ("密封面粗糙度 Ra 要求", "rule-r11", "R-11"),
    ("13Cr 密封面堆焊要求", "kb-12234-6-2", "6.2"),
]


@pytest.fixture
def service(tmp_path):
    store = KnowledgeStore(tmp_path / "knowledge.db")
    seed_demo(store)
    return KnowledgeService(store, tmp_path / "files")


@pytest.mark.parametrize("query,doc_id,clause", GOLDEN)
def test_golden_query_hits_expected_clause(service, query, doc_id, clause):
    hits = service.search(query, k=5, public_only=True)
    top = [(hit["doc_id"], hit["clause"]) for hit in hits[:3]]
    assert (doc_id, clause) in top, top


def test_public_eval_never_returns_internal(service):
    meta = {
        "doc_id": "internal-eval",
        "title": "内控规范",
        "standard": "TEST/INTERNAL 001",
        "version": "2026",
        "effective_date": "2026-01-01",
        "source": "test",
        "sensitivity": "internal",
        "language": "zh",
        "kind": "standard",
        "tags": ["铭牌"],
    }
    service.ingest(
        "a.md", "7.1 铭牌\n内部铭牌模板不得外发。".encode(), meta
    )
    hits = service.search("铭牌要标哪些信息", k=10, public_only=True)
    assert "internal-eval" not in {hit["doc_id"] for hit in hits}
