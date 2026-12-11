from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Literal

IntentKind = Literal[
    "answer",
    "clarify",
    "start_cfd",
    "rerun",
    "confirm_process",
    "custom_plot",
    "export",
    "ask_knowledge",
]

_KNOWLEDGE_RE = re.compile(r"(标准|条款|规范|GB/T|JB/T|API|ASME|热处理依据|无损依据)", re.IGNORECASE)

_FLOW_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:方|m3/h|m³/h|m\^3/h)", re.IGNORECASE)
_PRESSURE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*MPa", re.IGNORECASE)
_OPENING_RE = re.compile(r"开度\s*(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)
_TEMP_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:°C|℃)", re.IGNORECASE)


@dataclass
class Intent:
    kind: IntentKind
    params: dict = field(default_factory=dict)
    text: str | None = None


def _extract_params(text: str) -> dict:
    params: dict = {}
    if match := _FLOW_RE.search(text):
        params["flow"] = float(match.group(1))
    if match := _PRESSURE_RE.search(text):
        params["outlet_pressure_mpa"] = float(match.group(1))
    if match := _OPENING_RE.search(text):
        params["opening_pct"] = float(match.group(1))
    if match := _TEMP_RE.search(text):
        params["temperature_c"] = float(match.group(1))
    return params


def _rule_intent(text: str) -> Intent:
    lowered = text.lower()
    params = _extract_params(text)

    if "重算" in text or "改开度" in text:
        if "opening_pct" not in params:
            return Intent("clarify", params, text)
        return Intent("rerun", params, text)
    if "确认工艺" in text:
        return Intent("confirm_process", params, text)
    if "导出" in text:
        return Intent("export", params, text)
    if _KNOWLEDGE_RE.search(text):
        return Intent("ask_knowledge", params, text)
    if "画" in text or "图" in text:
        return Intent("custom_plot", params, text)
    if "算" in text or "分析" in text or "cfd" in lowered:
        if "flow" not in params or "outlet_pressure_mpa" not in params:
            if "水力" in text or "性能" in text or "cfd" in lowered:
                return Intent("start_cfd", params, text)
            return Intent("clarify", params, text)
        return Intent("start_cfd", params, text)
    return Intent("answer", params, text)


_PARAM_BOUNDS = {
    "flow": (0.0, 1_000_000.0),
    "outlet_pressure_mpa": (0.0, 1000.0),
    "opening_pct": (0.0, 100.0),
    "temperature_c": (-273.15, 2000.0),
}

_ROUTER_PROMPT = (
    "You route messages for a valve-engineering assistant. Choose exactly one kind:\n"
    "- start_cfd: run a new hydraulic CFD analysis\n"
    "- rerun: rerun the existing case after a parameter change\n"
    "- ask_knowledge: ask about standards, clauses, or documentary evidence\n"
    "- confirm_process: confirm or freeze the process route\n"
    "- custom_plot: request a custom chart from existing results\n"
    "- export: export or download the report\n"
    "- clarify: the request is ambiguous or required information is missing\n"
    "- answer: answer a question about the current drawing or result\n"
    'Return ONLY JSON: {"kind": "...", "params": {...}, "text": "..."}.\n'
    "params may contain only flow (m3/h), outlet_pressure_mpa, opening_pct (0-100), "
    "temperature_c. Include a parameter only when the user stated it explicitly. "
    "Never invent values."
)


def _strip_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[A-Za-z]*\s*", "", text)
        if text.endswith("```"):
            text = text[:-3]
    return text.strip()


def _clean_params(raw) -> dict | None:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        return None
    params: dict = {}
    for key, value in raw.items():
        bounds = _PARAM_BOUNDS.get(key)
        if bounds is None or isinstance(value, bool):
            continue
        if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            continue
        low, high = bounds
        if low <= float(value) <= high:
            params[key] = float(value)
    return params


def _parse_model_intent(response: str) -> Intent | None:
    try:
        data = json.loads(_strip_fence(response))
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    kind = data.get("kind")
    if kind not in IntentKind.__args__:
        return None
    params = _clean_params(data.get("params"))
    if params is None:
        return None
    text = data.get("text")
    if text is not None and not isinstance(text, str):
        text = None
    return Intent(kind, params, text)


def _report_context(report: dict | None) -> dict | None:
    if not isinstance(report, dict):
        return None
    cfd = report.get("cfd")
    if not isinstance(cfd, dict):
        cfd = {}
    return {
        "status": report.get("status"),
        "results": cfd.get("results") or {},
        "verdict": cfd.get("verdict") or {},
    }


def _model_intent(text: str, report: dict | None, client) -> Intent | None:
    payload = {"message": text}
    context = _report_context(report)
    if context is not None:
        payload["last_report"] = context
    try:
        response = client.chat(
            [
                {"role": "system", "content": _ROUTER_PROMPT},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ]
        )
    except Exception:
        return None
    return _parse_model_intent(response)


def route(text: str, report: dict | None = None, client=None) -> Intent:
    if client is not None and text.strip():
        intent = _model_intent(text, report, client)
        if intent is not None:
            return intent
    return _rule_intent(text)
