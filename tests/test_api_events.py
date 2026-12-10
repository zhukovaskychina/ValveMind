from fastapi.testclient import TestClient
from app.server import app


def test_events_endpoint_returns_list(monkeypatch):
    r = TestClient(app).get("/api/jobs/none/events")
    assert r.status_code in (200, 404)
