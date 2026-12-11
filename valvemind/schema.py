from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ValveType = Literal["gate", "ball", "globe", "check", "butterfly", "plug"]
EndConnection = Literal["RF", "RTJ", "BW", "SW", "NPT", "WAFER"]
Operator = Literal[
    "handwheel",
    "gear",
    "pneumatic",
    "electric",
    "automatic",
    "lever",
    "lever / gear",
    "handwheel / wrench",
]


class ValveSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: ValveType | None = None
    dn: int | None = None
    dn_range: str | None = None
    pn: int | None = None
    pressure_class: str | None = None
    body_material: str | None = None
    trim_material: str | None = None
    seat_material: str | None = None
    gasket_material: str | None = None
    end_connection: EndConnection | None = None
    operator: Operator | None = None
    face_to_face_mm: float | None = None
    height_mm: float | None = None
    design_standard: str | None = None
    test_standard: str | None = None


class BomLine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item: int
    part_no: str
    description: str
    material: str | None = None
    qty: int
    remark: str | None = None


class Dimension(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    nominal_mm: float
    tolerance: str | None = None


class DrawingGT(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drawing_no: str | None = None
    title: str | None = None
    project: str | None = None
    revision: str | None = None
    date: str | None = None
    scale: str | None = None
    sheet: str | None = None
    valve: ValveSpec
    bom: list[BomLine] = Field(default_factory=list)
    dimensions: list[Dimension] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def drawing_json_schema() -> dict:
    return DrawingGT.model_json_schema()
