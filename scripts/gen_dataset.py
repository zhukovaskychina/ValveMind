from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from valvemind.generator import generate_drawing
from valvemind.io import sha256_file, write_jsonl

GENERATOR_VERSION = "valvemind-gen-1"


def _git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            check=False,
            text=True,
        )
        return result.stdout.strip()
    except OSError:
        return ""


def build_dataset(
    out_dir: Path,
    train: int,
    dev: int,
    test: int,
    hard_test: int,
    seed: int,
) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    splits = [
        ("train", train, list(range(0, 8)), "TR", False, 0),
        ("dev", dev, [8], "DV", False, 1),
        ("test", test, [9], "TE", False, 2),
        ("hard_test", hard_test, [9], "HD", True, 3),
    ]
    manifest_files: dict[str, str] = {}
    counts: dict[str, int] = {}
    template_map: dict[str, list[int]] = {}

    for split, count, templates, prefix, scan, split_index in splits:
        rows = []
        template_map[split] = sorted(set(templates))
        for index in range(count):
            template = templates[index % len(templates)]
            image_seed = seed + split_index * 100_000 + index
            image, gt = generate_drawing(image_seed, template, scan=scan)
            gt = gt.model_copy(
                update={"drawing_no": f"{prefix}-GV-{index + 1:04d}"}
            )
            suffix = ".jpg" if scan else ".png"
            image_path = out_dir / "images" / split / f"{prefix}-{index + 1:04d}{suffix}"
            image_path.parent.mkdir(parents=True, exist_ok=True)
            if scan:
                image.save(image_path, quality=85)
            else:
                image.save(image_path)
            row = {
                "id": f"{prefix}-{index + 1:04d}",
                "image": image_path.as_posix(),
                "template": template,
                "seed": image_seed,
                "gt": gt.model_dump(),
            }
            rows.append(row)
            manifest_files[image_path.as_posix()] = sha256_file(image_path)
        jsonl_path = out_dir / f"{split}.jsonl"
        write_jsonl(jsonl_path, rows)
        manifest_files[jsonl_path.as_posix()] = sha256_file(jsonl_path)
        counts[split] = count

    manifest = {
        "counts": counts,
        "templates": template_map,
        "seed": seed,
        "generator_version": GENERATOR_VERSION,
        "git_commit": _git_commit(),
        "command": " ".join(sys.argv),
        "files": manifest_files,
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(
            timespec="seconds"
        ),
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("data/v1"))
    parser.add_argument("--train", type=int, default=1000)
    parser.add_argument("--dev", type=int, default=100)
    parser.add_argument("--test", type=int, default=100)
    parser.add_argument("--hard-test", type=int, default=50)
    parser.add_argument("--seed", type=int, default=20261210)
    args = parser.parse_args()
    manifest = build_dataset(
        args.out,
        train=args.train,
        dev=args.dev,
        test=args.test,
        hard_test=args.hard_test,
        seed=args.seed,
    )
    print(json.dumps(manifest["counts"], ensure_ascii=False))


if __name__ == "__main__":
    main()
