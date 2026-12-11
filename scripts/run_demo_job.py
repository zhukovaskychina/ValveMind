from __future__ import annotations

import json
import time
from pathlib import Path

from app.agent.runs.cfd_graph import build_cfd_graph
from app.agent.runs.factory import build_cfd_tools, build_intake_tools, fake_pipeline_enabled
from app.agent.runs.intake_graph import build_intake_graph
from app.params import AnalyzeRequest, Report
from app.ui_schema import to_ui_report

ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = ROOT / "app" / "demo"
OUT_DIR = ROOT / "outputs" / "jobs" / "demo"
RHO_WATER = 998.2


def run_demo(params_path: Path = DEMO_DIR / "sample_params.json") -> dict:
    request = AnalyzeRequest.model_validate_json(params_path.read_text(encoding="utf-8"))
    pdf_path = DEMO_DIR / "sample.pdf"
    fake = fake_pipeline_enabled()
    started = time.monotonic()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    intake_tools = build_intake_tools(request, OUT_DIR)
    intake_graph = build_intake_graph(intake_tools, checkpointer=None)
    intake_state = intake_graph.invoke(
        {"job_id": "demo", "run_id": "intake", "pdf_path": str(pdf_path), "events": []}
    )

    conditions = request.conditions
    valve = request.drawing_data.valve
    cfd_tools = build_cfd_tools(
        request, intake_state, OUT_DIR, fake=fake, drawing_path=pdf_path
    )
    cfd_graph = build_cfd_graph(cfd_tools, checkpointer=None)
    cfd_state = cfd_graph.invoke(
        {
            "job_id": "demo",
            "run_id": "cfd",
            "params": {"opening_pct": valve.opening_pct},
            "conditions": conditions,
            "events": [],
        }
    )

    report = Report.model_validate(cfd_state["report"])
    report_path = OUT_DIR / "report.json"
    report_path.write_text(
        json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ui_path = OUT_DIR / "ui_report.json"
    ui_path.write_text(
        json.dumps(
            to_ui_report(report, job={"id": "demo", "title": "合成样例"}),
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "report": str(report_path),
        "ui_report": str(ui_path),
        "fake": fake,
        "verdict": report.cfd.verdict.hydraulic_feasible,
        "dp_kpa": report.cfd.results.dp_kpa,
        "mesh_cells": report.cfd.mesh.cells,
        "iterations": report.cfd.solver.iterations,
        "duration_s": round(time.monotonic() - started, 2),
    }


def main() -> None:
    result = run_demo()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
