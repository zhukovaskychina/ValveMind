from __future__ import annotations

import json
import math
from pathlib import Path

from app.engine.cfd.geometry import GeometrySpec
from app.params import CfdResults, Conditions

P_VAPOR_KPA = 2.3
RHO_WATER = 998.2


def characteristic_depth_mm(geom) -> float:
    params = geom.get("params", {}) if isinstance(geom, dict) else geom.params
    if "contour_bore_mm" in params:
        return float(params["contour_bore_mm"])
    dn = float(params.get("dn", 0.0))
    return float(params.get("seat_bore_mm", 0.9 * dn))


def kv_from_flow(q_m3h: float, dp_bar: float, rho_rel: float = 1.0) -> float:
    if dp_bar <= 0:
        return 0.0
    return q_m3h / math.sqrt(dp_bar / rho_rel)


def q_equiv_m3h(q_2d_m2_s: float, d_char_m: float) -> float:
    return q_2d_m2_s * d_char_m * 3600.0


def cavitation_index(p_min_kpa: float, p_vapor_kpa: float, rho: float, v_ref: float) -> float:
    if rho <= 0 or v_ref <= 0:
        return 0.0
    return (p_min_kpa - p_vapor_kpa) * 1000.0 / (0.5 * rho * v_ref * v_ref)


def _read_metrics(case_dir: Path) -> dict:
    path = Path(case_dir) / "metrics.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def postprocess(
    case_dir: Path,
    geom: GeometrySpec,
    conditions: Conditions,
    solver,
    out_dir: Path,
) -> CfdResults:
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    metrics = _read_metrics(Path(case_dir))

    dn = float(geom.params.get("dn", 0.0))
    seat_bore_mm = float(geom.params.get("seat_bore_mm", 0.9 * dn))
    d_char_m = float(metrics.get("d_char_m", seat_bore_mm / 1000.0))

    gap_m = float(geom.params.get("gap_mm", 0.0)) / 1000.0
    if conditions.inlet_type == "velocity":
        q_2d = float(conditions.inlet_velocity_m_s or 0.0) * gap_m
    else:
        q_2d = float(conditions.inlet_mass_flow_kg_s or 0.0) / RHO_WATER
    q_2d = float(metrics.get("q_2d_m2_s", q_2d))

    dp_kpa = float(metrics.get("dp_kpa", 0.0))
    q_m3h = q_equiv_m3h(q_2d, d_char_m)
    kv_user = float(metrics.get("kv_user_opening", kv_from_flow(q_m3h, dp_kpa / 100.0)))
    kv_100 = float(metrics.get("kv_100pct", kv_user))

    inlet_velocity = float(conditions.inlet_velocity_m_s or 0.0)
    max_velocity = float(metrics.get("max_velocity_m_s", inlet_velocity))
    min_pressure = float(
        metrics.get("min_pressure_kpa_abs", conditions.outlet_pressure_kpa_abs)
    )
    v_ref = q_2d / d_char_m if d_char_m > 0 else 0.0
    sigma = float(
        metrics.get(
            "cavitation_index",
            cavitation_index(min_pressure, P_VAPOR_KPA, RHO_WATER, v_ref),
        )
    )

    opening_ratio = gap_m / (seat_bore_mm / 1000.0) if seat_bore_mm > 0 else 1.0
    kv_available = bool(
        metrics.get("kv_100pct_available", opening_ratio >= 0.999)
    )

    return CfdResults(
        dp_kpa=dp_kpa,
        kv_100pct=kv_100,
        kv_user_opening=kv_user,
        q_2d_m2_s=q_2d,
        d_char_m=d_char_m,
        max_velocity_m_s=max_velocity,
        min_pressure_kpa_abs=min_pressure,
        cavitation_index=sigma,
        kv_100pct_available=kv_available,
    )
