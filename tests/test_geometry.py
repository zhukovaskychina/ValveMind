from pathlib import Path
import pytest
from app.params import ValveParams, Conditions
from app.engine.cfd.geometry import build_geometry

TABLE = Path("data/standards/gate_valve_dimensions.csv")


def valve(**overrides):
    base = {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
            "opening_pct": 50, "body_material": "WCB"}
    base.update(overrides)
    return ValveParams.model_validate(base)


def conditions():
    return Conditions.model_validate({
        "fluid": "water", "temperature_c": 20, "inlet_type": "velocity",
        "inlet_velocity_m_s": 2.0, "outlet_pressure_kpa_abs": 101.325,
        "allowable_dp_kpa": 10, "max_velocity_m_s": 5,
        "min_pressure_margin_kpa": 20,
    })


def test_polygon_is_closed_and_has_named_boundaries():
    geom = build_geometry(valve(), conditions(), TABLE)
    assert geom.polygon[0] == geom.polygon[-1]
    assert set(geom.boundaries) >= {"inlet", "outlet", "wall", "gate"}


def test_missing_geometry_uses_defaults_with_assumptions():
    geom = build_geometry(valve(seat_bore_mm=None, gate_thickness_mm=None), conditions(), TABLE)
    assert "seat_bore_mm" in " ".join(geom.assumptions)
    assert geom.params["seat_bore_mm"] > 0


def test_opening_changes_gate_gap():
    half = build_geometry(valve(opening_pct=50), conditions(), TABLE)
    full = build_geometry(valve(opening_pct=100), conditions(), TABLE)
    assert half.params["gap_mm"] < full.params["gap_mm"]


def test_unknown_dn_raises():
    with pytest.raises(KeyError):
        build_geometry(valve(dn=550), conditions(), TABLE)


def test_full_open_gate_clears_the_bore():
    geom = build_geometry(valve(opening_pct=100), conditions(), TABLE)
    gate_bottom = geom.polygon[4][1]
    assert gate_bottom >= geom.params["pipe_h_mm"] / 2 - 1e-6
