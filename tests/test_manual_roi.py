import json
from pathlib import Path

import pymupdf
import pytest
from pydantic import ValidationError

from app.engine.cfd.geometry import build_geometry
from app.params import AnalyzeRequest, Roi


def request() -> AnalyzeRequest:
    return AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )


def test_roi_rejects_inverted_or_out_of_range():
    with pytest.raises(ValidationError):
        Roi(x0=0.6, y0=0.4, x1=0.3, y1=0.5)
    with pytest.raises(ValidationError):
        Roi(x0=-0.1, y0=0.4, x1=0.3, y1=0.5)


def test_manual_roi_builds_geometry_from_selection():
    req = request()
    roi = Roi(x0=0.3, y0=0.4, x1=0.6, y1=0.5)
    geometry = build_geometry(
        req.drawing_data.valve,
        req.conditions,
        drawing_path=Path("app/demo/sample.pdf"),
        roi=roi,
    )
    doc = pymupdf.open("app/demo/sample.pdf")
    rect = doc[0].rect
    doc.close()
    scale = 280 / ((roi.x1 - roi.x0) * rect.width)
    expected_bore = (roi.y1 - roi.y0) * rect.height * scale
    assert geometry.source == "manual"
    assert geometry.params["contour_bore_mm"] == pytest.approx(expected_bore)
    assert any("框选" in item for item in geometry.assumptions)


def test_pipeline_applies_run_roi(tmp_path, monkeypatch):
    from app.agent.runs.pipeline import build_full_pipeline
    from app.jobs.store import JobStore

    monkeypatch.setenv("VALVEMIND_FAKE_PIPELINE", "1")
    store = JobStore(tmp_path / "jobs.db")
    req = request()
    job_id = store.create(req.model_dump_json(), None)
    graph = build_full_pipeline(store, tmp_path / "jobs")
    out = graph.invoke(
        {
            "job_id": job_id,
            "run_id": "r-roi",
            "pdf_path": "app/demo/sample.pdf",
            "request": req.model_dump(mode="json"),
            "params": {"roi": {"x0": 0.3, "y0": 0.4, "x1": 0.6, "y1": 0.5}},
            "events": [],
        }
    )
    assert out["report"]["cfd"]["geometry"]["source"] == "manual"
    assert out["report"]["inputs"]["roi"]["x0"] == 0.3
