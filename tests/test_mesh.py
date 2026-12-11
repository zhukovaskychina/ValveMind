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


def test_mesh_is_built_in_metres(tmp_path):
    import meshio

    generate_mesh(geom(), "coarse", tmp_path)
    points = meshio.read(tmp_path / "mesh.msh").points
    assert points[:, 0].min() == pytest.approx(-0.75, abs=1e-6)
    assert points[:, 0].max() == pytest.approx(1.78, abs=1e-6)
    assert points[:, 1].max() == pytest.approx(0.09, abs=1e-6)


def test_mesh_uses_prisms_not_tetrahedra(tmp_path):
    import meshio

    generate_mesh(geom(), "coarse", tmp_path)
    mesh = meshio.read(tmp_path / "mesh.msh")
    types = {cell.type for cell in mesh.cells if cell.dim == 3}
    assert types == {"wedge"}


def test_drawn_contour_refines_mesh_to_its_bore(tmp_path):
    from app.engine.cfd.geometry import GeometrySpec

    polygon = [(-750, -45), (1780, -45), (1780, 45), (-750, 45), (-750, -45)]
    drawn = GeometrySpec(
        polygon=polygon,
        boundaries={},
        params={
            "dn": 150.0, "pn": 16.0, "face_to_face_mm": 280.0,
            "seat_bore_mm": 135.0, "gate_thickness_mm": 12.0, "gap_mm": 90.0,
            "upstream_mm": 750.0, "downstream_mm": 1500.0,
            "cavity_h_mm": 180.0, "pipe_h_mm": 150.0,
            "contour_bore_mm": 90.0,
        },
        assumptions=[],
        source="drawing",
    )
    info = generate_mesh(drawn, "coarse", tmp_path)
    assert info.cells > 4000


def test_set_patch_types_marks_empty_and_wall(tmp_path):
    from app.engine.cfd.mesh import _set_patch_types

    path = tmp_path / "constant" / "polyMesh" / "boundary"
    path.parent.mkdir(parents=True)
    path.write_text(
        """boundary
{
    inlet { type patch; inGroups 1(patch); nFaces 2; startFace 0; }
    outlet { type patch; inGroups 1(patch); nFaces 2; startFace 2; }
    wall { type patch; inGroups 1(patch); nFaces 2; startFace 4; }
    gate { type patch; inGroups 1(patch); nFaces 2; startFace 6; }
    frontAndBack { type patch; inGroups 1(patch); nFaces 8; startFace 8; }
}
"""
    )
    _set_patch_types(tmp_path)
    text = path.read_text()
    assert "frontAndBack { type empty;" in text
    assert "wall { type wall;" in text
    assert "gate { type wall;" in text
    assert "inlet { type patch;" in text
