from langgraph.types import Command
from app.agent.runs.review_graph import build_review_graph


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
