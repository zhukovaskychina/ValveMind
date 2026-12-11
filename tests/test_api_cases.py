from fastapi.testclient import TestClient

import app.server as server
from app.agent.memory import CaseStore, build_case_card

from tests.test_case_memory import card_fixture, report_fixture


def _seed(store, case_id="job1"):
    card = build_case_card(case_id, report_fixture())
    return store.upsert(card)


def test_list_and_get_public_cases(tmp_path, monkeypatch):
    store = CaseStore(tmp_path / "cases.db")
    _seed(store)
    monkeypatch.setattr(server, "case_store", store)
    client = TestClient(server.app)

    listing = client.get("/api/cases")
    assert listing.status_code == 200
    assert [card["case_id"] for card in listing.json()["cases"]] == ["job1"]

    detail = client.get("/api/cases/job1")
    assert detail.status_code == 200
    assert detail.json()["case"]["dn"] == 150

    assert client.get("/api/cases/missing").status_code == 404


def test_case_search_by_query_and_card(tmp_path, monkeypatch):
    store = CaseStore(tmp_path / "cases.db")
    _seed(store)
    other = build_case_card("job2", report_fixture())
    other.update({"dn": 200, "case_id": "job2", "job_id": "job2"})
    store.upsert(other)
    monkeypatch.setattr(server, "case_store", store)
    client = TestClient(server.app)

    by_text = client.post("/api/cases/search", json={"query": "DN150"})
    assert by_text.status_code == 200
    assert [card["case_id"] for card in by_text.json()["cases"]] == ["job1"]

    by_card = client.post(
        "/api/cases/search",
        json={"case": card_fixture(), "k": 5},
    )
    assert by_card.status_code == 200
    assert by_card.json()["cases"] == []


def test_internal_case_hidden_from_public_api(tmp_path, monkeypatch):
    store = CaseStore(tmp_path / "cases.db")
    card = card_fixture()
    card["sensitivity"] = "internal"
    store.upsert(card)
    monkeypatch.setattr(server, "case_store", store)
    client = TestClient(server.app)
    assert client.get("/api/cases").json()["cases"] == []
    assert client.get("/api/cases/job1").status_code == 404
