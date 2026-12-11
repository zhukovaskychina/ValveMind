from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

import httpx
from pydantic import ValidationError

from app.engine.extract import ExtractionResult
from app.params import DrawingData

# Must stay identical to the training prompt in valvemind/prompts.py.
EXTRACTION_PROMPT = """你是阀门图纸抽取助手。只看图和问题，输出一个 JSON 对象。
不要 Markdown，不要解释，不要输出 JSON 以外的文字。
字段：drawing_no, title, project, revision, date, scale, sheet,
valve{type,dn,dn_range,pn,pressure_class,body_material,trim_material,seat_material,
gasket_material,end_connection,operator,face_to_face_mm,height_mm,
design_standard,test_standard},
bom[{item,part_no,description,material,qty,remark}],
dimensions[{name,nominal_mm,tolerance}], notes[]。
BOM 输出图上 BOM 表的全部可见行，按图上顺序；序号读不到时从 1 递增，不要跳号。
看不到的字段用 null，不要编造。type 只能是 gate/ball/globe/check/butterfly/plug。
end_connection 只能是 RF/RTJ/BW/SW/NPT/WAFER。
单一公称尺寸填 dn；图纸给尺寸范围时填 dn_range，dn 用 null。
PN 填 pn；ASME Class 填 pressure_class。两者都看不到就都用 null。
阀体材料填 body_material，阀杆/内件材料填 trim_material，密封面填 seat_material，
垫片填 gasket_material。设计标准填 design_standard，试验标准填 test_standard。
尺寸只填图上明确标注的数值，单位统一为 mm；公差写成字符串，读不到用 null。
"""


class VlmConfigError(ValueError):
    pass


class ExtractionError(ValueError):
    pass


class ExtractionIncomplete(ExtractionError):
    def __init__(self, fields: list[str]):
        self.fields = list(fields)
        super().__init__("图纸缺少或无法使用必填字段：" + ", ".join(self.fields))


class VlmClient(Protocol):
    def complete(self, messages: list[dict]) -> str: ...


class OpenAIVlmClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str | None = None,
        http_client=None,
        timeout: float = 60.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.http_client = http_client
        self.timeout = timeout

    def complete(self, messages: list[dict]) -> str:
        client = self.http_client or httpx
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        response = client.post(
            f"{self.base_url}/chat/completions",
            headers=headers,
            json={"model": self.model, "messages": messages, "temperature": 0},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


def _strip_fence(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[A-Za-z]*\s*", "", text)
        if text.endswith("```"):
            text = text[:-3]
    return text.strip()


def parse_json_output(text: str) -> dict:
    cleaned = _strip_fence(text)
    try:
        data = json.loads(cleaned)
    except (json.JSONDecodeError, TypeError):
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start < 0 or end <= start:
            raise ExtractionError("模型输出不是合法 JSON")
        try:
            data = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ExtractionError(f"模型输出不是合法 JSON：{exc.msg}") from exc
    if not isinstance(data, dict):
        raise ExtractionError("模型输出必须是 JSON 对象")
    return data


def _text(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _number(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _integer(value) -> int | None:
    number = _number(value)
    if number is None or not float(number).is_integer():
        return None
    return int(number)


def _field_name(location) -> str:
    return ".".join(str(part) for part in location if part != "__root__")


def _valve_payload(raw, fallback: DrawingData, warnings: list[str]) -> dict:
    if not isinstance(raw, dict):
        raw = {}
    valve_type = _text(raw.get("type")) or fallback.valve.type
    if valve_type != "gate":
        raise ExtractionError(f"当前演示仅支持闸阀（gate），模型识别为 {valve_type}")
    pressure_class = _text(raw.get("pressure_class"))
    pn = _integer(raw.get("pn"))
    if pressure_class and pn is None:
        standard_system = "ASME"
    else:
        standard_system = fallback.valve.standard_system
    dn_range = _text(raw.get("dn_range"))
    if dn_range and _integer(raw.get("dn")) is None:
        warnings.append(f"图纸标注尺寸范围 {dn_range}，需要确认为具体 DN")
    return {
        "type": "gate",
        "dn": _integer(raw.get("dn")),
        "pn": pn,
        "pressure_class": pressure_class,
        "standard_system": standard_system,
        "face_to_face_mm": _number(raw.get("face_to_face_mm")),
        "seat_bore_mm": _number(raw.get("seat_bore_mm")),
        "gate_thickness_mm": _number(raw.get("gate_thickness_mm")),
        "opening_pct": fallback.valve.opening_pct,
        "body_material": _text(raw.get("body_material")),
        "trim_material": _text(raw.get("trim_material")),
        "end_connection": _text(raw.get("end_connection")),
        "operator": _text(raw.get("operator")),
    }


def _bom_payload(raw, warnings: list[str]) -> list[dict]:
    if not isinstance(raw, list):
        return []
    lines: list[dict] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            warnings.append(f"忽略无法解析的 BOM 行 {index}")
            continue
        line = {
            "item": _integer(item.get("item")) or index,
            "part_no": _text(item.get("part_no")),
            "description": _text(item.get("description")),
            "material": _text(item.get("material")),
            "qty": _integer(item.get("qty")),
            "remark": _text(item.get("remark")),
        }
        if not line["part_no"] or not line["description"] or not line["qty"]:
            warnings.append(f"忽略缺少件号、名称或数量的 BOM 行 {index}")
            continue
        lines.append(line)
    return lines


def _dimension_payload(raw, warnings: list[str]) -> list[dict]:
    if not isinstance(raw, list):
        return []
    dimensions: list[dict] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            warnings.append(f"忽略无法解析的尺寸行 {index}")
            continue
        name = _text(item.get("name"))
        nominal = _number(item.get("nominal_mm"))
        if not name or nominal is None or nominal <= 0:
            warnings.append(f"忽略缺少名称或数值的尺寸行 {index}")
            continue
        dimensions.append(
            {
                "name": name,
                "nominal_mm": nominal,
                "tolerance": _text(item.get("tolerance")),
            }
        )
    return dimensions


def _notes_payload(raw) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [text for text in (_text(item) for item in raw) if text]


def to_drawing_data(
    payload: dict, fallback: DrawingData
) -> tuple[DrawingData, list[str]]:
    warnings: list[str] = []
    data = {
        "drawing_no": _text(payload.get("drawing_no")),
        "title": _text(payload.get("title")),
        "revision": _text(payload.get("revision")),
        "date": _text(payload.get("date")),
        "scale": _text(payload.get("scale")),
        "sheet": _text(payload.get("sheet")),
        "valve": _valve_payload(payload.get("valve"), fallback, warnings),
        "bom": _bom_payload(payload.get("bom"), warnings),
        "dimensions": _dimension_payload(payload.get("dimensions"), warnings),
        "notes": _notes_payload(payload.get("notes")),
    }
    if _text(payload.get("project")):
        warnings.append("图纸项目字段未进入运行时结构")
    try:
        drawing = DrawingData.model_validate(data)
    except ValidationError as exc:
        fields = sorted({_field_name(error["loc"]) for error in exc.errors()})
        raise ExtractionIncomplete(fields) from exc
    return drawing, warnings


def _confidence(drawing: DrawingData) -> dict[str, float]:
    values = {
        "drawing.drawing_no": drawing.drawing_no,
        "valve.dn": drawing.valve.dn,
        "valve.pn": drawing.valve.pn,
        "valve.body_material": drawing.valve.body_material,
        "valve.face_to_face_mm": drawing.valve.face_to_face_mm,
    }
    return {
        key: 0.9 if value not in (None, "") else 0.0
        for key, value in values.items()
    }


class VlmExtractor:
    def __init__(
        self,
        client: VlmClient,
        fallback: DrawingData,
        prompt: str = EXTRACTION_PROMPT,
    ):
        self.client = client
        self.fallback = fallback
        self.prompt = prompt

    def _messages(self, page_png: Path) -> list[dict]:
        image = base64.b64encode(Path(page_png).read_bytes()).decode("ascii")
        return [
            {"role": "system", "content": self.prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "请抽取这张阀门图纸，只输出 JSON。"},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{image}"},
                    },
                ],
            },
        ]

    def extract(self, page_png: Path) -> ExtractionResult:
        messages = self._messages(page_png)
        raw = self.client.complete(messages)
        try:
            payload = parse_json_output(raw)
        except ExtractionError as exc:
            messages = messages + [
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": (
                        f"上次输出不是合法 JSON（{exc}）。"
                        "请只输出一个 JSON 对象，不要 Markdown 或解释。"
                    ),
                },
            ]
            payload = parse_json_output(self.client.complete(messages))
        drawing, warnings = to_drawing_data(payload, self.fallback)
        return ExtractionResult(
            drawing_data=drawing,
            confidence=_confidence(drawing),
            evidence={},
            warnings=warnings,
        )


def _is_local(base_url: str) -> bool:
    host = (urlparse(base_url).hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1"}


def build_vlm_extractor_from_env(fallback: DrawingData) -> VlmExtractor:
    base_url = os.getenv("VALVEMIND_VLM_BASE_URL", "").strip()
    model = os.getenv("VALVEMIND_VLM_MODEL", "").strip()
    if not base_url or not model:
        raise VlmConfigError(
            "VALVEMIND_VLM_BASE_URL 和 VALVEMIND_VLM_MODEL 必须配置"
        )
    allow_remote = os.getenv("VALVEMIND_VLM_ALLOW_REMOTE", "").lower() in {
        "1",
        "true",
        "yes",
    }
    if not _is_local(base_url) and not allow_remote:
        raise VlmConfigError(
            "VLM 端点必须是本机地址；外部端点需设置 VALVEMIND_VLM_ALLOW_REMOTE=1"
        )
    return VlmExtractor(
        OpenAIVlmClient(
            base_url,
            model,
            api_key=os.getenv("VALVEMIND_VLM_API_KEY") or None,
            timeout=float(os.getenv("VALVEMIND_VLM_TIMEOUT", "60")),
        ),
        fallback=fallback,
    )
