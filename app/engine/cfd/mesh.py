from __future__ import annotations

import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

import gmsh

from app.engine.cfd.foam_env import foam_command
from app.engine.cfd.geometry import GeometrySpec


@dataclass(frozen=True)
class MeshInfo:
    level: str
    cells: int
    check_mesh: str
    groups: list[str]


def _assign_physical_groups(geom: GeometrySpec, thickness: float) -> list[str]:
    params = geom.params
    scale = 0.001
    tol = max(float(params.get("dn", 100.0)) * scale * 1e-6, 1e-9)
    upstream = -float(params["upstream_mm"]) * scale
    outlet_x = (
        float(params["face_to_face_mm"]) + float(params["downstream_mm"])
    ) * scale
    face = float(params["face_to_face_mm"]) * scale
    gate_thickness = float(params["gate_thickness_mm"]) * scale
    x_left = face / 2 - gate_thickness / 2
    x_right = face / 2 + gate_thickness / 2
    gate_bottom = geom.polygon[4][1] * scale
    has_gate_slot = getattr(geom, "source", "template") == "template"

    groups: dict[str, list[int]] = {
        "inlet": [],
        "outlet": [],
        "wall": [],
        "gate": [],
        "frontAndBack": [],
    }
    for dim, tag in gmsh.model.getEntities(2):
        if dim != 2:
            continue
        xmin, ymin, zmin, xmax, ymax, zmax = gmsh.model.getBoundingBox(2, tag)
        z_flat = abs(zmax - zmin) <= tol
        x_flat = abs(xmax - xmin) <= tol
        y_flat = abs(ymax - ymin) <= tol
        if z_flat and (abs(zmin) <= tol or abs(zmin - thickness) <= tol):
            groups["frontAndBack"].append(tag)
        elif x_flat and abs(xmin - upstream) <= tol:
            groups["inlet"].append(tag)
        elif x_flat and abs(xmin - outlet_x) <= tol:
            groups["outlet"].append(tag)
        elif (
            has_gate_slot
            and x_flat
            and (abs(xmin - x_left) <= tol or abs(xmin - x_right) <= tol)
            and ymin >= gate_bottom - tol
        ):
            groups["gate"].append(tag)
        elif (
            has_gate_slot
            and y_flat
            and abs(ymin - gate_bottom) <= tol
            and xmin >= x_left - tol
            and xmax <= x_right + tol
        ):
            groups["gate"].append(tag)
        else:
            groups["wall"].append(tag)

    for name, tags in groups.items():
        if tags:
            group = gmsh.model.addPhysicalGroup(2, tags)
            gmsh.model.setPhysicalName(2, group, name)
    return list(groups)


def generate_mesh(geom: GeometrySpec, level: str, out_dir: Path) -> MeshInfo:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    dn = float(geom.params.get("dn", 100.0))
    size_factor = {"coarse": 0.10, "medium": 0.06, "fine": 0.04}.get(level, 0.10)
    max_size = max(dn * size_factor, 4.0)
    bore = geom.params.get("contour_bore_mm")
    if bore is not None:
        max_size = min(max_size, max(float(bore) / 10.0, 3.0))
    max_size *= 0.001
    min_size = max(dn * 0.02, 1.0) * 0.001
    thickness = max(dn * 0.1, 1.0) * 0.001

    points = [(x * 0.001, y * 0.001) for x, y in geom.polygon[:-1]]
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("valve")
        point_tags = [
            gmsh.model.geo.addPoint(float(x), float(y), 0.0, max_size)
            for x, y in points
        ]
        n = len(point_tags)
        line_tags = [
            gmsh.model.geo.addLine(point_tags[i], point_tags[(i + 1) % n])
            for i in range(n)
        ]
        curve_loop = gmsh.model.geo.addCurveLoop(line_tags)
        surface = gmsh.model.geo.addPlaneSurface([curve_loop])
        gmsh.model.geo.synchronize()

        gmsh.model.geo.extrude(
            [(2, surface)], 0.0, 0.0, thickness, numElements=[1], recombine=True
        )
        gmsh.model.geo.synchronize()
        groups = _assign_physical_groups(geom, thickness)

        volumes = [tag for _, tag in gmsh.model.getEntities(3)]
        fluid = gmsh.model.addPhysicalGroup(3, volumes)
        gmsh.model.setPhysicalName(3, fluid, "fluid")

        gmsh.option.setNumber("Mesh.MeshSizeMin", min_size)
        gmsh.option.setNumber("Mesh.MeshSizeMax", max_size)
        gmsh.model.mesh.generate(3)
        gmsh.write(str(out_dir / "mesh.msh"))

        _, element_tags, _ = gmsh.model.mesh.getElements(3)
        cells = sum(len(tags) for tags in element_tags)
        return MeshInfo(
            level=level,
            cells=cells,
            check_mesh="pending",
            groups=groups + ["fluid"],
        )
    finally:
        gmsh.finalize()


def import_mesh(mesh_path: Path, case_dir: Path) -> Path:
    case_dir = Path(case_dir).resolve()
    log_path = case_dir / "log.gmshToFoam"
    command = [
        "bash",
        "-lc",
        foam_command(
            "gmshToFoam "
            f"{shlex.quote(str(Path(mesh_path).resolve()))} "
            f"-case {shlex.quote(str(case_dir))}"
        ),
    ]
    with log_path.open("w", encoding="utf-8") as log:
        result = subprocess.run(
            command,
            cwd=case_dir,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    if result.returncode != 0:
        raise RuntimeError(f"gmshToFoam failed with code {result.returncode}; see {log_path}")
    _set_patch_types(case_dir)
    return case_dir


def _set_patch_types(case_dir: Path) -> None:
    boundary = case_dir / "constant" / "polyMesh" / "boundary"
    text = boundary.read_text(encoding="utf-8")
    for name, patch_type in {
        "frontAndBack": "empty",
        "wall": "wall",
        "gate": "wall",
    }.items():
        pattern = re.compile(
            r"(\b" + name + r"\s*\{(?:[^}]|\n)*?type\s+)\w+(;)", re.DOTALL
        )
        text = pattern.sub(r"\g<1>" + patch_type + r"\g<2>", text, count=1)
    boundary.write_text(text, encoding="utf-8")
