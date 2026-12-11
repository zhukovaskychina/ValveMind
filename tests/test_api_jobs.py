from fastapi.testclient import TestClient
from app.server import app

from tests.support import login_client


def test_health():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200
    assert "openfoam" in r.json()


def test_rejects_non_pdf(monkeypatch):
    r = login_client(monkeypatch).post("/api/jobs", files={"file": ("a.txt", b"x", "text/plain")}, data={"params": "{}"})
    assert r.status_code == 400


def test_rejects_bad_params(monkeypatch):
    r = login_client(monkeypatch).post("/api/jobs", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}, data={"params": "{}"})
    assert r.status_code == 422
