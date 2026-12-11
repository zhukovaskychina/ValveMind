from pathlib import Path

import app.server as server
from app.jobs.store import JobStore

from tests.test_job_access import OTHER, login_client


def create_real_job(client):
    pdf = Path("app/demo/sample.pdf").read_bytes()
    params = Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    response = client.post(
        "/api/jobs",
        files={"file": ("sample.pdf", pdf, "application/pdf")},
        data={"params": params},
    )
    assert response.status_code == 201
    return response.json()["job_id"]


def test_page_png_serves_rendered_drawing(monkeypatch, tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    monkeypatch.setattr(server, "store", store)
    monkeypatch.setattr(server, "OUTPUT_DIR", tmp_path / "jobs")
    client = login_client(monkeypatch, store, OTHER)
    job_id = create_real_job(client)

    response = client.get(f"/api/jobs/{job_id}/page.png")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")
    assert (tmp_path / "jobs" / job_id / "drawing" / "page.png").exists()


def test_page_png_requires_job_access(monkeypatch, tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    monkeypatch.setattr(server, "store", store)
    monkeypatch.setattr(server, "OUTPUT_DIR", tmp_path / "jobs")
    client = login_client(monkeypatch, store, OTHER)
    job_id = create_real_job(client)

    assert client.get(f"/api/jobs/{job_id}/page.png").status_code == 200
    other_id = store.create("{}", None, owner_id=999)
    assert client.get(f"/api/jobs/{other_id}/page.png").status_code == 404
