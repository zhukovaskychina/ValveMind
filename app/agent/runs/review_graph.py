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


_REF_QUERIES = {
    "heat": "WCB 热处理 正火 回火",
    "ndt": "无损检测 NDT RT 抽检比例",
    "ra": "密封面 粗糙度 Ra",
}


def _ref_kind(item: dict) -> str | None:
    key = str(item.get("key", ""))
    if key in _REF_QUERIES:
        return key
    label = str(item.get("label", ""))
    if "热处理" in label:
        return "heat"
    if "NDT" in label.upper() or "无损" in label:
        return "ndt"
    if "粗糙度" in label:
        return "ra"
    return None


def _knowledge_refs(item: dict, knowledge) -> list[dict]:
    kind = _ref_kind(item)
    if knowledge is None or kind is None:
        return []
    try:
        hits = knowledge.search(_REF_QUERIES[kind], k=3, public_only=True) or []
    except Exception:
        return []
    return [
        {
            "standard": hit.get("standard", ""),
            "clause": hit.get("clause", ""),
            "version": hit.get("version", ""),
            "title": hit.get("title", ""),
            "excerpt": hit.get("excerpt") or hit.get("text", ""),
        }
        for hit in hits
    ]


def build_review_graph(checkpointer, knowledge=None):
    if checkpointer is None:
        checkpointer = InMemorySaver()

    graph = StateGraph(ReviewState)

    def review(state: dict) -> dict:
        missing = []
        for item in state.get("missing", []):
            item = dict(item)
            item["knowledge_refs"] = _knowledge_refs(item, knowledge)
            missing.append(item)
        answer = interrupt(
            {
                "missing": missing,
                "route": state.get("route", []),
            }
        )
        return {"payload": answer, "missing": missing}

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
