from __future__ import annotations

from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.params import DrawingData


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drawing_data: DrawingData
    confidence: dict[str, float] = Field(default_factory=dict)
    evidence: dict[str, dict] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class Extractor(Protocol):
    def extract(self, page_png: Path) -> ExtractionResult: ...


def default_drawing() -> DrawingData:
    return DrawingData.model_validate(
        {
            "drawing_no": "DEMO-GV-150",
            "title": "闸阀装配图（合成样例）",
            "valve": {
                "type": "gate",
                "dn": 150,
                "pn": 16,
                "face_to_face_mm": 280,
                "opening_pct": 100,
                "body_material": "WCB",
                "trim_material": "13Cr",
            },
            "bom": [
                {"item": 1, "part_no": "1", "description": "BODY", "material": "WCB", "qty": 1},
                {"item": 2, "part_no": "2", "description": "GATE", "material": "13Cr", "qty": 1},
            ],
            "notes": ["装配后按 GB/T 13927 进行壳体压力试验。"],
        }
    )


class MockExtractor:
    def __init__(self, sample: DrawingData | None = None):
        self.sample = sample

    def extract(self, page_png: Path) -> ExtractionResult:
        drawing = self.sample or default_drawing()
        confidence = {
            "drawing.drawing_no": 0.95,
            "valve.dn": 0.98,
            "valve.pn": 0.97,
            "valve.opening_pct": 0.96,
        }
        evidence = {
            "valve.dn": {"page": 1, "text": f"DN{drawing.valve.dn}"},
            "valve.pn": {"page": 1, "text": f"PN{drawing.valve.pn}"},
        }
        return ExtractionResult(
            drawing_data=drawing,
            confidence=confidence,
            evidence=evidence,
        )
