from __future__ import annotations

import json
from pathlib import Path

from valvemind.prompts import EXTRACTION_PROMPT


def to_sft_record(
    row: dict,
    prompt: str = EXTRACTION_PROMPT,
    image_root: Path | None = None,
) -> dict:
    answer = json.dumps(row["gt"], ensure_ascii=False, separators=(",", ":"))
    image_path = Path(row["image"])
    if image_root is not None and not image_path.is_absolute():
        image_path = image_root / image_path
    image = image_path.as_posix()
    return {
        "id": row["id"],
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": image},
                    {"type": "text", "text": prompt},
                ],
            },
            {
                "role": "assistant",
                "content": [{"type": "text", "text": answer}],
            },
        ],
    }


def build_sft_dataset(
    input_path: Path,
    out_path: Path,
    limit: int = 0,
    require_images: bool = True,
    image_root: Path | None = None,
) -> int:
    rows = [
        json.loads(line)
        for line in input_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if limit:
        rows = rows[:limit]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with out_path.open("w", encoding="utf-8") as f:
        for row in rows:
            image = Path(row["image"])
            if image_root is not None and not image.is_absolute():
                image = image_root / image
            if require_images and not image.exists():
                raise FileNotFoundError(image)
            f.write(
                json.dumps(
                    to_sft_record(row, image_root=image_root),
                    ensure_ascii=False,
                )
                + "\n"
            )
            count += 1
    return count
