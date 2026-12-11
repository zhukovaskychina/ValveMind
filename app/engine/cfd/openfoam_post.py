from __future__ import annotations

import json
import re
import shlex
import subprocess
from pathlib import Path

import meshio
import numpy as np

from app.engine.cfd.foam_env import foam_command

RHO_WATER = 998.2

_RESIDUAL_RE = re.compile(
    r"Solving for (\w+), Initial residual = ([0-9.eE+-]+)"
)
_TIME_RE = re.compile(r"^Time = (\d+)\s*$", re.MULTILINE)


def parse_residuals(log_text: str) -> list[dict]:
    rows: list[dict] = []
    current: dict | None = None
    for line in log_text.splitlines():
        time_match = _TIME_RE.match(line.strip())
        if time_match:
            if current and len(current) > 1:
                rows.append(current)
            current = {"iter": int(time_match.group(1))}
            continue
        if current is None:
            continue
        residual_match = _RESIDUAL_RE.search(line)
        if residual_match:
            current[residual_match.group(1)] = float(residual_match.group(2))
    if current and len(current) > 1:
        rows.append(current)
    return rows


def parse_patch_average(text: str) -> float:
    value = 0.0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if len(parts) >= 2:
            try:
                value = float(parts[1])
            except ValueError:
                continue
    return value


def _cell_centres(mesh) -> np.ndarray:
    points = np.asarray(mesh.points, dtype=float)
    centres = [
        points[np.asarray(block.data)].mean(axis=1) for block in mesh.cells
    ]
    if not centres:
        return np.empty((0, 3))
    return np.vstack(centres)


def _field(data: dict, name: str) -> np.ndarray:
    value = data[name]
    if isinstance(value, list):
        return np.concatenate([np.asarray(part, dtype=float) for part in value])
    return np.asarray(value, dtype=float)


def fields_from_vtu(path: Path, rho: float) -> list[dict]:
    mesh = meshio.read(path)
    data = mesh.point_data
    coords = np.asarray(mesh.points, dtype=float)
    if "U" not in data or "p" not in data:
        data = mesh.cell_data
        coords = _cell_centres(mesh)
    if "U" not in data or "p" not in data:
        raise RuntimeError(f"VTU {path} has no U/p fields: {sorted(data)}")
    u = _field(data, "U")
    p = _field(data, "p").reshape(-1)
    velocity = np.linalg.norm(u[:, :3], axis=1)
    return [
        {
            "x": float(coords[i, 0] * 1000.0),
            "y": float(coords[i, 1] * 1000.0),
            "u": float(velocity[i]),
            "p": float(p[i] * rho / 1000.0),
        }
        for i in range(len(coords))
    ]


def _foam(command: str, case_dir: Path, log_name: str) -> None:
    log_path = case_dir / log_name
    shell = foam_command(command)
    with log_path.open("w", encoding="utf-8") as log:
        result = subprocess.run(
            ["bash", "-lc", shell],
            cwd=case_dir,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    if result.returncode != 0:
        raise RuntimeError(f"{command} failed with code {result.returncode}; see {log_path}")


def _latest(pattern: str, case_dir: Path) -> Path:
    matches = sorted(case_dir.glob(pattern), key=lambda p: p.stat().st_mtime)
    if not matches:
        raise FileNotFoundError(f"no {pattern} under {case_dir}")
    return matches[-1]


def _plane_average(rows: list[dict], x_target: float, span: float) -> float:
    band = max(span * 0.01, 1e-6)
    values = [row["p"] for row in rows if abs(row["x"] - x_target) <= band]
    if not values:
        return 0.0
    return float(np.mean(values))


def extract_openfoam(case_dir: Path, gap_m: float, seat_m: float) -> dict:
    case_dir = Path(case_dir)
    _foam("foamToVTK -xml -ascii -latestTime", case_dir, "log.foamToVTK")
    vtu_path = _latest("VTK/*/internal.vtu", case_dir)
    rows = fields_from_vtu(vtu_path, RHO_WATER)

    xs = [row["x"] for row in rows]
    x_min = min(xs) if xs else 0.0
    x_max = max(xs) if xs else 0.0
    span = x_max - x_min
    p_in = _plane_average(rows, x_min, span)
    p_out = _plane_average(rows, x_max, span)

    log_text = (case_dir / "log.simpleFoam").read_text(
        encoding="utf-8", errors="replace"
    )
    residuals = parse_residuals(log_text)

    return {
        "rows": rows,
        "residuals": residuals,
        "dp_kpa": p_in - p_out,
        "q_2d_m2_s": 0.0,
        "d_char_m": seat_m,
        "gap_m": gap_m,
    }


def write_openfoam_artifacts(case_dir: Path, data: dict) -> dict:
    case_dir = Path(case_dir)
    rows = data["rows"]
    with (case_dir / "fields.csv").open("w", encoding="utf-8", newline="") as handle:
        handle.write("x,y,u,p\n")
        for row in rows:
            handle.write(f"{row['x']:.4f},{row['y']:.4f},{row['u']:.4f},{row['p']:.4f}\n")

    residuals = data["residuals"]
    fields = sorted({key for row in residuals for key in row if key != "iter"})
    with (case_dir / "residuals.csv").open("w", encoding="utf-8", newline="") as handle:
        handle.write("iter," + ",".join(fields) + "\n")
        for row in residuals:
            values = [str(row.get(key, 0.0)) for key in fields]
            handle.write(f"{row['iter']}," + ",".join(values) + "\n")

    velocities = np.asarray([row["u"] for row in rows], dtype=float)
    pressures = np.asarray([row["p"] for row in rows], dtype=float)
    inlet_velocity = float(data.get("inlet_velocity", 0.0))
    gap_m = float(data["gap_m"])
    metrics = {
        "dp_kpa": round(float(data["dp_kpa"]), 4),
        "q_2d_m2_s": round(inlet_velocity * gap_m, 8),
        "d_char_m": round(float(data["d_char_m"]), 8),
        "max_velocity_m_s": round(float(velocities.max()) if len(velocities) else 0.0, 4),
        "min_pressure_kpa_abs": round(float(pressures.min()) if len(pressures) else 0.0, 4),
        "kv_100pct_available": True,
    }
    (case_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metrics
