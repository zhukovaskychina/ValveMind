from pathlib import Path
from app.engine.extract import MockExtractor
from app.params import DrawingData


def sample_drawing():
    return DrawingData.model_validate({
        "drawing_no": "GV-1", "title": "闸阀装配图",
        "valve": {"type": "gate", "dn": 150, "pn": 16, "face_to_face_mm": 280,
                  "opening_pct": 100, "body_material": "WCB"},
    })


def test_mock_extractor_returns_drawing_data(tmp_path: Path):
    result = MockExtractor(sample_drawing()).extract(tmp_path / "page.png")
    assert result.drawing_data.drawing_no == "GV-1"
    assert result.confidence["valve.dn"] >= 0.9
    assert result.warnings == []
