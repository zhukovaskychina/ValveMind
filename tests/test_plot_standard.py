from pathlib import Path
from app.engine.cfd.plot_standard import plot_standard


def test_standard_plots_written(tmp_path: Path):
    (tmp_path / "fields.csv").write_text("x,y,u,p\n0,0,1,2\n1,0,2,1\n")
    (tmp_path / "residuals.csv").write_text("iter,Ux,p\n1,1e-1,1e-1\n2,1e-3,1e-3\n")
    images = plot_standard(tmp_path, tmp_path / "out")
    for name in ("velocity.png", "pressure.png", "residuals.png"):
        assert (tmp_path / "out" / name).exists()
