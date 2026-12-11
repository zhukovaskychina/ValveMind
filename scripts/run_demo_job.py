from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pymupdf

from app.agent.runs.cfd_graph import CfdTools, build_cfd_graph
from app.agent.runs.intake_graph import IntakeTools, build_intake_graph
from app.checks import run_checks
from app.engine.cfd.case import write_case
from app.engine.cfd.geometry import GeometrySpec, build_geometry
from app.engine.cfd.mesh import MeshInfo, generate_mesh
from app.engine.cfd.plot_standard import plot_standard
from app.engine.cfd.openfoam_post import extract_openfoam, write_openfoam_artifacts
from app.engine.cfd.post import characteristic_depth_mm, postprocess
from app.engine.cfd.result_card import build_result_card
from app.engine.cfd.solver import SolverInfo, run_solver
from app.engine.extract import MockExtractor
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
from app.ui_schema import to_ui_report

ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = ROOT / "app" / "demo"
OUT_DIR = ROOT / "outputs" / "jobs" / "demo"
RHO_WATER = 998.2


def _fake() -> bool:
    return os.getenv("VALVEMIND_FAKE_PIPELINE", "") not in ("", "0", "false", "False")


def _convert(pdf_path: str) -> Path:
    doc = pymupdf.open(pdf_path)
    pix = doc[0].get_pixmap(dpi=110)
    out = OUT_DIR / "page.png"
    pix.save(str(out))
    doc.close()
    return out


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


def _real_solver(case_dir, timeout_s=900):
    return run_solver(Path(case_dir), timeout_s=timeout_s)


def _real_postprocess(case_dir, geom, conditions, solver, out_dir):
    d_char_m = characteristic_depth_mm(geom) / 1000.0
    gap_m = d_char_m if Path(case_dir).name == "reference" else (
        float(geom.params["gap_mm"]) / 1000.0
    )
    data = extract_openfoam(Path(case_dir), gap_m=gap_m, seat_m=d_char_m)
    data["inlet_velocity"] = float(conditions.inlet_velocity_m_s or 0.0)
    write_openfoam_artifacts(Path(case_dir), data)
    return postprocess(case_dir, geom, conditions, solver, out_dir)


def _assemble_report_factory(
    request: AnalyzeRequest,
    intake: dict,
    fake: bool,
):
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
    ) -> dict:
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


def run_demo(params_path: Path = DEMO_DIR / "sample_params.json") -> dict:
    request = AnalyzeRequest.model_validate_json(params_path.read_text(encoding="utf-8"))
    pdf_path = DEMO_DIR / "sample.pdf"
    fake = _fake()
    started = time.monotonic()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    intake_tools = IntakeTools(
        convert=_convert,
        extract=lambda page: MockExtractor(request.drawing_data).extract(page),
        check=run_checks,
        process=lambda drawing: analyze_process(drawing, request.process),
    )
    intake_graph = build_intake_graph(intake_tools, checkpointer=None)
    intake_state = intake_graph.invoke(
        {"job_id": "demo", "run_id": "intake", "pdf_path": str(pdf_path), "events": []}
    )

    conditions = request.conditions
    valve = request.drawing_data.valve
    geometry = build_geometry(valve, conditions, drawing_path=pdf_path)
    mesh = _fake_mesh(geometry, conditions.mesh_level) if fake else generate_mesh(
        geometry, conditions.mesh_level, OUT_DIR / "mesh"
    )

    def write_case_tool(geom, mesh_info, cond, out_dir):
        from app.engine.cfd.mesh import import_mesh

        case_geom = geom
        case_mesh = mesh_info
        mesh_dir = OUT_DIR / "mesh"
        if Path(out_dir).name == "reference" and float(valve.opening_pct) < 100:
            ref_valve = valve.model_copy(update={"opening_pct": 100})
            case_geom = build_geometry(ref_valve, cond)
            mesh_dir = OUT_DIR / "mesh_reference"
            case_mesh = (
                _fake_mesh(case_geom, cond.mesh_level)
                if fake
                else generate_mesh(case_geom, cond.mesh_level, mesh_dir)
            )
        paths = write_case(case_geom, case_mesh, cond, out_dir)
        if not fake:
            import_mesh(mesh_dir / "mesh.msh", paths.case_dir)
        return paths

    cfd_tools = CfdTools(
        build_geometry=lambda _params: geometry,
        build_mesh=lambda _geom, level: mesh,
        write_case=write_case_tool,
        run_solver=_fake_solver if fake else _real_solver,
        postprocess=_fake_postprocess if fake else _real_postprocess,
        plot_standard=plot_standard,
        assemble_report=_assemble_report_factory(request, intake_state, fake),
        supports_reference=geometry.source == "template",
    )
    cfd_graph = build_cfd_graph(cfd_tools, checkpointer=None)
    cfd_state = cfd_graph.invoke(
        {
            "job_id": "demo",
            "run_id": "cfd",
            "params": {"opening_pct": valve.opening_pct},
            "conditions": conditions,
            "events": [],
        }
    )

    report = Report.model_validate(cfd_state["report"])
    report_path = OUT_DIR / "report.json"
    report_path.write_text(
        json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ui_path = OUT_DIR / "ui_report.json"
    ui_path.write_text(
        json.dumps(
            to_ui_report(report, job={"id": "demo", "title": "合成样例"}),
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "report": str(report_path),
        "ui_report": str(ui_path),
        "fake": fake,
        "verdict": report.cfd.verdict.hydraulic_feasible,
        "dp_kpa": report.cfd.results.dp_kpa,
        "mesh_cells": report.cfd.mesh.cells,
        "iterations": report.cfd.solver.iterations,
        "duration_s": round(time.monotonic() - started, 2),
    }


def main() -> None:
    result = run_demo()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
