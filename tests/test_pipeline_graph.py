from pathlib import Path

from app.agent.runs.pipeline import build_full_pipeline
from app.jobs.store import JobStore
from app.params import AnalyzeRequest


def test_pipeline_runs_intake_then_cfd_and_writes_report(tmp_path, monkeypatch):
    monkeypatch.setenv("VALVEMIND_FAKE_PIPELINE", "1")
    store = JobStore(tmp_path / "jobs.db")
    request = AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )
    job_id = store.create(request.model_dump_json(), None)
    graph = build_full_pipeline(store, tmp_path / "jobs")
    out = graph.invoke(
        {
            "job_id": job_id,
            "run_id": "r1",
            "pdf_path": "app/demo/sample.pdf",
            "request": request.model_dump(mode="json"),
            "events": [],
        }
    )
    assert out["stage"] == "done"
    assert out["report"]["cfd"]["solver"]["converged"] is True
    assert out["report"]["checks"]
    assert (tmp_path / "jobs" / job_id / "r1" / "report.json").exists()


def test_pipeline_stops_when_run_is_cancelled(tmp_path, monkeypatch):
    import pytest

    from app.engine.cfd.solver import SolverCancelled

    monkeypatch.setenv("VALVEMIND_FAKE_PIPELINE", "1")
    store = JobStore(tmp_path / "jobs.db")
    request = AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )
    job_id = store.create(request.model_dump_json(), None)
    graph = build_full_pipeline(
        store, tmp_path / "jobs", cancel_check=lambda run_id: True
    )
    with pytest.raises(SolverCancelled):
        graph.invoke(
            {
                "job_id": job_id,
                "run_id": "r-cancel",
                "pdf_path": "app/demo/sample.pdf",
                "request": request.model_dump(mode="json"),
                "events": [],
            }
        )
    assert not (tmp_path / "jobs" / job_id / "r-cancel" / "report.json").exists()


def test_pipeline_uses_intake_extraction_for_cfd(tmp_path, monkeypatch):
    from app.agent.runs import pipeline as pipeline_mod
    from app.agent.runs.intake_graph import IntakeTools
    from app.checks import run_checks
    from app.engine.extract import ExtractionResult
    from app.engine.process.engine import analyze_process

    monkeypatch.setenv("VALVEMIND_FAKE_PIPELINE", "1")
    store = JobStore(tmp_path / "jobs.db")
    request = AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )
    extracted = request.drawing_data.model_copy(
        update={
            "valve": request.drawing_data.valve.model_copy(
                update={"dn": 200, "face_to_face_mm": 330}
            )
        }
    )

    def fake_intake_tools(req, out_dir):
        return IntakeTools(
            convert=lambda pdf: Path(pdf),
            extract=lambda page: ExtractionResult(
                drawing_data=extracted,
                confidence={"valve.dn": 0.9},
                evidence={},
                warnings=["vlm fake"],
            ),
            check=run_checks,
            process=lambda drawing: analyze_process(drawing, req.process),
        )

    monkeypatch.setattr(pipeline_mod, "build_intake_tools", fake_intake_tools)
    job_id = store.create(request.model_dump_json(), None)
    graph = build_full_pipeline(store, tmp_path / "jobs")
    out = graph.invoke(
        {
            "job_id": job_id,
            "run_id": "r-vlm",
            "pdf_path": "app/demo/sample.pdf",
            "request": request.model_dump(mode="json"),
            "events": [],
        }
    )
    assert out["report"]["drawing"]["valve"]["dn"] == 200
    assert out["report"]["cfd"]["geometry"]["params"]["dn"] == 200
    assert out["report"]["extraction"]["warnings"] == ["vlm fake"]


def test_pipeline_applies_run_conditions(tmp_path, monkeypatch):
    monkeypatch.setenv("VALVEMIND_FAKE_PIPELINE", "1")
    store = JobStore(tmp_path / "jobs.db")
    request = AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )
    job_id = store.create(request.model_dump_json(), None)
    graph = build_full_pipeline(store, tmp_path / "jobs")
    out = graph.invoke(
        {
            "job_id": job_id,
            "run_id": "r2",
            "pdf_path": "app/demo/sample.pdf",
            "params": {"opening_pct": 50},
            "events": [],
        }
    )
    results = out["report"]["cfd"]["results"]
    assert out["report"]["cfd"]["geometry"]["params"]["gap_mm"] > 0
    assert results["kv_100pct_available"] is False
