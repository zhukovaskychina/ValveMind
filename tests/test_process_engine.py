from pathlib import Path
from app.params import DrawingData, ProcessOptions
from app.engine.process.engine import analyze_process

RULES = Path("app/engine/process/rules.gate.yaml")


def sample():
    return DrawingData.model_validate({
        "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
                  "opening_pct": 100, "body_material": "WCB", "trim_material": "13Cr"},
        "bom": [
            {"item": 1, "part_no": "1", "description": "BODY", "material": "ASTM A216 WCB", "qty": 1},
            {"item": 2, "part_no": "2", "description": "GATE", "material": "13Cr", "qty": 1},
        ],
        "notes": ["装配后按 GB/T 13927 进行壳体压力试验。"],
    })


def test_wcb_body_gets_casting_route_with_sources():
    result = analyze_process(sample(), ProcessOptions(), RULES)
    body = next(s for s in result.route if "阀体" in s.stage)
    assert any("铸造" in op for op in body.operation)
    assert body.source


def test_assembly_includes_pressure_test():
    result = analyze_process(sample(), ProcessOptions(), RULES)
    text = " ".join(op for s in result.route for op in s.operation)
    assert "13927" in text


def test_unknown_material_is_info_not_invented():
    data = sample()
    data.bom[0].material = "UNOBTAINIUM"
    result = analyze_process(data, ProcessOptions(), RULES)
    assert any("未匹配" in x or "未识别" in x for x in result.missing_info)


def test_rules_are_marked_draft_for_human_review():
    result = analyze_process(sample(), ProcessOptions(), RULES)
    assert result.review_status == "draft"
    assert result.reviewed_by is None


def test_process_result_has_review_metadata_defaults(tmp_path):
    result = analyze_process(sample(), ProcessOptions(), RULES)
    assert result.review_status == "draft"
    assert result.reviewed_at is None
    assert result.review_note is None
    assert result.review_filled == {}
