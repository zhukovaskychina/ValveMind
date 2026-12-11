from valvemind.metrics import (
    aggregate,
    bom_scores,
    dimension_scores,
    field_accuracy,
    parse_json_output,
)


def test_parse_json_output_variants():
    assert parse_json_output('{"a": 1}') == {"a": 1}
    assert parse_json_output('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_output('结果如下：\n{"a": 1}\n完成') == {"a": 1}
    assert parse_json_output("not json") is None


def test_parse_json_output_repairs_when_json_repair_available(monkeypatch):
    import sys
    import types

    repaired = {"dimensions": [{"nominal_mm": "Ø250.0"}]}
    fake = types.ModuleType("json_repair")
    fake.loads = lambda text: repaired
    monkeypatch.setitem(sys.modules, "json_repair", fake)

    raw = '{"dimensions": [{"nominal_mm": Ø250.0}]}'
    assert parse_json_output(raw) == repaired


def test_parse_json_output_without_json_repair_returns_none(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "json_repair", None)
    raw = '{"dimensions": [{"nominal_mm": Ø250.0}]}'
    assert parse_json_output(raw) is None


def test_field_accuracy_normalizes():
    pred = {"valve": {"dn": 150, "pn": "16"}}
    gt = {"valve": {"dn": 150, "pn": 16}}
    result = field_accuracy(pred, gt, ["valve.dn", "valve.pn"])
    assert result == {"valve.dn": True, "valve.pn": True}


def test_field_accuracy_handles_missing():
    pred = {"valve": {"dn": 150}}
    gt = {"valve": {"dn": 150, "type": "gate"}}
    result = field_accuracy(pred, gt, ["valve.dn", "valve.type"])
    assert result == {"valve.dn": True, "valve.type": False}


def test_bom_scores_exact_match():
    gt = [
        {"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1, "remark": None},
        {"item": 2, "part_no": "GV-002", "description": "阀盖", "material": "WCB", "qty": 1, "remark": None},
    ]
    scores = bom_scores(gt, gt)
    assert scores["precision"] == 1.0
    assert scores["recall"] == 1.0
    assert scores["f1"] == 1.0
    assert scores["qty_accuracy"] == 1.0


def test_bom_precision_penalizes_invented_lines():
    gt = [{"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1, "remark": None}]
    pred = gt + [{"item": 9, "part_no": "GV-999", "description": "不存在", "material": None, "qty": 1, "remark": None}]
    scores = bom_scores(pred, gt)
    assert scores["precision"] == 0.5
    assert scores["recall"] == 1.0


def test_bom_scores_empty_prediction():
    gt = [{"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1, "remark": None}]
    scores = bom_scores([], gt)
    assert scores["precision"] == 0.0
    assert scores["recall"] == 0.0
    assert scores["f1"] == 0.0


def test_dimension_scores_tolerance():
    gt = [{"name": "L", "nominal_mm": 280.0, "tolerance": "±2"}]
    pred = [{"name": "L", "nominal_mm": 281.0, "tolerance": "±2"}]
    scores = dimension_scores(pred, gt)
    assert scores["exact_within_1mm"] == 1.0
    assert scores["mae_mm"] == 1.0


def test_dimension_scores_missing_name_is_wrong():
    gt = [{"name": "L", "nominal_mm": 280.0, "tolerance": "±2"}]
    pred = [{"name": "H", "nominal_mm": 280.0, "tolerance": "±2"}]
    scores = dimension_scores(pred, gt)
    assert scores["exact_within_1mm"] == 0.0


def test_aggregate_combines_rows():
    gt = {
        "drawing_no": "GV-2026-0001",
        "title": "闸阀",
        "valve": {"type": "gate", "dn": 150},
        "bom": [{"item": 1, "part_no": "GV-001", "description": "阀体", "material": "WCB", "qty": 1, "remark": None}],
        "dimensions": [{"name": "L", "nominal_mm": 280.0, "tolerance": "±2"}],
    }
    rows = [
        {
            "id": "a",
            "json_valid": True,
            "pred": gt,
            "gt": gt,
            "latency_ms": 100.0,
        },
        {
            "id": "b",
            "json_valid": False,
            "pred": None,
            "gt": gt,
            "latency_ms": 300.0,
        },
    ]
    summary = aggregate(rows)
    assert summary["json_valid"] == 0.5
    assert summary["latency_ms_mean"] == 200.0
    assert summary["bom"]["precision"] == 0.5
    assert summary["bom_line_count"]["mae"] == 0.5
    assert summary["bom_line_count"]["exact"] == 0.5
    assert summary["dimensions"]["exact_within_1mm"] == 0.5


def test_aggregate_empty_rows():
    summary = aggregate([])
    assert summary["json_valid"] == 0.0
    assert summary["latency_ms_mean"] == 0.0
