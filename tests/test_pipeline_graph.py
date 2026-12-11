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
