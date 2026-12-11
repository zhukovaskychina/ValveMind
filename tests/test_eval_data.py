import json
from pathlib import Path

import pytest

from valvemind.eval_data import build_eval_rows, write_eval_dataset


def label_row(rid: str, image: Path, source: str = "FEVISA") -> dict:
    gt = {
        "drawing_no": "" if source == "FEVISA" else "YKV-1",
        "drawing_no_visible": source != "FEVISA",
        "title": "GATE VALVE",
        "revision": None,
        "date": None,
        "scale": None,
        "sheet": None,
        "valve": {
            "type": "gate",
            "dn": None,
            "dn_range": "2-24 in",
            "pn": None,
            "pressure_class": "150",
            "body_material": "A216 WCB",
            "trim_material": "13Cr",
            "seat_material": "13Cr",
            "gasket_material": "SS + graphite",
            "end_connection": "RF",
            "operator": "handwheel",
            "face_to_face_mm": None,
            "height_mm": None,
            "design_standard": "API 600",
            "test_standard": "API 598",
        },
        "bom": [],
        "dimensions": [],
        "notes": ["range drawing"],
    }
    return {
        "id": rid,
        "image": image.as_posix(),
        "source_pdf": (image.parent / "source.pdf").as_posix(),
        "source": source,
        "source_doc_id": image.stem,
        "license_note": "internal eval only",
        "label_status": "human_checked",
        "has_bom": True,
        "has_section_view": True,
        "bom_line_count": 10,
        "bom": [
            {
                "item": 1,
                "part_no": "1",
                "description": "BODY",
                "material": "A216 WCB",
                "qty": 1,
                "remark": None,
            }
        ],
        "gt": gt,
    }


def test_build_eval_rows_validates_and_moves_flag(tmp_path):
    image = tmp_path / "drawing.png"
    image.write_bytes(b"not really a png")
    rows = build_eval_rows([label_row("a", image)], root=tmp_path)
    assert len(rows) == 1
    assert rows[0]["gt"]["bom"][0]["part_no"] == "1"
    assert rows[0]["drawing_no_visible"] is False
    assert "drawing_no_visible" not in rows[0]["gt"]


def test_build_eval_rows_rejects_missing_image(tmp_path):
    with pytest.raises(FileNotFoundError):
        build_eval_rows([label_row("a", tmp_path / "missing.png")], root=tmp_path)


def test_write_eval_dataset(tmp_path):
    image = tmp_path / "drawing.png"
    image.write_bytes(b"not really a png")
    labels = tmp_path / "labels.jsonl"
    labels.write_text(
        json.dumps(label_row("a", image), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "eval.jsonl"
    count = write_eval_dataset(labels, out, root=tmp_path)
    assert count == 1
    row = json.loads(out.read_text(encoding="utf-8").strip())
    assert row["id"] == "a"
    assert row["gt"]["valve"]["dn_range"] == "2-24 in"
