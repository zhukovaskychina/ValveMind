import pytest
from pydantic import ValidationError

from valvemind.prompts import EXTRACTION_PROMPT
from valvemind.schema import DrawingGT


def valid_gt():
    return {
        "drawing_no": "GV-2026-0001",
        "title": "闸阀装配图",
        "project": "PN16 DN150 闸阀",
        "revision": "A",
        "date": "2026-12-10",
        "scale": "1:5",
        "sheet": "1/1",
        "valve": {
            "type": "gate",
            "dn": 150,
            "dn_range": None,
            "pn": 16,
            "pressure_class": None,
            "body_material": "WCB",
            "trim_material": "13Cr",
            "seat_material": "STELLITE 6",
            "gasket_material": "石墨",
            "end_connection": "RF",
            "operator": "handwheel",
            "face_to_face_mm": 280.0,
            "height_mm": 620.0,
            "design_standard": "GB/T 12234",
            "test_standard": "GB/T 13927",
        },
        "bom": [
            {
                "item": 1,
                "part_no": "GV-001",
                "description": "阀体",
                "material": "WCB",
                "qty": 1,
                "remark": None,
            }
        ],
        "dimensions": [{"name": "L", "nominal_mm": 280.0, "tolerance": "±2"}],
        "notes": ["未注公差按 GB/T 1804-m"],
    }


def test_schema_accepts_valid_gt():
    gt = DrawingGT.model_validate(valid_gt())
    assert gt.valve.dn == 150
    assert gt.bom[0].part_no == "GV-001"


def test_schema_rejects_unknown_valve_type():
    data = valid_gt()
    data["valve"]["type"] = "needle"
    with pytest.raises(ValidationError):
        DrawingGT.model_validate(data)


def test_schema_accepts_plug_and_wafer():
    data = valid_gt()
    data["valve"]["type"] = "plug"
    data["valve"]["end_connection"] = "WAFER"
    gt = DrawingGT.model_validate(data)
    assert gt.valve.type == "plug"


def test_schema_accepts_missing_title_block_fields():
    data = valid_gt()
    for key in ("drawing_no", "title", "revision", "date", "scale", "sheet"):
        data[key] = None
    data["bom"] = []
    data["dimensions"] = []
    gt = DrawingGT.model_validate(data)
    assert gt.drawing_no is None
    assert gt.bom == []


def test_prompt_requires_json_and_null():
    assert "JSON" in EXTRACTION_PROMPT
    assert "null" in EXTRACTION_PROMPT
    assert "不要编造" in EXTRACTION_PROMPT
    assert "dn_range" in EXTRACTION_PROMPT
    assert "pressure_class" in EXTRACTION_PROMPT
    assert "plug" in EXTRACTION_PROMPT
    assert "WAFER" in EXTRACTION_PROMPT
