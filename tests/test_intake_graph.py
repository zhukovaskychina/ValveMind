from app.agent.runs.intake_graph import IntakeTools, build_intake_graph
from app.engine.extract import ExtractionResult
from app.params import DrawingData, ProcessResult


def test_intake_graph_runs_in_order(tmp_path):
    drawing = DrawingData.model_validate({
        "drawing_no": "GV-1", "title": "闸阀装配图",
        "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
                  "opening_pct": 100, "body_material": "WCB"},
    })
    calls = []
    tools = IntakeTools(
        convert=lambda pdf: calls.append("convert") or tmp_path / "page.png",
        extract=lambda png: calls.append("extract") or ExtractionResult(
            drawing_data=drawing, confidence={"valve.dn": 0.95}),
        check=lambda d: calls.append("checks") or [],
        process=lambda d: calls.append("process") or ProcessResult(),
    )
    graph = build_intake_graph(tools, checkpointer=None)
    state = graph.invoke({"job_id": "j1", "run_id": "r1", "pdf_path": "x.pdf",
                          "events": []})
    assert calls == ["convert", "extract", "checks", "process"]
    assert state["extraction"]["drawing_no"] == "GV-1"
    assert [e["stage"] for e in state["events"]][:4] == ["convert", "extract", "checks", "process"]
