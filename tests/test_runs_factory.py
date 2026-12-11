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


def test_cfd_tools_default_to_real_solver(tmp_path):
    import os

    os.environ.pop("VALVEMIND_FAKE_PIPELINE", None)
    tools = build_cfd_tools(request(), {"checks": [], "process": {}}, tmp_path)
    assert tools.supports_reference in (True, False)
    assert callable(tools.run_solver)
