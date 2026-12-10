from __future__ import annotations

from datetime import datetime, timezone
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import interrupt


class ReviewState(TypedDict, total=False):
    job_id: str
    run_id: str
    missing: list[dict]
    route: list[dict]
    review: dict
    payload: dict


def build_review_graph(checkpointer):
    if checkpointer is None:
        checkpointer = InMemorySaver()

    graph = StateGraph(ReviewState)

    def review(state: dict) -> dict:
        answer = interrupt(
            {
                "missing": state.get("missing", []),
                "route": state.get("route", []),
            }
        )
        return {"payload": answer}

    def apply_review(state: dict) -> dict:
        payload = state.get("payload") or {}
        if not payload.get("ack"):
            raise ValueError("review acknowledgement required")
        filled = dict(payload.get("values") or {})
        route = [dict(row) for row in state.get("route", [])]
        for row in route:
            key = row.get("missingKey")
            if key in filled:
                row["status"] = "have"
                row["param"] = filled[key]
        review = {
            "status": "confirmed",
            "reviewer": payload.get("reviewer"),
            "confirmedAt": payload.get("confirmedAt")
            or datetime.now(timezone.utc).isoformat(),
            "note": payload.get("note", ""),
            "filled": filled,
        }
        return {"review": review, "route": route}

    graph.add_node("review", review)
    graph.add_node("apply_review", apply_review)
    graph.set_entry_point("review")
    graph.add_edge("review", "apply_review")
    graph.add_edge("apply_review", END)
    return graph.compile(checkpointer=checkpointer)
