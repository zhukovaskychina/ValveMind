from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--started-at", required=True)
    parser.add_argument("--finished-at", default=None)
    parser.add_argument("--steps", type=int, required=True)
    parser.add_argument("--final-loss", type=float, default=None)
    parser.add_argument("--base", default="Qwen/Qwen3-VL-4B-Instruct")
    parser.add_argument("--data", type=Path, action="append", default=[])
    parser.add_argument("--deployment", action="store_true")
    args = parser.parse_args()

    finished_at = args.finished_at or datetime.now(timezone.utc).astimezone().isoformat(
        timespec="seconds"
    )
    data = {
        str(path): sha256_file(path)
        for path in args.data
        if path.is_file()
    }
    meta = {
        "started_at": args.started_at,
        "finished_at": finished_at,
        "steps": args.steps,
        "final_loss": args.final_loss,
        "data_sha256": data,
        "init": args.base,
        "deployment": args.deployment,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "training_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"wrote {args.out / 'training_meta.json'}")


if __name__ == "__main__":
    main()
