from __future__ import annotations

import argparse
from pathlib import Path

from valvemind.eval_data import write_eval_dataset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--labels",
        type=Path,
        default=Path("data/real-eval/v1/labels.jsonl"),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/real-eval/v1/eval.jsonl"),
    )
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    count = write_eval_dataset(args.labels, args.out, root=args.root)
    print(f"wrote {args.out} rows={count}")


if __name__ == "__main__":
    main()
