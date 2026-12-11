from __future__ import annotations

from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class ConversationState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    job_id: str
    active_run_id: str | None
    intent: str | None
    params: dict
    pending: dict | None
    last_report: dict | None
    last_action: str | None
    knowledge_answer: str | None
    knowledge_hits: list[dict]
    events: list[dict]
    error: str | None
