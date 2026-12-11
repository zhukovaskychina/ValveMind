from __future__ import annotations

import argparse
import json
from pathlib import Path

from valvemind.io import iter_jsonl, sha256_file
from valvemind.schema import DrawingGT

SPLITS = ("train", "dev", "test", "hard_test")


def validate_dataset(out_dir: Path, root: Path = Path(".")) -> list[str]:
    out_dir = Path(out_dir)
    root = Path(root)
    errors: list[str] = []
    manifest_path = out_dir / "manifest.json"
    if not manifest_path.exists():
        return [f"missing manifest: {manifest_path}"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files", {})
    counts = manifest.get("counts", {})

    rows_by_split: dict[str, list[dict]] = {}
    drawing_nos: dict[str, str] = {}
    image_hashes: dict[str, set[str]] = {}

    for split in SPLITS:
        jsonl_path = out_dir / f"{split}.jsonl"
        if not jsonl_path.exists():
            errors.append(f"missing {jsonl_path}")
            rows_by_split[split] = []
            continue
        rows = list(iter_jsonl(jsonl_path))
        rows_by_split[split] = rows
        if counts.get(split) != len(rows):
            errors.append(
                f"{split}: count {len(rows)} != manifest {counts.get(split)}"
            )
        hashes: set[str] = set()
        for row in rows:
            rid = row.get("id", "?")
            try:
                gt = DrawingGT.model_validate(row["gt"])
            except Exception as exc:
                errors.append(f"{split}/{rid}: invalid gt: {exc}")
                continue
            drawing_no = gt.drawing_no or ""
            if not drawing_no:
                errors.append(f"{split}/{rid}: empty drawing_no")
            elif drawing_no in drawing_nos:
                errors.append(
                    f"{split}/{rid}: duplicate drawing_no {drawing_no} "
                    f"(also {drawing_nos[drawing_no]})"
                )
            else:
                drawing_nos[drawing_no] = f"{split}/{rid}"

            raw_image = Path(row["image"])
            image_path = raw_image if raw_image.is_absolute() else root / raw_image
            if not image_path.exists():
                errors.append(f"{split}/{rid}: missing image {image_path}")
                continue
            digest = sha256_file(image_path)
            hashes.add(digest)
            if files.get(raw_image.as_posix()) not in (None, digest):
                errors.append(f"{split}/{rid}: sha256 mismatch for {image_path}")

            items = [line.item for line in gt.bom]
            part_nos = [line.part_no for line in gt.bom]
            if len(items) != len(set(items)):
                errors.append(f"{split}/{rid}: duplicate BOM item")
            if len(part_nos) != len(set(part_nos)):
                errors.append(f"{split}/{rid}: duplicate BOM part_no")
            if any(line.qty <= 0 for line in gt.bom):
                errors.append(f"{split}/{rid}: non-positive BOM qty")
            if not (4 <= len(gt.dimensions) <= 8):
                errors.append(f"{split}/{rid}: dimension count {len(gt.dimensions)}")
            if any(dim.nominal_mm <= 0 for dim in gt.dimensions):
                errors.append(f"{split}/{rid}: non-positive dimension")
        image_hashes[split] = hashes

    def templates(split: str) -> set[int]:
        return {row["template"] for row in rows_by_split.get(split, [])}

    for left, right in (("train", "dev"), ("train", "test"), ("dev", "test")):
        overlap = templates(left) & templates(right)
        if overlap:
            errors.append(f"template overlap {left}/{right}: {sorted(overlap)}")
    for split in ("train", "dev"):
        overlap = templates(split) & templates("hard_test")
        if overlap:
            errors.append(f"template overlap {split}/hard_test: {sorted(overlap)}")
    if templates("hard_test") != templates("test"):
        errors.append("hard_test templates must equal test templates")

    split_names = list(image_hashes)
    for i, left in enumerate(split_names):
        for right in split_names[i + 1 :]:
            overlap = image_hashes[left] & image_hashes[right]
            if overlap:
                errors.append(f"image sha overlap {left}/{right}: {len(overlap)}")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data/v1"))
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    errors = validate_dataset(args.data, root=args.root)
    if errors:
        for error in errors:
            print(error)
        raise SystemExit(1)
    print("errors=0")


if __name__ == "__main__":
    main()
