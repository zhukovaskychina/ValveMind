from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, TypedDict

from langgraph.graph import END, StateGraph

from app.agent.events import event
from app.engine.cfd.solver import SolverCancelled


class CfdState(TypedDict, total=False):
    job_id: str
    run_id: str
    base_dir: str
    params: dict
    intake: dict
    drawing: dict
    conditions: dict
    geometry: dict
    mesh: dict
    user_case: object
    user_solver: dict
    ref_case: object
    ref_solver: dict
    reference_error: str | None
    results: dict
    images: dict
    cfd: dict
    report: dict
    events: list[dict]
    stage: str
    progress: int
    error: str | None


@dataclass
class CfdTools:
    build_geometry: Callable
    build_mesh: Callable
    write_case: Callable
    run_solver: Callable
    postprocess: Callable
    plot_standard: Callable
    assemble_report: Callable
    supports_reference: bool = True
    cancel_check: Callable[[], bool] | None = None


def _with_event(state: dict, stage: str, title: str, body: str = "") -> list[dict]:
    events = list(state.get("events", []))
    events.append(
        event(
            seq=len(events) + 1,
            run_id=state.get("run_id", ""),
            stage=stage,
            type="stage",
            title=title,
            body=body,
        ).model_dump()
    )
    return events


def _case_dir(case):
    if isinstance(case, dict):
        return case.get("case_dir") or case.get("path")
    case_dir = getattr(case, "case_dir", None)
    if case_dir is not None:
        return str(case_dir)
    return case


def _as_dict(value) -> dict:
    if isinstance(value, dict):
        return dict(value)
    if hasattr(value, "model_dump"):
        return value.model_dump()
    return value


def _converged(solver) -> bool:
    if isinstance(solver, dict):
        return bool(solver.get("converged", False))
    return bool(getattr(solver, "converged", False))


def _out_dir(state: dict, branch: str) -> Path:
    base = Path(state.get("base_dir") or "outputs/jobs")
    return base / state.get("job_id", "job") / state.get("run_id", "run") / branch


def build_cfd_graph(tools: CfdTools, checkpointer):
    graph = StateGraph(CfdState)

    def geometry(state: dict) -> dict:
        value = tools.build_geometry(state.get("params", {}))
        return {
            "stage": "geometry",
            "progress": 10,
            "geometry": value,
            "events": _with_event(state, "geometry", "构建 2D 几何"),
        }

    def mesh(state: dict) -> dict:
        value = tools.build_mesh(
            state.get("geometry"),
            state.get("params", {}).get("mesh_level", "coarse"),
        )
        return {
            "stage": "mesh",
            "progress": 20,
            "mesh": value,
            "events": _with_event(state, "mesh", "生成 gmsh 网格"),
        }

    def case_user(state: dict) -> dict:
        value = tools.write_case(
            state.get("geometry"),
            state.get("mesh"),
            state.get("conditions", {}),
            out_dir=_out_dir(state, "user"),
        )
        return {
            "stage": "case_user",
            "progress": 30,
            "user_case": value,
            "events": _with_event(state, "case_user", "写用户工况 case"),
        }

    def _check_cancel() -> None:
        if tools.cancel_check is not None and tools.cancel_check():
            raise SolverCancelled("run cancelled")

    def solve_user(state: dict) -> dict:
        _check_cancel()
        value = tools.run_solver(_case_dir(state.get("user_case")), timeout_s=900)
        return {
            "stage": "solve_user",
            "progress": 50,
            "user_solver": value,
            "events": _with_event(state, "solve_user", "求解用户工况"),
        }

    def case_ref(state: dict) -> dict:
        value = tools.write_case(
            state.get("geometry"),
            state.get("mesh"),
            state.get("conditions", {}),
            out_dir=_out_dir(state, "reference"),
        )
        return {
            "stage": "case_ref",
            "progress": 60,
            "ref_case": value,
            "events": _with_event(state, "case_ref", "写 100% 参考 case"),
        }

    def solve_ref(state: dict) -> dict:
        _check_cancel()
        try:
            value = tools.run_solver(_case_dir(state.get("ref_case")), timeout_s=900)
            return {
                "stage": "solve_ref",
                "progress": 70,
                "ref_solver": value,
                "reference_error": None,
                "events": _with_event(state, "solve_ref", "求解 100% 参考 case"),
            }
        except SolverCancelled:
            raise
        except Exception as exc:
            return {
                "stage": "solve_ref",
                "progress": 70,
                "ref_solver": None,
                "reference_error": str(exc),
                "events": _with_event(state, "solve_ref", "参考 case 失败，继续用户 case"),
            }

    def post(state: dict) -> dict:
        conditions = state.get("conditions", {})
        user_results = _as_dict(
            tools.postprocess(
                _case_dir(state.get("user_case")),
                state.get("geometry"),
                conditions,
                state.get("user_solver"),
                out_dir=_out_dir(state, "post"),
            )
        )
        opening = float(state.get("params", {}).get("opening_pct", 100))
        if opening < 100 and tools.supports_reference:
            if state.get("reference_error"):
                user_results["kv_100pct_available"] = False
            else:
                ref_results = _as_dict(
                    tools.postprocess(
                        _case_dir(state.get("ref_case")),
                        state.get("geometry"),
                        conditions,
                        state.get("ref_solver"),
                        out_dir=_out_dir(state, "post_reference"),
                    )
                )
                user_results["kv_100pct"] = ref_results.get(
                    "kv_100pct", user_results.get("kv_100pct")
                )
                user_results["kv_100pct_available"] = True
        else:
            user_results["kv_100pct_available"] = opening >= 100

        verdict = {
            "hydraulic_feasible": True if _converged(state.get("user_solver")) else None,
            "reasons": [],
        }
        cfd = {
            "geometry": state.get("geometry"),
            "mesh": state.get("mesh"),
            "solver": state.get("user_solver"),
            "results": user_results,
            "images": {},
            "verdict": verdict,
        }
        return {
            "stage": "post",
            "progress": 80,
            "results": user_results,
            "cfd": cfd,
            "events": _with_event(state, "post", "后处理与 2D 结果"),
        }

    def plot_standard(state: dict) -> dict:
        images = tools.plot_standard(
            _case_dir(state.get("user_case")),
            _out_dir(state, "plots"),
        )
        cfd = dict(state.get("cfd", {}))
        cfd["images"] = images
        return {
            "stage": "plot_standard",
            "progress": 90,
            "images": images,
            "cfd": cfd,
            "events": _with_event(state, "plot_standard", "生成标准图"),
        }

    def report(state: dict) -> dict:
        cfd = state.get("cfd", {})
        value = tools.assemble_report(
            job_id=state.get("job_id"),
            run_id=state.get("run_id"),
            intake=state.get("intake", {}),
            geometry=state.get("geometry"),
            mesh=state.get("mesh"),
            solver=state.get("user_solver"),
            results=state.get("results"),
            images=state.get("images"),
            cfd=cfd,
        )
        if isinstance(value, dict) and isinstance(value.get("cfd"), dict):
            cfd = value["cfd"]
        return {
            "stage": "report",
            "progress": 100,
            "report": value,
            "cfd": cfd,
            "events": _with_event(state, "report", "汇总报告"),
        }

    graph.add_node("geometry", geometry)
    graph.add_node("mesh", mesh)
    graph.add_node("case_user", case_user)
    graph.add_node("solve_user", solve_user)
    graph.add_node("case_ref", case_ref)
    graph.add_node("solve_ref", solve_ref)
    graph.add_node("post", post)
    graph.add_node("plot_standard", plot_standard)
    graph.add_node("report", report)

    graph.set_entry_point("geometry")
    graph.add_edge("geometry", "mesh")
    graph.add_edge("mesh", "case_user")
    graph.add_edge("case_user", "solve_user")
    graph.add_conditional_edges(
        "solve_user",
        lambda state: "case_ref"
        if (
            float(state.get("params", {}).get("opening_pct", 100)) < 100
            and tools.supports_reference
        )
        else "post",
        {"case_ref": "case_ref", "post": "post"},
    )
    graph.add_edge("case_ref", "solve_ref")
    graph.add_edge("solve_ref", "post")
    graph.add_edge("post", "plot_standard")
    graph.add_edge("plot_standard", "report")
    graph.add_edge("report", END)
    return graph.compile(checkpointer=checkpointer)
