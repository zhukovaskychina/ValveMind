from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def backup_databases(
    sources: list[str | Path], out_dir: str | Path
) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    written = []
    for source in map(Path, sources):
        if not source.exists():
            continue
        target = out_dir / f"{source.stem}-{stamp}.db"
        conn = sqlite3.connect(str(source))
        try:
            conn.execute("VACUUM INTO ?", (str(target),))
        finally:
            conn.close()
        written.append(target)
    return written


def default_sources(root: str | Path = "outputs") -> list[Path]:
    root = Path(root)
    return [
        root / "jobs.db",
        root / "knowledge.db",
        root / "cases.db",
        root / "auth.db",
        root / "audit.db",
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up ValveMind SQLite databases")
    parser.add_argument("--out", default="backups", help="output directory")
    parser.add_argument("--root", default="outputs", help="directory holding the databases")
    args = parser.parse_args()
    written = backup_databases(default_sources(args.root), args.out)
    for path in written:
        print(path)
    if not written:
        print("no databases found")


if __name__ == "__main__":
    main()
