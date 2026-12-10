from __future__ import annotations

from app.params import Report


def _severity(level: str) -> str:
    return "warn" if level == "info" else level


def _missing_key(text: str, index: int) -> str:
    if "热处理" in text:
        return "heat"
    if "NDT" in text.upper() or "无损" in text:
        return "ndt"
    if "粗糙度" in text:
        return "ra"
    return f"missing-{index}"


def _missing_field(key: str) -> str:
    return {"heat": "pHeat", "ndt": "pNdt", "ra": "pRa"}.get(key, "")


def _process_view(report: Report) -> dict:
    rows = []
    for i, step in enumerate(report.process.route):
        rows.append(
            {
                "step": (i + 1) * 10,
                "name": step.stage,
                "param": " → ".join(step.operation),
                "source": {"type": "rule", "label": ", ".join(step.source)},
                "status": "have",
            }
        )

    missing = []
    for i, text in enumerate(report.process.missing_info):
        key = _missing_key(text, i)
        step = (len(report.process.route) + i + 1) * 10
        rows.append(
            {
                "step": step,
                "name": text,
                "param": "待补充",
                "source": {"type": "missing", "label": "工艺信息缺失"},
                "status": "missing",
                "missingKey": key,
                "missingLabel": text,
            }
        )
        missing.append(
            {
                "key": key,
                "step": step,
                "label": text,
                "hint": "",
                "field": _missing_field(key),
            }
        )

    return {
        "rows": rows,
        "missing": missing,
        "review": {
            "status": "confirmed" if report.process.review_status == "reviewed" else "pending",
            "reviewer": report.process.reviewed_by,
            "confirmedAt": report.process.reviewed_at,
            "note": report.process.review_note,
            "filled": report.process.review_filled,
        },
        "risks": report.process.risks,
        "assumptions": report.process.assumptions,
    }


def _verdict_view(report: Report) -> dict:
    feasible = report.cfd.verdict.hydraulic_feasible
    if feasible is True:
        state, label = "feasible", "水力可行"
    elif feasible is False:
        state, label = "infeasible", "水力超限"
    else:
        state, label = "inconclusive", "不确定/未收敛"
    reasons = list(report.cfd.verdict.reasons)
    return {
        "state": state,
        "feasible": feasible,
        "label": label,
        "reasons": reasons,
        "failures": reasons if feasible is False else [],
    }


def _cfd_view(report: Report) -> dict:
    results = report.cfd.results
    metrics = {
        "deltaP": results.dp_kpa,
        "kv": results.kv_100pct,
        "kv_100pct": results.kv_100pct,
        "kv_100pct_available": results.kv_100pct_available,
        "kv_user": results.kv_user_opening,
        "q_2d": results.q_2d_m2_s,
        "d_char": results.d_char_m,
        "vmax": results.max_velocity_m_s,
        "pmin": results.min_pressure_kpa_abs,
        "sigma": results.cavitation_index,
        "dp_kpa": results.dp_kpa,
        "q_2d_m2_s": results.q_2d_m2_s,
        "d_char_m": results.d_char_m,
        "max_velocity_m_s": results.max_velocity_m_s,
        "min_pressure_kpa_abs": results.min_pressure_kpa_abs,
        "cavitation_index": results.cavitation_index,
    }
    verdict = _verdict_view(report)
    return {
        "status": "ok",
        "params": report.cfd.geometry.params,
        "geometry": report.cfd.geometry.model_dump(),
        "mesh": report.cfd.mesh.model_dump(),
        "solver": report.cfd.solver.model_dump(),
        "metrics": metrics,
        "limits": {
            "sigma_reference": 1.5,
            "sigma_is_criterion": False,
            "criteria": ["dp", "vmax", "pmin"],
        },
        "verdict": verdict,
        "checks": [{"ok": verdict["feasible"] is True, "text": r} for r in verdict["reasons"]],
        "images": report.cfd.images,
        "assumptions": report.cfd.assumptions,
        "labels": report.cfd.labels,
    }


def to_ui_report(
    report: Report,
    job: dict | None = None,
    trace: list[dict] | None = None,
    log: list[str] | None = None,
    custom_plots: list[dict] | None = None,
) -> dict:
    return {
        "job": job or {"id": report.job_id},
        "status": report.status,
        "drawing": report.drawing,
        "extraction": report.extraction,
        "checks": [
            {
                "severity": _severity(item.level),
                "level": item.level,
                "title": item.title,
                "detail": item.detail,
                "source": item.source,
            }
            for item in report.checks
        ],
        "process": _process_view(report),
        "cfd": _cfd_view(report),
        "narration": report.narration.model_dump(),
        "summary": report.summary,
        "provenance": report.provenance,
        "trace": trace or [],
        "log": log or [],
        "custom_plots": report.custom_plots if custom_plots is None else custom_plots,
    }
