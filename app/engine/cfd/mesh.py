from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import gmsh

from app.engine.cfd.geometry import GeometrySpec


@dataclass(frozen=True)
class MeshInfo:
    level: str
    cells: int
    check_mesh: str
    groups: list[str]


def generate_mesh(geom: GeometrySpec, level: str, out_dir: Path) -> MeshInfo:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    dn = float(geom.params.get("dn", 100.0))
    size_factor = {"coarse": 0.10, "medium": 0.06, "fine": 0.04}.get(level, 0.10)
    max_size = max(dn * size_factor, 4.0)
    min_size = max(dn * 0.02, 1.0)

    points = geom.polygon[:-1]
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

        for name, edges in geom.boundaries.items():
            tags = [line_tags[a] for a, _ in edges if a < len(line_tags)]
            if not tags:
                continue
            group = gmsh.model.addPhysicalGroup(1, tags)
            gmsh.model.setPhysicalName(1, group, name)

        fluid = gmsh.model.addPhysicalGroup(2, [surface])
        gmsh.model.setPhysicalName(2, fluid, "fluid")

        gmsh.option.setNumber("Mesh.MeshSizeMin", min_size)
        gmsh.option.setNumber("Mesh.MeshSizeMax", max_size)
        gmsh.model.mesh.generate(2)
        gmsh.write(str(out_dir / "mesh.msh"))

        _, element_tags, _ = gmsh.model.mesh.getElements(2)
        cells = sum(len(tags) for tags in element_tags)
        return MeshInfo(
            level=level,
            cells=cells,
            check_mesh="pending",
            groups=list(geom.boundaries) + ["fluid"],
        )
    finally:
        gmsh.finalize()
