from langgraph.types import Command
from app.agent.runs.review_graph import build_review_graph


class FakeKnowledge:
    def search(self, query, filters=None, k=6, public_only=True):
        return [
            {
                "standard": "GB/T 12234-2019",
                "clause": "5.3",
                "version": "2019",
                "title": "钢制闸阀",
                "excerpt": "WCB 阀体应进行正火或回火处理。",
                "doc_id": "doc-1",
            }
        ]


def _interrupted_missing(graph, config, missing):
    graph.invoke(
        {"job_id": "j", "run_id": "r", "missing": missing, "route": [], "review": {}},
        config,
    )
    return {
        item["key"]: item.get("knowledge_refs", [])
        for item in graph.get_state(config).interrupts[0].value["missing"]
    }


def test_review_items_get_knowledge_refs():
    graph = build_review_graph(checkpointer=None, knowledge=FakeKnowledge())
    refs = _interrupted_missing(
        graph,
        {"configurable": {"thread_id": "refs-1"}},
        [
            {"key": "heat", "label": "热处理制度"},
            {"key": "other", "label": "其他信息"},
        ],
    )
    assert refs["heat"][0]["clause"] == "5.3"
    assert refs["other"] == []


def test_review_without_knowledge_has_empty_refs():
    graph = build_review_graph(checkpointer=None)
    refs = _interrupted_missing(
        graph,
        {"configurable": {"thread_id": "refs-2"}},
        [{"key": "heat", "label": "热处理制度"}],
    )
    assert refs["heat"] == []


def test_review_interrupts_with_missing():
    graph = build_review_graph(checkpointer=None)
    config = {"configurable": {"thread_id": "review-1"}}
    graph.invoke({"job_id": "j", "run_id": "r",
                  "missing": [{"key": "heat", "label": "热处理制度"}],
                  "route": [], "review": {}}, config)
    state = graph.get_state(config)
    assert state.interrupts
    assert state.interrupts[0].value["missing"][0]["key"] == "heat"


def test_review_resume_confirms():
    graph = build_review_graph(checkpointer=None)
    config = {"configurable": {"thread_id": "review-2"}}
    graph.invoke({"job_id": "j", "run_id": "r",
                  "missing": [{"key": "heat", "label": "热处理制度"}],
                  "route": [], "review": {}}, config)
    state = graph.invoke(
        Command(resume={"reviewer": "张工", "values": {"heat": "正火+回火"},
                        "note": "ok", "ack": True}),
        config,
    )
    assert state["review"]["status"] == "confirmed"
    assert state["review"]["reviewer"] == "张工"
    assert state["review"]["filled"]["heat"] == "正火+回火"
