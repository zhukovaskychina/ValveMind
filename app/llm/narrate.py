from __future__ import annotations

import json
import math
import re
from typing import Any

from app.params import CheckItem, Narration, ProcessResult

_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")


def _collect_numbers(value: Any) -> set[float]:
    if isinstance(value, bool):
        return set()
    if isinstance(value, (int, float)):
        return {float(value)}
    if isinstance(value, str):
        return {float(token) for token in _NUMBER_RE.findall(value)}
    if hasattr(value, "model_dump"):
        return _collect_numbers(value.model_dump())
    if isinstance(value, dict):
        numbers: set[float] = set()
        for item in value.values():
            numbers |= _collect_numbers(item)
        return numbers
    if isinstance(value, (list, tuple)):
        numbers = set()
        for item in value:
            numbers |= _collect_numbers(item)
        return numbers
    return set()


def _grounded(text: str, allowed: set[float]) -> bool:
    for token in _NUMBER_RE.findall(text):
        value = float(token)
        if not any(math.isclose(value, item, abs_tol=0.01) for item in allowed):
            return False
    return True


def template_narration(
    result_card: dict,
    process: ProcessResult,
    checks: list[CheckItem],
) -> str:
    results = result_card.get("results", {})
    dp = float(results.get("dp_kpa", 0.0))
    pmin = float(results.get("min_pressure_kpa_abs", 0.0))
    verdict = result_card.get("verdict", {}).get("hydraulic_feasible")
    conclusion = (
        "水力可行" if verdict is True else "水力超限" if verdict is False else "不确定/未收敛"
    )
    text = (
        f"结论：{conclusion}。ΔP {dp:.1f} kPa，最低压力 {pmin:.1f} kPa。"
        "该结果是 2D 趋势判断，未做实验验证。"
    )
    if process.missing_info:
        text += f" 工艺待补充：{'、'.join(process.missing_info[:3])}。"
    if checks:
        text += f" 图纸检查 {len(checks)} 项。"
    return text


def _template_result(
    result_card: dict,
    process: ProcessResult,
    checks: list[CheckItem],
) -> Narration:
    return Narration(
        text=template_narration(result_card, process, checks),
        mode="template",
        grounding_ok=False,
    )


def narrate(
    result_card: dict,
    process: ProcessResult,
    checks: list[CheckItem],
    client=None,
) -> Narration:
    if client is None:
        return _template_result(result_card, process, checks)

    payload = {
        "result_card": result_card,
        "process": process.model_dump(),
        "checks": [item.model_dump() for item in checks],
    }
    messages = [
        {
            "role": "system",
            "content": (
                "Explain the result using only the supplied structured data. "
                "Do not invent numbers or mention files/images. "
                "Mark 2D results as trend-level and unvalidated."
            ),
        },
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
    try:
        text = client.chat(messages)
    except Exception:
        return _template_result(result_card, process, checks)

    allowed = (
        _collect_numbers(result_card)
        | _collect_numbers(process)
        | _collect_numbers(checks)
    )
    if not text or not _grounded(text, allowed):
        return _template_result(result_card, process, checks)
    return Narration(text=text, mode="llm", grounding_ok=True)
