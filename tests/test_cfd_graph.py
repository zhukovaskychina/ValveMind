from app.agent.runs.cfd_graph import CfdTools, build_cfd_graph


def tools_recording(calls, reference_fails=False, supports_reference=True):
    def solve(case_dir, **kw):
        calls.append(case_dir)
        if reference_fails and "reference" in str(case_dir):
            raise RuntimeError("reference failed")
        return {"converged": True, "iterations": 10}
    return CfdTools(
        build_geometry=lambda p: {"params": {"d_char_m": 0.135}},
        build_mesh=lambda g, level: {"cells": 1000},
        write_case=lambda *a, **k: {"case_dir": k.get("out_dir")},
        run_solver=solve,
        postprocess=lambda *a, **k: {"dp_kpa": 4.2, "kv_100pct": 878,
                                     "kv_user_opening": 700, "q_2d_m2_s": 0.05,
                                     "d_char_m": 0.135, "max_velocity_m_s": 3.1,
                                     "min_pressure_kpa_abs": 298.9,
                                     "cavitation_index": 61.8},
        plot_standard=lambda *a, **k: {"velocity": "v.png"},
        assemble_report=lambda *a, **k: {"ok": True},
        supports_reference=supports_reference,
    )


def test_opening_100_runs_one_solve():
    calls = []
    graph = build_cfd_graph(tools_recording(calls), checkpointer=None)
    graph.invoke({"job_id": "j", "run_id": "r", "params": {"opening_pct": 100}, "events": []})
    assert len(calls) == 1


def test_opening_50_runs_reference_too():
    calls = []
    graph = build_cfd_graph(tools_recording(calls), checkpointer=None)
    graph.invoke({"job_id": "j", "run_id": "r", "params": {"opening_pct": 50}, "events": []})
    assert len(calls) == 2
    assert any("reference" in str(c) for c in calls)


def test_drawing_geometry_skips_reference_and_marks_kv_unavailable():
    calls = []
    graph = build_cfd_graph(
        tools_recording(calls, supports_reference=False), checkpointer=None
    )
    state = graph.invoke(
        {"job_id": "j", "run_id": "r", "params": {"opening_pct": 50}, "events": []}
    )
    assert len(calls) == 1
    assert state["cfd"]["results"]["kv_100pct_available"] is False


def test_reference_failure_does_not_block_user_verdict():
    calls = []
    graph = build_cfd_graph(tools_recording(calls, reference_fails=True), checkpointer=None)
    state = graph.invoke({"job_id": "j", "run_id": "r", "params": {"opening_pct": 50}, "events": []})
    assert state["cfd"]["verdict"]["hydraulic_feasible"] is not None
    assert state["cfd"]["results"]["kv_100pct_available"] is False
