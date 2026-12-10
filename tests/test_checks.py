from app.checks import run_checks
from app.params import DrawingData


def drawing(**overrides):
    base = {
        "drawing_no": "GV-2026-0182", "title": "闸阀装配图",
        "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
                  "opening_pct": 100, "body_material": "WCB"},
        "bom": [{"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1}],
        "dimensions": [{"name": "L", "nominal_mm": 280}],
        "notes": ["装配后按 GB/T 13927 进行壳体压力试验。"],
    }
    base.update(overrides)
    return DrawingData.model_validate(base)


def test_missing_process_fields_are_warned():
    items = run_checks(drawing())
    titles = " ".join(i.title for i in items)
    assert "热处理" in titles and "无损检测" in titles


def test_missing_drawing_no_is_warned():
    items = run_checks(drawing(drawing_no=None))
    assert any(i.level == "warn" and "图号" in i.title for i in items)


def test_duplicate_part_no_is_error():
    d = drawing()
    d.bom.append(d.bom[0].model_copy(update={"item": 2}))
    items = run_checks(d)
    assert any(i.level == "error" and "零件号" in i.title for i in items)


def test_empty_bom_is_warned():
    items = run_checks(drawing(bom=[]))
    assert any(i.level == "warn" and "BOM" in i.title for i in items)


def test_missing_cfd_dimensions_are_info():
    items = run_checks(drawing())
    assert any(i.level == "info" and "阀座" in i.title for i in items)
