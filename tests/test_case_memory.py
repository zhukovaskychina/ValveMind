from app.agent.memory.case_card import build_case_card
from app.agent.memory.retrieve import similar_cases
from app.agent.memory.store import CaseStore


def report_fixture(feasible=True):
    return {
        "job_id": "job1",
        "status": "done",
        "drawing": {
            "drawing_no": "GV-1",
            "title": "闸阀装配图",
            "file_path": "outputs/jobs/job1/drawing.pdf",
            "valve": {
                "type": "gate",
                "dn": 150,
                "pn": 16,
                "opening_pct": 100,
                "body_material": "WCB",
                "trim_material": "13Cr",
                "face_to_face_mm": 280,
            },
        },
        "extraction": {"warnings": []},
        "checks": [],
        "process": {
            "route": [],
            "missing_info": [],
            "risks": [],
            "assumptions": [],
            "review_status": "draft",
        },
        "cfd": {
            "geometry": {"source": "drawing", "params": {"dn": 150.0}, "assumptions": []},
            "mesh": {"level": "coarse", "cells": 100, "check_mesh": "ok"},
            "solver": {"name": "simpleFoam"},
            "results": {
                "dp_kpa": 4.2,
                "kv_100pct": 888.2,
                "kv_user_opening": 888.2,
                "q_2d_m2_s": 0.18,
                "d_char_m": 0.09,
                "max_velocity_m_s": 2.23,
                "min_pressure_kpa_abs": 101.16,
                "cavitation_index": 48.2,
            },
            "verdict": {"hydraulic_feasible": feasible, "reasons": []},
            "images": {"velocity": "outputs/jobs/job1/plots/velocity.png"},
        },
        "narration": {"text": "template", "mode": "template", "grounding_ok": False},
        "summary": "template",
        "provenance": {"pipeline": "openfoam"},
        "inputs": {
            "conditions": {
                "fluid": "water",
                "temperature_c": 20,
                "inlet_velocity_m_s": 2.0,
                "outlet_pressure_kpa_abs": 401.325,
                "opening_pct": 100,
            }
        },
    }


def card_fixture():
    return build_case_card("job1", report_fixture())


def test_case_card_excludes_raw_drawing():
    card = build_case_card("job1", report_fixture())
    text = str(card)
    assert "drawing.pdf" not in text
    assert "velocity.png" not in text
    assert card["dn"] == 150
    assert card["verdict"]["state"] == "feasible"


def test_case_card_captures_conditions_and_metrics():
    card = card_fixture()
    assert card["material"] == "WCB / 13Cr"
    assert card["conditions"]["opening_pct"] == 100
    assert card["metrics"]["dp_kpa"] == 4.2
    assert card["sensitivity"] == "public"


def test_internal_case_not_in_public_search(tmp_path):
    store = CaseStore(tmp_path / "cases.db")
    store.upsert({**card_fixture(), "sensitivity": "internal"})
    assert store.search("DN150") == []
    internal = store.search("DN150", public_only=False)
    assert internal and internal[0]["sensitivity"] == "internal"


def test_case_store_roundtrip(tmp_path):
    store = CaseStore(tmp_path / "cases.db")
    store.upsert(card_fixture())
    assert store.get("job1")["dn"] == 150
    assert [card["case_id"] for card in store.list()] == ["job1"]
    assert store.search("DN150")[0]["case_id"] == "job1"


def test_similar_cases_require_identity_match_and_rank_opening():
    base = card_fixture()
    same = {**card_fixture(), "case_id": "same", "opening": 50}
    same["conditions"] = {**same["conditions"], "opening_pct": 50}
    other_dn = {**card_fixture(), "case_id": "dn200", "dn": 200}
    out = similar_cases(base, [other_dn, same])
    assert [card["case_id"] for card in out] == ["same"]
    assert out[0]["similarity"] > 0
