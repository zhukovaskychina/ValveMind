from app.engine.cfd.result_card import build_result_card


def test_non_converged_verdict_is_inconclusive():
    card = build_result_card(
        inputs={"dn": 150}, geometry={"params": {"d_char_m": 0.135}},
        mesh={"cells": 1000}, solver={"converged": False, "iterations": 1000},
        results={"dp_kpa": 1.0, "kv_100pct": 2.0, "kv_user_opening": 2.0,
                 "q_2d_m2_s": 0.01, "d_char_m": 0.135,
                 "max_velocity_m_s": 1.0, "min_pressure_kpa_abs": 50.0,
                 "cavitation_index": 5.0},
        conditions={"allowable_dp_kpa": 10, "max_velocity_m_s": 5,
                    "min_pressure_margin_kpa": 20, "outlet_pressure_kpa_abs": 101.325},
    )
    assert card["verdict"]["hydraulic_feasible"] is None


def test_kv_label_names_the_drawn_bore():
    card = build_result_card(
        inputs={}, geometry={"params": {"contour_bore_mm": 90.0}},
        mesh={}, solver={"converged": True, "iterations": 10},
        results={"dp_kpa": 1.0, "kv_100pct": 2.0, "kv_user_opening": 2.0,
                 "q_2d_m2_s": 0.01, "d_char_m": 0.09,
                 "max_velocity_m_s": 1.0, "min_pressure_kpa_abs": 50.0,
                 "cavitation_index": 0.1},
        conditions={"allowable_dp_kpa": 10, "max_velocity_m_s": 5,
                    "min_pressure_margin_kpa": 20, "outlet_pressure_kpa_abs": 101.325},
    )
    assert "图纸流道高" in card["labels"]["kv"]


def test_sigma_is_not_a_verdict_criterion():
    card = build_result_card(
        inputs={}, geometry={}, mesh={}, solver={"converged": True, "iterations": 10},
        results={"dp_kpa": 1.0, "kv_100pct": 2.0, "kv_user_opening": 2.0,
                 "q_2d_m2_s": 0.01, "d_char_m": 0.135,
                 "max_velocity_m_s": 1.0, "min_pressure_kpa_abs": 50.0,
                 "cavitation_index": 0.1},
        conditions={"allowable_dp_kpa": 10, "max_velocity_m_s": 5,
                    "min_pressure_margin_kpa": 20, "outlet_pressure_kpa_abs": 101.325},
    )
    assert card["verdict"]["hydraulic_feasible"] is True
    assert all("σ" not in r for r in card["verdict"]["reasons"])
