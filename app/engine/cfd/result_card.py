from __future__ import annotations

P_VAPOR_KPA = 2.3


def build_result_card(
    inputs: dict,
    geometry: dict,
    mesh: dict,
    solver: dict,
    results: dict,
    conditions: dict,
) -> dict:
    dp_kpa = float(results.get("dp_kpa", 0.0))
    max_velocity = float(results.get("max_velocity_m_s", 0.0))
    min_pressure = float(results.get("min_pressure_kpa_abs", 0.0))

    allowable_dp = float(conditions.get("allowable_dp_kpa", 0.0))
    allowable_v = float(conditions.get("max_velocity_m_s", 0.0))
    pressure_required = P_VAPOR_KPA + float(conditions.get("min_pressure_margin_kpa", 0.0))

    if not bool(solver.get("converged", False)):
        feasible = None
        state = "inconclusive"
        reasons = ["未收敛，结论不确定"]
    else:
        dp_ok = dp_kpa <= allowable_dp
        velocity_ok = max_velocity <= allowable_v
        pressure_ok = min_pressure >= pressure_required
        feasible = dp_ok and velocity_ok and pressure_ok
        state = "feasible" if feasible else "infeasible"
        reasons = [
            f"ΔP {dp_kpa:.1f} {'≤' if dp_ok else '>'} {allowable_dp:.1f} kPa",
            f"vmax {max_velocity:.2f} {'≤' if velocity_ok else '>'} {allowable_v:.2f} m/s",
            f"pmin {min_pressure:.1f} {'≥' if pressure_ok else '<'} {pressure_required:.1f} kPa",
        ]

    return {
        "inputs": inputs,
        "geometry": geometry,
        "mesh": mesh,
        "solver": solver,
        "results": results,
        "verdict": {
            "hydraulic_feasible": feasible,
            "state": state,
            "reasons": reasons,
        },
        "images": {},
        "assumptions": ["2D 趋势/初步判断，未做实验验证"],
        "labels": {
            "dimension": "2D",
            "kv": (
                "2D 等效（特征深度=图纸流道高）"
                if "contour_bore_mm" in (geometry or {}).get("params", {})
                else "2D 等效（特征深度=阀座通径）"
            ),
        },
    }
