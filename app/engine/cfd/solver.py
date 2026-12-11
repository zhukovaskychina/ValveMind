from __future__ import annotations

import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.engine.cfd.foam_env import foam_command


@dataclass(frozen=True)
class SolverInfo:
    iterations: int
    converged: bool
    log_path: Path


def parse_solver_log(path: Path) -> SolverInfo:
    path = Path(path)
    if not path.exists():
        return SolverInfo(iterations=0, converged=False, log_path=path)
    text = path.read_text(encoding="utf-8", errors="replace")
    times = [int(m.group(1)) for m in re.finditer(r"^Time = (\d+)", text, re.MULTILINE)]
    iterations = max(times) if times else 0
    converged = re.search(r"SIMPLE solution converged in (\d+) iterations", text)
    if converged:
        iterations = max(iterations, int(converged.group(1)))
        return SolverInfo(iterations=iterations, converged=True, log_path=path)
    return SolverInfo(iterations=iterations, converged=False, log_path=path)


def run_solver(case_dir: Path, timeout_s: int = 900) -> SolverInfo:
    case_dir = Path(case_dir).resolve()
    log_path = case_dir / "log.simpleFoam"
    command = [
        "bash",
        "-lc",
        foam_command(f"simpleFoam -case {shlex.quote(str(case_dir))}"),
    ]
    try:
        with log_path.open("w", encoding="utf-8") as log:
            subprocess.run(
                command,
                cwd=case_dir,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=timeout_s,
                check=False,
            )
    except subprocess.TimeoutExpired:
        with log_path.open("a", encoding="utf-8") as log:
            log.write("\nSolver timed out\n")
    except FileNotFoundError:
        with log_path.open("a", encoding="utf-8") as log:
            log.write("\nbash not found; OpenFOAM environment unavailable\n")
    return parse_solver_log(log_path)
