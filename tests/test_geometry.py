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


def test_drawing_contour_replaces_template_polygon():
    template = build_geometry(valve(), conditions(), TABLE)
    geom = build_geometry(
        valve(), conditions(), TABLE, drawing_path=Path("app/demo/sample.pdf")
    )
    assert geom.source == "drawing"
    assert geom.polygon != template.polygon
    assert max(p[1] for p in geom.polygon) >= 80
    assert any("轮廓" in item for item in geom.assumptions)
    assert geom.params["contour_bore_mm"] == pytest.approx(90, abs=1)
    assert any("偏差" in item for item in geom.assumptions)


def test_drawing_flags_partial_opening_as_unsupported():
    geom = build_geometry(
        valve(opening_pct=50), conditions(), TABLE,
        drawing_path=Path("app/demo/sample.pdf"),
    )
    assert geom.source == "drawing"
    assert any("不可用" in item for item in geom.assumptions)


def test_unreadable_drawing_falls_back_to_template(tmp_path):
    import pymupdf

    plain = tmp_path / "plain.pdf"
    doc = pymupdf.open()
    doc.new_page(width=400, height=400)
    doc.save(plain)
    doc.close()
    geom = build_geometry(valve(), conditions(), TABLE, drawing_path=plain)
    assert geom.source == "template"
    assert any("回退" in item for item in geom.assumptions)
