from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from app.agent.runs.cfd_graph import build_cfd_graph
from app.agent.runs.factory import (
    build_cfd_tools,
    build_intake_tools,
    fake_pipeline_enabled,
)
from app.agent.runs.intake_graph import build_intake_graph
from app.jobs.store import JobStore
from app.params import AnalyzeRequest, Conditions, DrawingData, Roi


def _apply_params(
    request: AnalyzeRequest, params: dict | None
) -> AnalyzeRequest:
    if not params:
        return request
    conditions = request.conditions.model_copy(
        update={key: value for key, value in params.items() if key in Conditions.model_fields}
    )
    valve_updates = {
        key: params[key] for key in ("dn", "pn", "opening_pct") if key in params
    }
    drawing = request.drawing_data
    if valve_updates:
        drawing = drawing.model_copy(
            update={"valve": drawing.valve.model_copy(update=valve_updates)}
        )
    updates = {"conditions": conditions, "drawing_data": drawing}
    if "roi" in params:
        raw = params["roi"]
        updates["roi"] = Roi.model_validate(raw) if raw is not None else None
    return request.model_copy(update=updates)


class PipelineGraph:
    def __init__(
        self,
        store: JobStore,
        output_dir: str | Path,
        cancel_check: Callable[[str], bool] | None = None,
    ):
        self.store = store
        self.output_dir = Path(output_dir)
        self.cancel_check = cancel_check

    def invoke(self, state: dict, config: dict | None = None) -> dict:
        job_id = state["job_id"]
        run_id = state["run_id"]
        job = self.store.get(job_id)
        request = state.get("request")
        if request is None:
            request = json.loads(job.request_json)
        request = AnalyzeRequest.model_validate(request)
        request = _apply_params(request, state.get("params"))
        pdf_path = state.get("pdf_path") or (job.file_path if job else None)
        if not pdf_path:
            raise ValueError(f"job {job_id} has no drawing pdf")

        out_dir = self.output_dir / job_id / run_id
        out_dir.mkdir(parents=True, exist_ok=True)
        events = list(state.get("events", []))

        intake_graph = build_intake_graph(build_intake_tools(request, out_dir), None)
        intake_state = intake_graph.invoke(
            {
                "job_id": job_id,
                "run_id": run_id,
                "pdf_path": str(pdf_path),
                "events": events,
            },
            config,
        )

        extraction = intake_state.get("extraction")
        if extraction:
            request = request.model_copy(
                update={"drawing_data": DrawingData.model_validate(extraction)}
            )

        cfd_tools = build_cfd_tools(
            request,
            intake_state,
            out_dir,
            fake=fake_pipeline_enabled(),
            drawing_path=pdf_path,
            cancel_check=(
                (lambda: self.cancel_check(run_id)) if self.cancel_check else None
            ),
        )
        cfd_graph = build_cfd_graph(cfd_tools, None)
        cfd_state = cfd_graph.invoke(
            {
                "job_id": job_id,
                "run_id": run_id,
                "params": {
                    "opening_pct": request.drawing_data.valve.opening_pct,
                    "mesh_level": request.conditions.mesh_level,
                },
                "conditions": request.conditions,
                "intake": intake_state,
                "base_dir": str(self.output_dir),
                "events": intake_state.get("events", []),
            },
            config,
        )

        merged = []
        for item in cfd_state.get("events", []):
            item = dict(item)
            item["seq"] = len(merged) + 1
            merged.append(item)

        report = cfd_state.get("report", {})
        report_path = out_dir / "report.json"
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return {
            **cfd_state,
            "intake": intake_state,
            "report": report,
            "events": merged,
            "stage": "done",
            "result_path": str(report_path),
        }


def build_full_pipeline(
    store: JobStore,
    output_dir: str | Path,
    cancel_check: Callable[[str], bool] | None = None,
) -> PipelineGraph:
    return PipelineGraph(store, output_dir, cancel_check=cancel_check)
