import json

from fastapi.testclient import TestClient

import app.server as server
from app.jobs.store import JobStore

from tests.test_audit import FakeAuth

ENGINEER = {
    "id": 2,
    "username": "engineer",
    "role": "engineer",
    "active": True,
    "created_at": "2026-01-01",
    "last_login_at": None,
}
OTHER = {**ENGINEER, "id": 3, "username": "other"}
ADMIN = {**ENGINEER, "id": 1, "username": "admin", "role": "admin"}

PARAMS = {
    "drawing_data": {
        "valve": {
            "type": "gate",
            "dn": 150,
            "pn": 16,
            "face_to_face_mm": 280,
            "opening_pct": 100,
            "body_material": "WCB",
        }
    },
    "conditions": {
        "temperature_c": 20,
        "inlet_velocity_m_s": 2.0,
        "outlet_pressure_kpa_abs": 401.325,
        "allowable_dp_kpa": 10,
        "max_velocity_m_s": 4,
        "min_pressure_margin_kpa": 10,
    },
}


def login_client(monkeypatch, store, user):
    monkeypatch.setattr(server, "store", store)
    monkeypatch.setattr(server, "auth", FakeAuth(user))
    client = TestClient(server.app)
    response = client.post(
        "/api/auth/login", json={"username": user["username"], "password": "good"}
    )
    assert response.status_code == 200
    return client


def create_job(client):
    response = client.post(
        "/api/jobs",
        files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")},
        data={"params": json.dumps(PARAMS)},
    )
    assert response.status_code == 201
    return response.json()["job_id"]


def test_job_create_requires_login(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "store", JobStore(tmp_path / "jobs.db"))
    client = TestClient(server.app)
    response = client.post(
        "/api/jobs",
        files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")},
        data={"params": json.dumps(PARAMS)},
    )
    assert response.status_code == 401


def test_engineer_sees_only_own_jobs(monkeypatch, tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    engineer = login_client(monkeypatch, store, ENGINEER)
    own_id = create_job(engineer)
    store.create(json.dumps(PARAMS), None, owner_id=OTHER["id"])

    listed = engineer.get("/api/jobs").json()
    assert [job["id"] for job in listed] == [own_id]
    assert store.get(own_id).owner_id == ENGINEER["id"]

    admin = login_client(monkeypatch, store, ADMIN)
    assert len(admin.get("/api/jobs").json()) == 2


def test_plots_returns_501_until_implemented(monkeypatch, tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    client = login_client(monkeypatch, store, ENGINEER)
    job_id = create_job(client)
    response = client.post(f"/api/jobs/{job_id}/plots", json={"kind": "velocity"})
    assert response.status_code == 501


def test_other_engineer_cannot_read_job(monkeypatch, tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    owner = login_client(monkeypatch, store, ENGINEER)
    job_id = create_job(owner)

    other = login_client(monkeypatch, store, OTHER)
    assert other.get(f"/api/jobs/{job_id}").status_code == 404
    assert other.get(f"/api/jobs/{job_id}/result").status_code == 404
    assert other.get(f"/api/jobs/{job_id}/events").status_code == 404
    assert other.post(f"/api/jobs/{job_id}/runs", json={"kind": "full"}).status_code == 404
