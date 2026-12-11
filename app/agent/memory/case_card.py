from __future__ import annotations

from datetime import datetime, timezone


def _opening_label(opening) -> str:
    try:
        value = float(opening)
    except (TypeError, ValueError):
        return "—"
    return f"{value:g}"


def _verdict_state(feasible) -> str:
    if feasible is True:
        return "feasible"
    if feasible is False:
        return "infeasible"
    return "inconclusive"


def build_case_card(job_id: str, report: dict) -> dict:
    drawing = report.get("drawing") or {}
    valve = drawing.get("valve") or {}
    inputs = report.get("inputs") or {}
    source_conditions = inputs.get("conditions") or {}
    cfd = report.get("cfd") or {}
    results = cfd.get("results") or {}
    verdict = cfd.get("verdict") or {}
    process = report.get("process") or {}

    dn = valve.get("dn")
    pn = valve.get("pn")
    opening = valve.get("opening_pct", source_conditions.get("opening_pct"))
    body = valve.get("body_material") or ""
    trim = valve.get("trim_material")
    material = f"{body} / {trim}" if trim else body
    valve_type = valve.get("type", "valve")
    type_label = {"gate": "闸阀", "globe": "截止阀", "ball": "球阀"}.get(valve_type, valve_type)

    feasible = verdict.get("hydraulic_feasible")
    state = _verdict_state(feasible)
    conditions = {
        "fluid": source_conditions.get("fluid", "water"),
        "temperature_c": source_conditions.get("temperature_c"),
        "opening_pct": opening,
        "inlet_velocity_m_s": source_conditions.get("inlet_velocity_m_s"),
        "outlet_pressure_kpa_abs": source_conditions.get("outlet_pressure_kpa_abs"),
    }
    return {
        "case_id": job_id,
        "job_id": job_id,
        "title": f"DN{dn} PN{pn} {type_label} · {_opening_label(opening)}% 开度",
        "dn": dn,
        "pn": pn,
        "valve_type": valve_type,
        "material": material,
        "opening": opening,
        "fluid": conditions["fluid"],
        "temperature_c": conditions["temperature_c"],
        "inlet_velocity_m_s": conditions["inlet_velocity_m_s"],
        "outlet_pressure_kpa_abs": conditions["outlet_pressure_kpa_abs"],
        "conditions": conditions,
        "metrics": {
            "dp_kpa": results.get("dp_kpa"),
            "kv_100pct": results.get("kv_100pct"),
            "max_velocity_m_s": results.get("max_velocity_m_s"),
            "min_pressure_kpa_abs": results.get("min_pressure_kpa_abs"),
            "cavitation_index": results.get("cavitation_index"),
        },
        "verdict": {
            "state": state,
            "hydraulic_feasible": feasible,
            "reasons": list(verdict.get("reasons") or []),
        },
        "review": process.get("review_status", "draft"),
        "sensitivity": "public",
        "date": datetime.now(timezone.utc).date().isoformat(),
    }
