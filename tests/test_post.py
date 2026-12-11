import pytest
from app.engine.cfd.post import (
    cavitation_index,
    characteristic_depth_mm,
    kv_from_flow,
    q_equiv_m3h,
)


def test_kv_formula_units():
    assert kv_from_flow(q_m3h=10.0, dp_bar=0.1, rho_rel=1.0) == pytest.approx(31.622, rel=1e-3)


def test_2d_flow_uses_seat_depth():
    assert q_equiv_m3h(q_2d_m2_s=0.05, d_char_m=0.135) == pytest.approx(24.3, rel=1e-3)


def test_cavitation_index_positive():
    assert cavitation_index(50.0, 2.3, 998.0, 2.0) > 1.0


def test_characteristic_depth_prefers_drawn_bore():
    from types import SimpleNamespace

    drawn = SimpleNamespace(params={"seat_bore_mm": 135.0, "contour_bore_mm": 90.0})
    template = SimpleNamespace(params={"seat_bore_mm": 135.0})
    assert characteristic_depth_mm(drawn) == pytest.approx(90.0)
    assert characteristic_depth_mm(template) == pytest.approx(135.0)
