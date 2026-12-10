from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, TypedDict

from langgraph.graph import END, StateGraph

from app.agent.events import event
from app.engine.extract import ExtractionResult
from app.params import CheckItem, DrawingData, ProcessResult


class IntakeState(TypedDict, total=False):
    job_id: str
    run_id: str
    pdf_path: str
    page_png: str
    extraction: dict
    confidence: dict
    evidence: dict
    warnings: list
    checks: list
    process: dict
    events: list[dict]
    stage: str
    progress: int
    error: str | None


@dataclass
class IntakeTools:
    convert: Callable[[str], Path]
    extract: Callable[[Path], ExtractionResult]
    check: Callable[[DrawingData], list[CheckItem]]
    process: Callable[[DrawingData], ProcessResult]


def _with_event(state: dict, stage: str, title: str, body: str = "") -> list[dict]:
    events = list(state.get("events", []))
    events.append(
        event(
            seq=len(events) + 1,
            run_id=state.get("run_id", ""),
            stage=stage,
            type="stage",
            title=title,
            body=body,
        ).model_dump()
    )
    return events


def build_intake_graph(tools: IntakeTools, checkpointer):
    graph = StateGraph(IntakeState)

    def convert(state: dict) -> dict:
        png = tools.convert(state["pdf_path"])
        return {
            "stage": "convert",
            "progress": 25,
            "page_png": str(png),
            "events": _with_event(state, "convert", "PDF 转 PNG"),
        }

    def extract(state: dict) -> dict:
        result = tools.extract(Path(state["page_png"]))
        return {
            "stage": "extract",
            "progress": 50,
            "extraction": result.drawing_data.model_dump(),
            "confidence": result.confidence,
            "evidence": result.evidence,
            "warnings": result.warnings,
            "events": _with_event(state, "extract", "抽取图纸信息"),
        }

    def check(state: dict) -> dict:
        drawing = DrawingData.model_validate(state["extraction"])
        checks = tools.check(drawing)
        return {
            "stage": "checks",
            "progress": 75,
            "checks": [item.model_dump() for item in checks],
            "events": _with_event(state, "checks", "规则检查"),
        }

    def process(state: dict) -> dict:
        drawing = DrawingData.model_validate(state["extraction"])
        result = tools.process(drawing)
        return {
            "stage": "process",
            "progress": 100,
            "process": result.model_dump(),
            "events": _with_event(state, "process", "工艺路线匹配"),
        }

    graph.add_node("convert", convert)
    graph.add_node("extract", extract)
    graph.add_node("checks", check)
    graph.add_node("process", process)
    graph.set_entry_point("convert")
    graph.add_edge("convert", "extract")
    graph.add_edge("extract", "checks")
    graph.add_edge("checks", "process")
    graph.add_edge("process", END)
    return graph.compile(checkpointer=checkpointer)
