from app.params import (
    CheckItem, CfdGeometryInfo, CfdMeshInfo, CfdResult, CfdResults,
    CfdSolverInfo, CfdVerdict, Narration, ProcessResult, ProcessStep, Report,
)
from app.ui_schema import to_ui_report


def sample_report(level="warn", feasible=True):
    return Report(
        job_id="job-1",
        status="succeeded",
        extraction={"meta": {"drawingNo": "GV-1"}, "valve": {"dn": "DN150"}},
        checks=[CheckItem(level=level, title="填料规格未注明", detail="...", source="bom[4]")],
        process=ProcessResult(
            route=[ProcessStep(stage="阀体", operation=["铸造", "机加工"], source=["BOM[0]"])],
            missing_info=["热处理制度"],
        ),
        cfd=CfdResult(
            geometry=CfdGeometryInfo(params={"dn": 150}),
            mesh=CfdMeshInfo(cells=1000),
            solver=CfdSolverInfo(iterations=10, converged=True),
            results=CfdResults(
                dp_kpa=4.2, kv_100pct=878, kv_user_opening=700,
                q_2d_m2_s=0.05, d_char_m=0.135,
                max_velocity_m_s=3.1, min_pressure_kpa_abs=298.9,
                cavitation_index=61.8,
            ),
            verdict=CfdVerdict(hydraulic_feasible=feasible, reasons=["ΔP 4.2 ≤ 50"]),
            images={"velocity": "velocity.png"},
        ),
        narration=Narration(text="..."),
    )


def test_ui_report_maps_checks_and_process():
    ui = to_ui_report(sample_report())
    assert ui["checks"][0]["severity"] == "warn"
    assert ui["process"]["rows"][0]["status"] == "have"
    assert ui["process"]["rows"][1]["status"] == "missing"
    assert ui["process"]["rows"][1]["missingKey"] == "heat"


def test_ui_report_maps_cfd_metrics_and_units():
    ui = to_ui_report(sample_report())
    assert ui["cfd"]["metrics"]["deltaP"] == 4.2
    assert ui["cfd"]["metrics"]["kv"] == 878
    assert ui["cfd"]["metrics"]["kv_user"] == 700
    assert ui["cfd"]["metrics"]["q_2d"] == 0.05
    assert ui["cfd"]["limits"]["sigma_is_criterion"] is False


def test_ui_report_inconclusive_when_none():
    ui = to_ui_report(sample_report(feasible=None))
    assert ui["cfd"]["verdict"]["state"] == "inconclusive"
    assert ui["cfd"]["verdict"]["feasible"] is None


def test_ui_report_passes_job_and_custom_plots():
    ui = to_ui_report(
        sample_report(),
        job={"id": "job-1", "title": "闸阀", "current_run_id": "run-1"},
        custom_plots=[{"id": "p1", "image": "p1.png"}],
    )
    assert ui["job"]["id"] == "job-1"
    assert ui["custom_plots"][0]["image"] == "p1.png"
