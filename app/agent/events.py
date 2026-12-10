from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EventType = Literal[
    "stage",
    "tool",
    "observation",
    "decision",
    "log",
    "progress",
    "interrupt",
    "artifact",
    "done",
    "failed",
    "cancelled",
]


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seq: int
    at: str
    run_id: str
    stage: str
    type: EventType
    title: str
    body: str = ""
    raw: list[str] = Field(default_factory=list)


def event(
    *,
    seq: int,
    run_id: str,
    stage: str,
    type: EventType,
    title: str,
    body: str = "",
    raw: list[str] | None = None,
    at: str | None = None,
) -> Event:
    return Event(
        seq=seq,
        at=at or datetime.now(timezone.utc).isoformat(),
        run_id=run_id,
        stage=stage,
        type=type,
        title=title,
        body=body,
        raw=raw or [],
    )
