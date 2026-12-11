from __future__ import annotations

import argparse
from pathlib import Path

from valvemind.sft_data import build_sft_dataset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--image-root", type=Path, default=None)
    parser.add_argument("--allow-missing-images", action="store_true")
    args = parser.parse_args()
    count = build_sft_dataset(
        args.input,
        args.out,
        limit=args.limit,
        require_images=not args.allow_missing_images,
        image_root=args.image_root,
    )
    print(f"wrote {args.out} rows={count}")


if __name__ == "__main__":
    main()
