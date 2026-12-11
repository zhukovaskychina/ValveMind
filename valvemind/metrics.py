from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

FIELDS = [
    "drawing_no",
    "title",
    "revision",
    "date",
    "scale",
    "sheet",
    "valve.type",
    "valve.dn",
    "valve.dn_range",
    "valve.pn",
    "valve.pressure_class",
    "valve.body_material",
    "valve.trim_material",
    "valve.seat_material",
    "valve.gasket_material",
    "valve.end_connection",
    "valve.operator",
    "valve.face_to_face_mm",
    "valve.height_mm",
    "valve.design_standard",
    "valve.test_standard",
]


def parse_json_output(text: str) -> dict | None:
    if not text:
        return None
    text = text.strip()
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        pass
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        try:
            value = json.loads(fenced.group(1))
            return value if isinstance(value, dict) else None
        except json.JSONDecodeError:
            pass
    start = text.find("{")
    end = text.rfind("}")
    braced = text[start : end + 1] if start != -1 and end > start else None
    if braced:
        try:
            value = json.loads(braced)
            return value if isinstance(value, dict) else None
        except json.JSONDecodeError:
            pass
    try:
        import json_repair
    except ImportError:
        return None
    if json_repair is None:
        return None
    try:
        value = json_repair.loads(braced or text)
    except Exception:
        return None
    return value if isinstance(value, dict) else None


def field_value(data: dict | None, dotted: str) -> Any:
    cur: Any = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _normalize(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None
        try:
            return float(text)
        except ValueError:
            return text.casefold()
    return value


def field_accuracy(pred: dict, gt: dict, fields: list[str]) -> dict[str, bool]:
    return {
        name: _normalize(field_value(pred, name)) == _normalize(field_value(gt, name))
        for name in fields
    }


def _bom_key(line: dict) -> str:
    key = line.get("part_no")
    if key is None or str(key).strip() == "":
        key = line.get("description", "")
    return str(key).strip().casefold()


def bom_scores(pred: list[dict], gt: list[dict]) -> dict[str, float]:
    pred_keys = [_bom_key(line) for line in pred]
    gt_keys = [_bom_key(line) for line in gt]
    pred_count = Counter(pred_keys)
    gt_count = Counter(gt_keys)
    matched_keys = pred_count & gt_count
    matched = sum(matched_keys.values())

    if pred:
        precision = matched / len(pred)
    else:
        precision = 1.0 if not gt else 0.0
    if gt:
        recall = matched / len(gt)
    else:
        recall = 1.0 if not pred else 0.0
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)

    pred_by_key = {_bom_key(line): line for line in pred}
    gt_by_key = {_bom_key(line): line for line in gt}
    qty_hits = 0
    for key in matched_keys:
        if _normalize(pred_by_key[key].get("qty")) == _normalize(gt_by_key[key].get("qty")):
            qty_hits += 1
    qty_accuracy = qty_hits / matched if matched else 0.0

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "qty_accuracy": qty_accuracy,
        "matched": float(matched),
        "pred_count": float(len(pred)),
        "gt_count": float(len(gt)),
    }


def dimension_scores(pred: list[dict], gt: list[dict]) -> dict[str, float]:
    pred_by_name = {str(d.get("name", "")).strip().casefold(): d for d in pred}
    gt_by_name = {str(d.get("name", "")).strip().casefold(): d for d in gt}
    hits = 0
    errors: list[float] = []
    for name, gt_dim in gt_by_name.items():
        pred_dim = pred_by_name.get(name)
        if pred_dim is None:
            continue
        try:
            error = abs(float(pred_dim["nominal_mm"]) - float(gt_dim["nominal_mm"]))
        except (KeyError, TypeError, ValueError):
            continue
        errors.append(error)
        if error <= 1.0:
            hits += 1
    exact = hits / len(gt_by_name) if gt_by_name else 1.0
    mae = sum(errors) / len(errors) if errors else 0.0
    return {
        "exact_within_1mm": exact,
        "mae_mm": mae,
        "matched": float(len(errors)),
        "gt_count": float(len(gt_by_name)),
    }


def _null_hallucinations(pred: dict | None, gt: dict) -> tuple[int, int]:
    if not isinstance(pred, dict):
        return 0, 0
    nulls = 0
    invented = 0
    for name in FIELDS:
        gt_value = field_value(gt, name)
        if gt_value is None:
            nulls += 1
            if field_value(pred, name) is not None:
                invented += 1
    return invented, nulls


def aggregate(rows: list[dict]) -> dict:
    if not rows:
        return {
            "json_valid": 0.0,
            "field_accuracy": {},
            "field_accuracy_mean": 0.0,
            "bom": {"precision": 0.0, "recall": 0.0, "f1": 0.0, "qty_accuracy": 0.0},
            "bom_line_count": {"mae": 0.0, "exact": 0.0},
            "dimensions": {"exact_within_1mm": 0.0, "mae_mm": 0.0},
            "hallucination_rate": 0.0,
            "latency_ms_mean": 0.0,
            "count": 0,
        }

    per_field: dict[str, list[bool]] = {name: [] for name in FIELDS}
    bom_rows: list[dict[str, float]] = []
    dim_rows: list[dict[str, float]] = []
    field_invented = 0
    field_nulls = 0
    bom_invented = 0
    bom_pred = 0
    bom_count_errors: list[float] = []
    bom_count_exact = 0
    json_hits = 0
    latencies: list[float] = []

    for row in rows:
        pred = row.get("pred")
        gt = row.get("gt", {})
        if isinstance(pred, dict):
            json_hits += 1
            acc = field_accuracy(pred, gt, FIELDS)
            for name, ok in acc.items():
                per_field[name].append(ok)
        else:
            for name in FIELDS:
                per_field[name].append(False)

        pred_bom_full = pred.get("bom", []) if isinstance(pred, dict) else []
        gt_count = row.get("bom_line_count")
        if gt_count is None:
            gt_count = len(gt.get("bom", []))
        error = abs(len(pred_bom_full) - int(gt_count))
        bom_count_errors.append(float(error))
        if error == 0:
            bom_count_exact += 1

        pred_bom = pred_bom_full[:3] if row.get("bom_scope") == "first3" else pred_bom_full
        bom_rows.append(bom_scores(pred_bom, gt.get("bom", [])))

        pred_dims = pred.get("dimensions", []) if isinstance(pred, dict) else []
        dim_rows.append(dimension_scores(pred_dims, gt.get("dimensions", [])))

        invented, nulls = _null_hallucinations(pred, gt)
        field_invented += invented
        field_nulls += nulls
        if isinstance(pred, dict):
            pred_keys = {_bom_key(line) for line in pred_bom}
            gt_keys = {_bom_key(line) for line in gt.get("bom", [])}
            bom_invented += len(pred_keys - gt_keys)
            bom_pred += len(pred_bom)

        latencies.append(float(row.get("latency_ms", 0.0)))

    field_means = {
        name: (sum(values) / len(values) if values else 0.0)
        for name, values in per_field.items()
    }
    bom_mean = {
        key: sum(r[key] for r in bom_rows) / len(bom_rows)
        for key in ("precision", "recall", "f1", "qty_accuracy")
    }
    dim_mean = {
        key: sum(r[key] for r in dim_rows) / len(dim_rows)
        for key in ("exact_within_1mm", "mae_mm")
    }
    rates: list[float] = []
    if field_nulls:
        rates.append(field_invented / field_nulls)
    if bom_pred:
        rates.append(bom_invented / bom_pred)
    return {
        "json_valid": json_hits / len(rows),
        "field_accuracy": field_means,
        "field_accuracy_mean": sum(field_means.values()) / len(field_means),
        "bom": bom_mean,
        "bom_line_count": {
            "mae": sum(bom_count_errors) / len(bom_count_errors),
            "exact": bom_count_exact / len(rows),
        },
        "dimensions": dim_mean,
        "hallucination_rate": sum(rates) / len(rates) if rates else 0.0,
        "latency_ms_mean": sum(latencies) / len(latencies),
        "count": len(rows),
    }
