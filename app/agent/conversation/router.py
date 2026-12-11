from __future__ import annotations

import json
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


def route(text: str, report: dict | None = None, client=None) -> Intent:
    intent = _rule_intent(text)
    if client is None or intent.kind != "answer":
        return intent

    try:
        response = client.chat(
            [
                {
                    "role": "system",
                    "content": (
                        "Classify the user's intent as one of: answer, clarify, start_cfd, "
                        "rerun, confirm_process, custom_plot, export, ask_knowledge. Return "
                        "JSON with kind, params, text. Never invent parameters."
                    ),
                },
                {"role": "user", "content": text},
            ]
        )
        data = json.loads(response)
        kind = data.get("kind")
        if kind in IntentKind.__args__:
            return Intent(kind, data.get("params", {}), data.get("text"))
    except Exception:
        pass
    return intent
