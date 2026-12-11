import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.server import app

PARAMS = Path("app/demo/sample_params.json").read_text(encoding="utf-8")
PDF = Path("app/demo/sample.pdf").read_bytes()


def test_post_run_full_kind_runs_pipeline(monkeypatch):
    monkeypatch.setenv("VALVEMIND_FAKE_PIPELINE", "1")
    client = TestClient(app)
    job = client.post(
        "/api/jobs",
        files={"file": ("sample.pdf", PDF, "application/pdf")},
        data={"params": PARAMS},
    )
    assert job.status_code == 201
    job_id = job.json()["job_id"]

    run = client.post(f"/api/jobs/{job_id}/runs", json={"kind": "full", "params": {}})
    assert run.status_code == 200
    assert run.json()["run_id"]

    deadline = time.monotonic() + 30
    events = []
    while time.monotonic() < deadline:
        events = client.get(f"/api/jobs/{job_id}/events").json()
        if events and events[-1]["type"] in ("done", "failed"):
            break
        time.sleep(0.1)
    assert events[-1]["type"] == "done"

    result = client.get(f"/api/jobs/{job_id}/result")
    assert result.status_code == 200
    report = result.json()
    assert report["provenance"]["pipeline"] == "fake"
    assert report["cfd"]["solver"]["converged"] is True
