import pytest
from pydantic import ValidationError
from app.params import AnalyzeRequest, DrawingData, ValveParams, Conditions


def valid_payload():
    return {
        "drawing_data": {
            "drawing_no": "GV-2026-0182",
            "title": "闸阀装配图",
            "valve": {
                "type": "gate", "dn": 150, "pn": 16, "standard_system": "GB/T",
                "face_to_face_mm": 280, "opening_pct": 100,
                "body_material": "WCB", "trim_material": "13Cr",
                "end_connection": "RF", "operator": "handwheel",
            },
            "bom": [
                {"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1}
            ],
            "dimensions": [{"name": "L", "nominal_mm": 280, "tolerance": "±2"}],
            "notes": ["装配后按 GB/T 13927 进行壳体压力试验。"],
        },
        "conditions": {
            "fluid": "water", "temperature_c": 20,
            "inlet_type": "velocity", "inlet_velocity_m_s": 2.0,
            "outlet_pressure_kpa_abs": 101.325,
            "allowable_dp_kpa": 10.0, "max_velocity_m_s": 5.0,
            "min_pressure_margin_kpa": 20.0,
            "upstream_length_d": 5, "downstream_length_d": 10,
            "mesh_level": "coarse",
        },
    }


def test_valid_request():
    req = AnalyzeRequest.model_validate(valid_payload())
    assert req.drawing_data.valve.dn == 150
    assert req.conditions.fluid == "water"


def test_rejects_opening_zero():
    data = valid_payload(); data["drawing_data"]["valve"]["opening_pct"] = 0
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)


def test_rejects_opening_over_100():
    data = valid_payload(); data["drawing_data"]["valve"]["opening_pct"] = 101
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)


def test_rejects_air():
    data = valid_payload(); data["conditions"]["fluid"] = "air"
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)


def test_rejects_temperature_outside_water_range():
    data = valid_payload(); data["conditions"]["temperature_c"] = 95
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)


def test_requires_one_inlet_mode():
    data = valid_payload()
    data["conditions"]["inlet_type"] = "velocity"
    data["conditions"]["inlet_velocity_m_s"] = None
    with pytest.raises(ValidationError): AnalyzeRequest.model_validate(data)
