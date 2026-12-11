from __future__ import annotations

import json
from pathlib import Path

from valvemind.schema import DrawingGT


def _resolve(value: str, root: Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def build_eval_rows(
    rows: list[dict],
    root: Path = Path("."),
    require_images: bool = True,
) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        image = _resolve(row["image"], root)
        if require_images and not image.exists():
            raise FileNotFoundError(image)
        gt = dict(row.get("gt", {}))
        visible = gt.pop("drawing_no_visible", True)
        gt["bom"] = row.get("bom", [])
        DrawingGT.model_validate(gt)
        out.append(
            {
                "id": row["id"],
                "image": Path(row["image"]).as_posix(),
                "source": row.get("source"),
                "source_doc_id": row.get("source_doc_id")
                or Path(row.get("source_pdf", "")).stem,
                "label_status": row.get("label_status"),
                "license_note": row.get("license_note"),
                "has_section_view": row.get("has_section_view"),
                "has_bom": row.get("has_bom"),
                "bom_line_count": row.get("bom_line_count"),
                "bom_scope": "first3"
                if row.get("bom_label_scope") == "first3"
                else "full",
                "drawing_no_visible": visible,
                "gt": gt,
            }
        )
    return out


def write_eval_dataset(
    labels_path: Path,
    out_path: Path,
    root: Path = Path("."),
) -> int:
    rows = [
        json.loads(line)
        for line in labels_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    eval_rows = build_eval_rows(rows, root=root)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for row in eval_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(eval_rows)
