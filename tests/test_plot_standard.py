from pathlib import Path
import numpy as np

from app.engine.cfd.plot_standard import _edge_labels, plot_standard


def test_edge_labels_sit_at_domain_ends():
    xs = np.array([500.0, -750.0, 1780.0, 0.0, 1780.0])
    ys = np.array([10.0, 75.0, -75.0, 0.0, 75.0])
    (x_in, y_in), (x_out, y_out) = _edge_labels(xs, ys)
    assert x_in == -750.0
    assert x_out == 1780.0
    assert -75.0 <= y_in <= 75.0
    assert -75.0 <= y_out <= 75.0


def test_standard_plots_written(tmp_path: Path):
    (tmp_path / "fields.csv").write_text("x,y,u,p\n0,0,1,2\n1,0,2,1\n")
    (tmp_path / "residuals.csv").write_text("iter,Ux,p\n1,1e-1,1e-1\n2,1e-3,1e-3\n")
    images = plot_standard(tmp_path, tmp_path / "out")
    for name in ("velocity.png", "pressure.png", "residuals.png"):
        assert (tmp_path / "out" / name).exists()
