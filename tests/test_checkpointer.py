from pathlib import Path
from langgraph.graph import StateGraph, END
from app.agent.checkpointer import make_checkpointer


def test_checkpointer_round_trip(tmp_path: Path):
    checkpointer = make_checkpointer(tmp_path / "cp.sqlite")
    graph = StateGraph(dict)
    graph.add_node("inc", lambda s: {"value": s.get("value", 0) + 1})
    graph.set_entry_point("inc")
    graph.add_edge("inc", END)
    app = graph.compile(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "t1"}}
    app.invoke({"value": 0}, config)
    assert app.get_state(config).values["value"] == 1
