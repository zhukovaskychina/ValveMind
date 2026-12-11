import json
from pathlib import Path

import pytest

from app.engine.vlm import (
    ExtractionError,
    ExtractionIncomplete,
    OpenAIVlmClient,
    VlmConfigError,
    VlmExtractor,
    build_vlm_extractor_from_env,
)
from app.params import DrawingData

FALLBACK = DrawingData.model_validate(
    json.loads(Path("app/demo/sample_params.json").read_text(encoding="utf-8"))[
        "drawing_data"
    ]
)


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def complete(self, messages):
        self.calls.append(messages)
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


def payload(**valve):
    return {
        "drawing_no": "VLM-001",
        "title": "测试闸阀",
        "valve": {
            "type": "gate",
            "dn": 200,
            "pn": 16,
            "face_to_face_mm": 350,
            "body_material": "WCB",
            **valve,
        },
        "bom": [
            {
                "item": 1,
                "part_no": "1",
                "description": "BODY",
                "material": "WCB",
                "qty": 1,
            }
        ],
        "notes": ["装配后按 GB/T 13927 试压。"],
    }


def test_valid_payload_maps_to_drawing_data(tmp_path):
    page = tmp_path / "page.png"
    page.write_bytes(b"png")
    extractor = VlmExtractor(FakeClient([json.dumps(payload())]), fallback=FALLBACK)
    result = extractor.extract(page)
    assert result.drawing_data.drawing_no == "VLM-001"
    assert result.drawing_data.valve.dn == 200
    assert result.drawing_data.valve.face_to_face_mm == 350
    assert result.drawing_data.valve.opening_pct == FALLBACK.valve.opening_pct
    assert result.drawing_data.bom[0].part_no == "1"


def test_fenced_json_is_parsed(tmp_path):
    page = tmp_path / "page.png"
    page.write_bytes(b"png")
    fenced = "```json\n" + json.dumps(payload()) + "\n```"
    extractor = VlmExtractor(FakeClient([fenced]), fallback=FALLBACK)
    assert extractor.extract(page).drawing_data.valve.dn == 200


def test_invalid_json_retries_once(tmp_path):
    page = tmp_path / "page.png"
    page.write_bytes(b"png")
    client = FakeClient(["not json", json.dumps(payload())])
    extractor = VlmExtractor(client, fallback=FALLBACK)
    extractor.extract(page)
    assert len(client.calls) == 2


def test_invalid_json_twice_raises(tmp_path):
    page = tmp_path / "page.png"
    page.write_bytes(b"png")
    extractor = VlmExtractor(FakeClient(["bad", "still bad"]), fallback=FALLBACK)
    with pytest.raises(ExtractionError):
        extractor.extract(page)


def test_missing_required_field_raises_incomplete(tmp_path):
    page = tmp_path / "page.png"
    page.write_bytes(b"png")
    data = payload()
    data["valve"].pop("dn")
    extractor = VlmExtractor(FakeClient([json.dumps(data)]), fallback=FALLBACK)
    with pytest.raises(ExtractionIncomplete) as exc:
        extractor.extract(page)
    assert "valve.dn" in str(exc.value)


def test_non_gate_valve_is_rejected(tmp_path):
    page = tmp_path / "page.png"
    page.write_bytes(b"png")
    extractor = VlmExtractor(
        FakeClient([json.dumps(payload(type="ball"))]), fallback=FALLBACK
    )
    with pytest.raises(ExtractionError, match="gate"):
        extractor.extract(page)


class FakeHttp:
    def __init__(self):
        self.requests = []

    def post(self, url, headers=None, json=None, timeout=None):
        self.requests.append((url, headers, json, timeout))
        return self

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": "{}"}}]}


def test_openai_client_sends_image_and_model():
    http = FakeHttp()
    client = OpenAIVlmClient(
        "http://127.0.0.1:8001/v1",
        "valvemind-qwen3vl",
        api_key="k",
        http_client=http,
    )
    client.complete(
        [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "抽取"},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,AAAA"},
                    },
                ],
            }
        ]
    )
    url, headers, body, _ = http.requests[0]
    assert url == "http://127.0.0.1:8001/v1/chat/completions"
    assert headers["Authorization"] == "Bearer k"
    assert body["model"] == "valvemind-qwen3vl"
    assert body["messages"][0]["content"][1]["image_url"]["url"].startswith(
        "data:image/png;base64,"
    )


def test_env_builder_requires_config(monkeypatch):
    monkeypatch.delenv("VALVEMIND_VLM_BASE_URL", raising=False)
    monkeypatch.delenv("VALVEMIND_VLM_MODEL", raising=False)
    with pytest.raises(VlmConfigError):
        build_vlm_extractor_from_env(FALLBACK)


def test_env_builder_rejects_remote_without_opt_in(monkeypatch):
    monkeypatch.setenv("VALVEMIND_VLM_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("VALVEMIND_VLM_MODEL", "m")
    monkeypatch.delenv("VALVEMIND_VLM_ALLOW_REMOTE", raising=False)
    with pytest.raises(VlmConfigError):
        build_vlm_extractor_from_env(FALLBACK)


def test_env_builder_accepts_localhost(monkeypatch):
    monkeypatch.setenv("VALVEMIND_VLM_BASE_URL", "http://127.0.0.1:8001/v1")
    monkeypatch.setenv("VALVEMIND_VLM_MODEL", "m")
    extractor = build_vlm_extractor_from_env(FALLBACK)
    assert isinstance(extractor, VlmExtractor)
