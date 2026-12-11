from pathlib import Path
from app.params import ValveParams, Conditions
from app.engine.cfd.geometry import build_geometry
from app.engine.cfd.case import write_case


def test_case_has_expected_boundary_conditions(tmp_path):
    valve = ValveParams.model_validate({"type": "gate", "dn": 150, "pn": 16,
        "face_to_face_mm": 280, "opening_pct": 100, "body_material": "WCB"})
    cond = Conditions.model_validate({"fluid": "water", "temperature_c": 20,
        "inlet_type": "velocity", "inlet_velocity_m_s": 2.0,
        "outlet_pressure_kpa_abs": 101.325, "allowable_dp_kpa": 10,
        "max_velocity_m_s": 5, "min_pressure_margin_kpa": 20})
    geom = build_geometry(valve, cond, Path("data/standards/gate_valve_dimensions.csv"))
    paths = write_case(geom, None, cond, tmp_path)
    u = (tmp_path / "0" / "U").read_text()
    assert "inlet" in u and "outlet" in u and "noSlip" in u
    assert (tmp_path / "system" / "controlDict").exists()


def _simple_case(tmp_path):
    valve = ValveParams.model_validate({"type": "gate", "dn": 150, "pn": 16,
        "face_to_face_mm": 280, "opening_pct": 100, "body_material": "WCB"})
    cond = Conditions.model_validate({"fluid": "water", "temperature_c": 20,
        "inlet_type": "velocity", "inlet_velocity_m_s": 2.0,
        "outlet_pressure_kpa_abs": 101.325, "allowable_dp_kpa": 10,
        "max_velocity_m_s": 5, "min_pressure_margin_kpa": 20})
    geom = build_geometry(valve, cond, Path("data/standards/gate_valve_dimensions.csv"))
    write_case(geom, None, cond, tmp_path)
    return tmp_path


def test_case_outlet_pressure_is_kinematic(tmp_path):
    case = _simple_case(tmp_path)
    p = (case / "0" / "p").read_text()
    outlet = p.split("outlet", 1)[1].split("}", 1)[0]
    value = float(outlet.split("uniform", 1)[1].strip().rstrip(";"))
    assert abs(value - 101.325 * 1000 / 998.2) < 0.01


def test_case_writes_transport_properties(tmp_path):
    case = _simple_case(tmp_path)
    transport = (case / "constant" / "transportProperties").read_text()
    assert "transportModel  Newtonian;" in transport
    assert "nu              1e-06;" in transport


def test_case_skips_patches_missing_from_mesh(tmp_path):
    from types import SimpleNamespace

    valve = ValveParams.model_validate({"type": "gate", "dn": 150, "pn": 16,
        "face_to_face_mm": 280, "opening_pct": 100, "body_material": "WCB"})
    cond = Conditions.model_validate({"fluid": "water", "temperature_c": 20,
        "inlet_type": "velocity", "inlet_velocity_m_s": 2.0,
        "outlet_pressure_kpa_abs": 101.325, "allowable_dp_kpa": 10,
        "max_velocity_m_s": 5, "min_pressure_margin_kpa": 20})
    geom = build_geometry(valve, cond, Path("data/standards/gate_valve_dimensions.csv"))
    mesh = SimpleNamespace(groups=["inlet", "outlet", "wall", "frontAndBack", "fluid"])
    write_case(geom, mesh, cond, tmp_path)
    for name in ("U", "p", "k", "omega", "nut"):
        text = (tmp_path / "0" / name).read_text()
        assert "gate" not in text
        assert "wall" in text


def test_write_case_clears_stale_time_directories(tmp_path):
    stale = tmp_path / "1000"
    stale.mkdir()
    (stale / "U").write_text("old")
    (tmp_path / "VTK").mkdir()
    _simple_case(tmp_path)
    assert not stale.exists()
    assert not (tmp_path / "VTK").exists()
    assert (tmp_path / "0" / "U").exists()


def test_case_writes_turbulence_properties(tmp_path):
    case = _simple_case(tmp_path)
    turbulence = (case / "constant" / "turbulenceProperties").read_text()
    assert "simulationType  RAS;" in turbulence
    assert "RASModel        kOmegaSST;" in turbulence
