from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class ConversationState(TypedDict):
    messages: Annotated[list, add_messages]
    job_id: str
    active_run_id: str | None
    intent: str | None
    pending: dict | None
    last_report: dict | None
    error: str | None


class RunState(TypedDict):
    job_id: str
    run_id: str
    kind: str
    stage: str
    progress: int
    params: dict
    drawing: dict
    extraction: dict
    checks: list[dict]
    process: dict
    cfd: dict
    report: dict
    events: Annotated[list[dict], operator.add]
    artifacts: dict
    error: str | None


class PlotState(TypedDict):
    job_id: str
    request: str
    data_manifest: dict
    script: str
    attempt: int
    stdout: str
    stderr: str
    image_path: str | None
    error: str | None
    explanation: str | None
