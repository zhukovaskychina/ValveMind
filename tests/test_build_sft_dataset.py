import json
from pathlib import Path

from valvemind.prompts import EXTRACTION_PROMPT
from valvemind.sft_data import build_sft_dataset, to_sft_record


def eval_row(image: Path) -> dict:
    return {
        "id": "row-1",
        "image": image.as_posix(),
        "gt": {
            "drawing_no": "GV-1",
            "title": "GATE VALVE",
            "valve": {"type": "gate", "dn": 150},
            "bom": [
                {
                    "item": 1,
                    "part_no": "1",
                    "description": "BODY",
                    "material": "WCB",
                    "qty": 1,
                    "remark": None,
                }
            ],
            "dimensions": [],
            "notes": [],
        },
    }


def test_to_sft_record_has_image_and_json_answer(tmp_path):
    image = tmp_path / "drawing.png"
    image.write_bytes(b"png")
    record = to_sft_record(eval_row(image))
    assert record["id"] == "row-1"
    user = record["messages"][0]
    assert user["role"] == "user"
    assert {"type": "image", "image": image.as_posix()} in user["content"]
    assert {"type": "text", "text": EXTRACTION_PROMPT} in user["content"]
    answer = record["messages"][1]["content"][0]["text"]
    assert json.loads(answer)["drawing_no"] == "GV-1"


def test_build_sft_dataset_limit(tmp_path):
    image = tmp_path / "drawing.png"
    image.write_bytes(b"png")
    source = tmp_path / "eval.jsonl"
    rows = [eval_row(image), {**eval_row(image), "id": "row-2"}]
    source.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "train.jsonl"
    count = build_sft_dataset(source, out, limit=1)
    assert count == 1
    written = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert len(written) == 1
    assert written[0]["id"] == "row-1"


def test_build_sft_dataset_rewrites_image_root(tmp_path):
    image = tmp_path / "images" / "drawing.png"
    image.parent.mkdir()
    image.write_bytes(b"png")
    row = eval_row(image)
    row["image"] = "images/drawing.png"
    source = tmp_path / "eval.jsonl"
    source.write_text(json.dumps(row) + "\n", encoding="utf-8")
    out = tmp_path / "train.jsonl"
    build_sft_dataset(source, out, image_root=tmp_path)
    written = json.loads(out.read_text(encoding="utf-8").strip())
    assert written["messages"][0]["content"][0]["image"] == image.as_posix()
