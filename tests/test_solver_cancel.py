import time
from pathlib import Path

import pytest

from app.engine.cfd import solver


def test_run_solver_terminates_when_cancel_requested(tmp_path, monkeypatch):
    monkeypatch.setattr(solver, "foam_command", lambda command: "exec sleep 30")
    start = time.monotonic()
    with pytest.raises(solver.SolverCancelled):
        solver.run_solver(tmp_path, timeout_s=30, cancel_check=lambda: True)
    assert time.monotonic() - start < 15
    log = (tmp_path / "log.simpleFoam").read_text(encoding="utf-8")
    assert "Solver cancelled" in log


def test_run_solver_without_cancel_still_parses_log(tmp_path, monkeypatch):
    monkeypatch.setattr(
        solver, "foam_command", lambda command: "echo 'Time = 5'; echo 'Time = 10'"
    )
    info = solver.run_solver(tmp_path, timeout_s=30)
    assert info.iterations == 10
    assert info.converged is False
    assert Path(info.log_path).exists()
