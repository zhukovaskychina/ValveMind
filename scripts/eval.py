from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from PIL import Image

from valvemind.metrics import aggregate, parse_json_output


def _resolve(value: str, root: Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--base", default="Qwen/Qwen3-VL-4B-Instruct")
    parser.add_argument("--adapter", default=None)
    parser.add_argument("--out", type=Path, default=Path("outputs/eval"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--max-new-tokens", type=int, default=1024)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate the dataset without loading the model",
    )
    args = parser.parse_args()

    rows = [
        json.loads(line)
        for line in args.data.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if args.limit:
        rows = rows[: args.limit]
    for row in rows:
        _resolve(row["image"], args.root)

    if args.dry_run:
        print(f"validated {len(rows)} rows from {args.data}")
        return

    from valvemind.model import extract_from_image, load_model

    model, processor = load_model(args.base, args.adapter)
    args.out.mkdir(parents=True, exist_ok=True)
    predictions_path = args.out / "predictions.jsonl"

    results: list[dict] = []
    with predictions_path.open("w", encoding="utf-8") as f:
        for index, row in enumerate(rows, start=1):
            with Image.open(_resolve(row["image"], args.root)) as source:
                image = source.convert("RGB")
            started = time.perf_counter()
            raw = extract_from_image(
                image,
                model,
                processor,
                max_new_tokens=args.max_new_tokens,
            )
            latency_ms = (time.perf_counter() - started) * 1000
            pred = parse_json_output(raw)
            record = {
                "id": row["id"],
                "image": row["image"],
                "source": row.get("source"),
                "bom_scope": row.get("bom_scope", "full"),
                "bom_line_count": row.get("bom_line_count"),
                "json_valid": pred is not None,
                "pred": pred,
                "gt": row["gt"],
                "raw": raw,
                "latency_ms": latency_ms,
            }
            results.append(record)
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            if index % 10 == 0 or index == len(rows):
                print(f"[{index}/{len(rows)}] {row['id']}")

    summary = aggregate(results)
    summary.update(
        {
            "base": args.base,
            "adapter": args.adapter,
            "data": str(args.data),
        }
    )
    (args.out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
