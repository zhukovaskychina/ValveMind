import meshio
import numpy as np

from app.engine.cfd.openfoam_post import (
    fields_from_vtu,
    parse_patch_average,
    parse_residuals,
)


def test_parse_residuals_collects_fields_per_time_block():
    log = """
Time = 1
smoothSolver:  Solving for Ux, Initial residual = 0.5, Final residual = 0.05, No Iterations 2
smoothSolver:  Solving for p, Initial residual = 0.2, Final residual = 0.02, No Iterations 3
Time = 2
smoothSolver:  Solving for Ux, Initial residual = 0.1, Final residual = 0.01, No Iterations 2
smoothSolver:  Solving for p, Initial residual = 0.05, Final residual = 0.005, No Iterations 3
"""
    rows = parse_residuals(log)
    assert rows == [
        {"iter": 1, "Ux": 0.5, "p": 0.2},
        {"iter": 2, "Ux": 0.1, "p": 0.05},
    ]


def test_parse_patch_average_reads_last_numeric_line():
    text = """
# Region type : patch inlet
# Time        areaAverage(p)
1    101.1
500  101.5
"""
    assert parse_patch_average(text) == 101.5


def test_fields_from_vtu_reads_points_and_kinematic_pressure(tmp_path):
    points = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.5, 1.0, 0.0]])
    u = np.array([[1.0, 0.0, 0.0], [0.0, 3.0, 0.0], [0.0, 0.0, 2.0]])
    p = np.array([101.0, 100.0, 99.0])
    mesh = meshio.Mesh(
        points,
        [("triangle", np.array([[0, 1, 2]]))],
        point_data={"U": u, "p": p},
    )
    path = tmp_path / "internal.vtu"
    meshio.write(path, mesh)

    rows = fields_from_vtu(path, rho=1000.0)
    assert [row["u"] for row in rows] == [1.0, 3.0, 2.0]
    assert [row["p"] for row in rows] == [101.0, 100.0, 99.0]
    assert rows[2]["x"] == 500.0


def test_fields_from_vtu_uses_cell_centres_for_cell_data(tmp_path):
    points = np.array(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 1.0, 0.0]]
    )
    cells = [("triangle", np.array([[0, 1, 2], [1, 3, 2]]))]
    mesh = meshio.Mesh(
        points,
        cells,
        cell_data={
            "U": [np.array([[1.0, 0.0, 0.0], [0.0, 2.0, 0.0]])],
            "p": [np.array([10.0, 20.0])],
        },
    )
    path = tmp_path / "cell.vtu"
    meshio.write(path, mesh)

    rows = fields_from_vtu(path, rho=1000.0)
    assert len(rows) == 2
    assert rows[0]["x"] == 1000.0 / 3.0
    assert rows[1]["x"] == 2000.0 / 3.0
    assert [row["u"] for row in rows] == [1.0, 2.0]
    assert [row["p"] for row in rows] == [10.0, 20.0]
