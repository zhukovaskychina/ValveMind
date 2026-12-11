from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _edge_labels(
    xs: np.ndarray, ys: np.ndarray
) -> tuple[tuple[float, float], tuple[float, float]]:
    x_min, x_max = float(xs.min()), float(xs.max())
    span = max(x_max - x_min, 1e-9)

    def y_at(x: float) -> float:
        band = np.abs(xs - x) <= span * 0.01
        return float(np.median(ys[band])) if band.any() else 0.0

    return (x_min, y_at(x_min)), (x_max, y_at(x_max))


def _field_plot(
    xs: np.ndarray,
    ys: np.ndarray,
    values: np.ndarray,
    label: str,
    path: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(8, 4))
    if len(xs) >= 3:
        artist = ax.tricontourf(xs, ys, values, levels=20, cmap="viridis")
    else:
        artist = ax.scatter(xs, ys, c=values, cmap="viridis", s=60)
    fig.colorbar(artist, ax=ax, label=label)
    if len(xs):
        (x_in, y_in), (x_out, y_out) = _edge_labels(xs, ys)
        ax.text(x_in, y_in, "inlet", fontsize=9, ha="left", va="center")
        ax.text(x_out, y_out, "outlet", fontsize=9, ha="right", va="center")
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_standard(case_dir: Path, out_dir: Path) -> dict[str, str]:
    case_dir = Path(case_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fields = _read_csv(case_dir / "fields.csv")
    xs = np.asarray([float(row["x"]) for row in fields], dtype=float)
    ys = np.asarray([float(row["y"]) for row in fields], dtype=float)
    u = np.asarray([float(row["u"]) for row in fields], dtype=float)
    p = np.asarray([float(row["p"]) for row in fields], dtype=float)

    velocity_path = out_dir / "velocity.png"
    pressure_path = out_dir / "pressure.png"
    _field_plot(xs, ys, u, "velocity [m/s]", velocity_path)
    _field_plot(xs, ys, p, "pressure [kPa]", pressure_path)

    residuals = _read_csv(case_dir / "residuals.csv")
    iterations = np.asarray([float(row["iter"]) for row in residuals], dtype=float)
    ux = np.asarray([float(row["Ux"]) for row in residuals], dtype=float)
    pressure_residual = np.asarray([float(row["p"]) for row in residuals], dtype=float)

    fig, ax = plt.subplots(figsize=(7, 4))
    if len(iterations):
        ax.semilogy(iterations, ux, marker="o", label="Ux")
        ax.semilogy(iterations, pressure_residual, marker="s", label="p")
    ax.set_xlabel("iteration")
    ax.set_ylabel("residual")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    residuals_path = out_dir / "residuals.png"
    fig.savefig(residuals_path, dpi=150)
    plt.close(fig)

    return {
        "velocity": str(velocity_path),
        "pressure": str(pressure_path),
        "residuals": str(residuals_path),
    }
