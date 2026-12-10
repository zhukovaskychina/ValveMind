from pathlib import Path
import pytest
from app.params import ValveParams, Conditions
from app.engine.cfd.geometry import build_geometry
from app.engine.cfd.mesh import generate_mesh

gmsh = pytest.importorskip("gmsh")


def geom():
    valve = ValveParams.model_validate({"type": "gate", "dn": 150, "pn": 16,
        "face_to_face_mm": 280, "opening_pct": 100, "body_material": "WCB"})
    cond = Conditions.model_validate({"fluid": "water", "temperature_c": 20,
        "inlet_type": "velocity", "inlet_velocity_m_s": 2.0,
        "outlet_pressure_kpa_abs": 101.325, "allowable_dp_kpa": 10,
        "max_velocity_m_s": 5, "min_pressure_margin_kpa": 20})
    return build_geometry(valve, cond, Path("data/standards/gate_valve_dimensions.csv"))


def test_generate_mesh_writes_2d_mesh(tmp_path):
    info = generate_mesh(geom(), "coarse", tmp_path)
    assert (tmp_path / "mesh.msh").exists()
    assert info.cells > 100
    assert set(info.groups) >= {"inlet", "outlet", "wall", "gate"}
