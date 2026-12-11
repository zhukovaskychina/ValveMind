from __future__ import annotations

import json
import math
import os
from pathlib import Path

from collections.abc import Callable

import numpy as np

from app.agent.runs.cfd_graph import CfdTools
from app.agent.runs.intake_graph import IntakeTools
from app.checks import run_checks
from app.engine.cfd.case import write_case
from app.engine.cfd.geometry import GeometrySpec, build_geometry
from app.engine.cfd.mesh import MeshInfo, generate_mesh
from app.engine.cfd.openfoam_post import extract_openfoam, write_openfoam_artifacts
from app.engine.cfd.plot_standard import plot_standard
from app.engine.cfd.post import characteristic_depth_mm, postprocess
from app.engine.cfd.result_card import build_result_card
from app.engine.cfd.solver import SolverInfo, run_solver
from app.engine.extract import MockExtractor
from app.engine.vlm import build_vlm_extractor_from_env
from app.engine.pdf import render_first_page
from app.engine.process.engine import analyze_process
from app.llm.client import build_client_from_env
from app.llm.narrate import narrate
from app.params import (
    AnalyzeRequest,
    CheckItem,
    CfdGeometryInfo,
    CfdMeshInfo,
    CfdResult,
    CfdResults,
    CfdSolverInfo,
    CfdVerdict,
    ProcessResult,
    Report,
)


def fake_pipeline_enabled() -> bool:
    return os.getenv("VALVEMIND_FAKE_PIPELINE", "") not in ("", "0", "false", "False")


def _build_extractor(request: AnalyzeRequest):
    mode = os.getenv("VALVEMIND_EXTRACTOR", "mock").strip().lower() or "mock"
    if mode == "mock":
        return MockExtractor(request.drawing_data)
    if mode == "vlm":
        return build_vlm_extractor_from_env(request.drawing_data)
    raise ValueError(f"unknown VALVEMIND_EXTRACTOR: {mode}")


def build_intake_tools(request: AnalyzeRequest, out_dir: str | Path) -> IntakeTools:
    out_dir = Path(out_dir)
    extractor = _build_extractor(request)

    def convert(pdf_path: str) -> Path:
        return render_first_page(pdf_path, out_dir)

    return IntakeTools(
        convert=convert,
        extract=extractor.extract,
        check=run_checks,
        process=lambda drawing: analyze_process(drawing, request.process),
    )


def _fake_mesh(geom: GeometrySpec, level: str) -> MeshInfo:
    return MeshInfo(
        level=level,
        cells=5200,
        check_mesh="ok (fake)",
        groups=list(geom.boundaries) + ["fluid"],
    )


def _write_fake_log(case_dir: Path, iterations: int = 140) -> Path:
    log = case_dir / "log.simpleFoam"
    lines = ["Starting time loop", ""]
    for step in range(20, iterations + 1, 20):
        lines.append(f"Time = {step}")
        lines.append("smoothSolver:  Solving for Ux, Initial residual = 1e-03")
        lines.append("smoothSolver:  Solving for p, Initial residual = 1e-04")
    lines.append(f"SIMPLE solution converged in {iterations} iterations")
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return log


def _fake_solver(case_dir: Path, timeout_s: int = 900) -> SolverInfo:
    case_dir = Path(case_dir)
    log = _write_fake_log(case_dir)
    return SolverInfo(iterations=140, converged=True, log_path=log)


def _fake_fields(case_dir: Path, geom: GeometrySpec) -> None:
    dn = float(geom.params["dn"])
    x_min = -float(geom.params["upstream_mm"])
    x_max = float(geom.params["face_to_face_mm"]) + float(geom.params["downstream_mm"])
    y_half = float(geom.params["pipe_h_mm"]) / 2
    xs = np.linspace(x_min, x_max, 81)
    ys = np.linspace(-y_half, y_half, 31)
    rows = [("x", "y", "u", "p")]
    gate_x = float(geom.params["face_to_face_mm"]) / 2
    span = max(x_max - x_min, 1.0)
    for y in ys:
        for x in xs:
            jet = math.exp(-(((x - gate_x) / (0.35 * dn)) ** 2)) * math.exp(
                -((y / (0.30 * dn)) ** 2)
            )
            u = 2.0 + 1.4 * jet
            p = 104.8 - 3.2 * (x - x_min) / span - 1.4 * jet
            rows.append((f"{x:.4f}", f"{y:.4f}", f"{u:.4f}", f"{p:.4f}"))
    with (case_dir / "fields.csv").open("w", encoding="utf-8", newline="") as handle:
        for row in rows:
            handle.write(",".join(row) + "\n")

    with (case_dir / "residuals.csv").open("w", encoding="utf-8", newline="") as handle:
        handle.write("iter,Ux,p\n")
        for step in range(1, 141):
            handle.write(
                f"{step},{10 ** (-2 - 3 * step / 140):.3e},"
                f"{10 ** (-1 - 3 * step / 140):.3e}\n"
            )


def _fake_metrics(case_dir: Path, geom: GeometrySpec, conditions) -> None:
    seat_m = characteristic_depth_mm(geom) / 1000.0
    reference = case_dir.name == "reference"
    gap_m = seat_m if reference else float(geom.params["gap_mm"]) / 1000.0
    ratio = gap_m / seat_m if seat_m > 0 else 1.0
    ratio = max(ratio, 0.05)
    opening = 100.0 if reference else ratio * 100.0
    dp_kpa = 4.2 * (1.0 / ratio) ** 1.6
    q_2d = float(conditions.inlet_velocity_m_s or 2.0) * gap_m
    max_velocity = 2.0 + 1.4 * (1.0 / ratio) ** 0.5
    pmin = float(conditions.outlet_pressure_kpa_abs) - 1.2 - 0.35 * dp_kpa
    metrics = {
        "dp_kpa": round(dp_kpa, 3),
        "q_2d_m2_s": round(q_2d, 6),
        "d_char_m": round(seat_m, 6),
        "max_velocity_m_s": round(max_velocity, 3),
        "min_pressure_kpa_abs": round(pmin, 3),
        "kv_100pct_available": True,
        "fake": True,
        "opening_pct": round(opening, 2),
        "label": "synthetic demo metrics, not CFD",
    }
    (case_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _fake_fields(case_dir, geom)


def _fake_postprocess(case_dir, geom, conditions, solver, out_dir):
    case_dir = Path(case_dir)
    _fake_metrics(case_dir, geom, conditions)
    return postprocess(case_dir, geom, conditions, solver, out_dir)


def _real_postprocess(case_dir, geom, conditions, solver, out_dir):
    d_char_m = characteristic_depth_mm(geom) / 1000.0
    gap_m = d_char_m if Path(case_dir).name == "reference" else (
        float(geom.params["gap_mm"]) / 1000.0
    )
    data = extract_openfoam(Path(case_dir), gap_m=gap_m, seat_m=d_char_m)
    data["inlet_velocity"] = float(conditions.inlet_velocity_m_s or 0.0)
    write_openfoam_artifacts(Path(case_dir), data)
    return postprocess(case_dir, geom, conditions, solver, out_dir)


def _geometry_info(geometry) -> CfdGeometryInfo:
    if isinstance(geometry, dict):
        return CfdGeometryInfo(
            source=geometry.get("source", "template"),
            params={k: float(v) for k, v in geometry.get("params", {}).items()},
            assumptions=list(geometry.get("assumptions", [])),
        )
    return CfdGeometryInfo(
        source=getattr(geometry, "source", "template"),
        params={k: float(v) for k, v in geometry.params.items()},
        assumptions=list(geometry.assumptions),
    )


def _mesh_info(mesh) -> CfdMeshInfo:
    if isinstance(mesh, dict):
        return CfdMeshInfo(
            level=mesh.get("level", "coarse"),
            cells=int(mesh.get("cells", 0)),
            check_mesh=mesh.get("check_mesh", "pending"),
            groups=list(mesh.get("groups", [])),
        )
    return CfdMeshInfo(
        level=mesh.level,
        cells=mesh.cells,
        check_mesh=mesh.check_mesh,
        groups=list(mesh.groups),
    )


def _solver_info(solver, fake: bool) -> CfdSolverInfo:
    iterations = int(getattr(solver, "iterations", 0) or 0)
    converged = bool(getattr(solver, "converged", False))
    return CfdSolverInfo(
        name="simpleFoam",
        version="synthetic-demo" if fake else "pinned-by-image",
        turbulence="kOmegaSST",
        iterations=iterations,
        converged=converged,
    )


def build_assemble_report(request: AnalyzeRequest, default_intake: dict, fake: bool):
    def assemble_report(
        *,
        job_id,
        run_id,
        geometry,
        mesh,
        solver,
        results,
        images,
        cfd,
        intake: dict | None = None,
    ) -> dict:
        intake = intake or default_intake
        conditions = request.conditions
        results_model = (
            results if isinstance(results, CfdResults) else CfdResults(**results)
        )
        card = build_result_card(
            inputs=request.model_dump(mode="json"),
            geometry=_geometry_info(geometry).model_dump(),
            mesh=_mesh_info(mesh).model_dump(),
            solver=_solver_info(solver, fake).model_dump(),
            results=results_model.model_dump(),
            conditions=conditions.model_dump(),
        )
        process = ProcessResult.model_validate(intake.get("process", {}))
        checks = [CheckItem.model_validate(item) for item in intake.get("checks", [])]
        narration = narrate(card, process, checks, client=build_client_from_env())
        report = Report(
            job_id=job_id,
            status="done",
            inputs=request.model_dump(mode="json"),
            drawing=request.drawing_data.model_dump(),
            extraction={
                "confidence": intake.get("confidence", {}),
                "evidence": intake.get("evidence", {}),
                "warnings": intake.get("warnings", []),
            },
            checks=checks,
            process=process,
            cfd=CfdResult(
                geometry=_geometry_info(geometry),
                mesh=_mesh_info(mesh),
                solver=_solver_info(solver, fake),
                results=results_model,
                verdict=CfdVerdict(
                    hydraulic_feasible=card["verdict"]["hydraulic_feasible"],
                    reasons=card["verdict"]["reasons"],
                ),
                images=images or {},
                assumptions=list(card["assumptions"]),
                labels=dict(card["labels"]),
            ),
            narration=narration,
            summary=narration.text,
            provenance={
                "pipeline": "fake" if fake else "openfoam",
                "openfoam": "synthetic" if fake else "simpleFoam",
                "job_id": job_id,
                "run_id": run_id,
            },
        )
        return report.model_dump(mode="json")

    return assemble_report


def build_cfd_tools(
    request: AnalyzeRequest,
    intake: dict,
    out_dir: str | Path,
    *,
    fake: bool = False,
    drawing_path: str | Path | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> CfdTools:
    job_dir = Path(out_dir)
    conditions = request.conditions
    valve = request.drawing_data.valve
    geometry = build_geometry(
        valve,
        conditions,
        drawing_path=Path(drawing_path) if drawing_path is not None else None,
        roi=request.roi,
    )
    mesh = (
        _fake_mesh(geometry, conditions.mesh_level)
        if fake
        else generate_mesh(geometry, conditions.mesh_level, job_dir / "mesh")
    )

    def write_case_tool(geom, mesh_info, cond, out_dir):
        from app.engine.cfd.mesh import import_mesh

        case_geom = geom
        case_mesh = mesh_info
        mesh_dir = job_dir / "mesh"
        if Path(out_dir).name == "reference" and float(valve.opening_pct) < 100:
            ref_valve = valve.model_copy(update={"opening_pct": 100})
            case_geom = build_geometry(ref_valve, cond)
            mesh_dir = job_dir / "mesh_reference"
            case_mesh = (
                _fake_mesh(case_geom, cond.mesh_level)
                if fake
                else generate_mesh(case_geom, cond.mesh_level, mesh_dir)
            )
        paths = write_case(case_geom, case_mesh, cond, out_dir)
        if not fake:
            import_mesh(mesh_dir / "mesh.msh", paths.case_dir)
        return paths

    def solve(case_dir, timeout_s=900):
        return run_solver(case_dir, timeout_s=timeout_s, cancel_check=cancel_check)

    return CfdTools(
        build_geometry=lambda _params: geometry,
        build_mesh=lambda _geom, level: mesh,
        write_case=write_case_tool,
        run_solver=_fake_solver if fake else solve,
        postprocess=_fake_postprocess if fake else _real_postprocess,
        plot_standard=plot_standard,
        assemble_report=build_assemble_report(request, intake, fake),
        supports_reference=geometry.source == "template",
        cancel_check=cancel_check,
    )
