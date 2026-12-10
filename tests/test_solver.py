from app.engine.cfd.solver import parse_solver_log


def test_parse_converged_log(tmp_path):
    log = tmp_path / "log"
    log.write_text("Time = 1\nTime = 2\nSIMPLE solution converged in 2 iterations\n", encoding="utf-8")
    info = parse_solver_log(log)
    assert info.converged is True
    assert info.iterations >= 2


def test_parse_max_iterations(tmp_path):
    log = tmp_path / "log"
    log.write_text("\n".join(f"Time = {i}" for i in range(1, 11)), encoding="utf-8")
    info = parse_solver_log(log)
    assert info.converged is False
