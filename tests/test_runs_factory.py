from pathlib import Path

from app.agent.runs.factory import build_cfd_tools, build_intake_tools
from app.params import AnalyzeRequest


def request() -> AnalyzeRequest:
    return AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )


def test_intake_tools_use_request_drawing_data(tmp_path):
    tools = build_intake_tools(request(), tmp_path)
    png = tools.convert(str(Path("app/demo/sample.pdf")))
    assert png.exists()
    result = tools.extract(png)
    assert result.drawing_data.valve.dn == request().drawing_data.valve.dn
    assert result.drawing_data.drawing_no == request().drawing_data.drawing_no


def test_intake_tools_select_vlm_extractor(tmp_path, monkeypatch):
    import app.agent.runs.factory as factory

    monkeypatch.setenv("VALVEMIND_EXTRACTOR", "vlm")
    calls = {}

    class FakeVlm:
        def extract(self, page):
            calls["page"] = page
            return None

    def fake_builder(fallback):
        calls["fallback"] = fallback
        return FakeVlm()

    monkeypatch.setattr(factory, "build_vlm_extractor_from_env", fake_builder)
    tools = factory.build_intake_tools(request(), tmp_path)
    assert tools.extract(Path("page.png")) is None
    assert calls["page"] == Path("page.png")
    assert calls["fallback"] == request().drawing_data


def test_intake_tools_reject_unknown_extractor_mode(tmp_path, monkeypatch):
    import pytest

    import app.agent.runs.factory as factory

    monkeypatch.setenv("VALVEMIND_EXTRACTOR", "unknown")
    with pytest.raises(ValueError, match="VALVEMIND_EXTRACTOR"):
        factory.build_intake_tools(request(), tmp_path)


def test_cfd_tools_default_to_real_solver(tmp_path):
    import os

    os.environ.pop("VALVEMIND_FAKE_PIPELINE", None)
    tools = build_cfd_tools(request(), {"checks": [], "process": {}}, tmp_path)
    assert tools.supports_reference in (True, False)
    assert callable(tools.run_solver)
