from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ValveType = Literal["gate"]
StandardSystem = Literal["GB/T", "ASME"]
Fluid = Literal["water"]
InletType = Literal["velocity", "mass_flow"]
MeshLevel = Literal["coarse", "medium", "fine"]
CheckLevel = Literal["error", "warn", "info"]
ReviewStatus = Literal["draft", "reviewed"]
NarrationMode = Literal["template", "llm"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ValveParams(_Base):
    type: ValveType = "gate"
    dn: int = Field(ge=50, le=600)
    pn: int | None = Field(default=None, ge=10, le=100)
    pressure_class: str | None = None
    standard_system: StandardSystem = "GB/T"
    face_to_face_mm: float = Field(gt=0)
    seat_bore_mm: float | None = Field(default=None, gt=0)
    gate_thickness_mm: float | None = Field(default=None, gt=0)
    opening_pct: float = Field(gt=0, le=100)
    body_material: str = Field(min_length=1)
    trim_material: str | None = None
    end_connection: str | None = None
    operator: str | None = None


class Conditions(_Base):
    fluid: Fluid = "water"
    temperature_c: float = Field(ge=20, le=80)
    inlet_type: InletType = "velocity"
    inlet_velocity_m_s: float | None = Field(default=None, gt=0)
    inlet_mass_flow_kg_s: float | None = Field(default=None, gt=0)
    outlet_pressure_kpa_abs: float = Field(gt=0)
    allowable_dp_kpa: float = Field(gt=0)
    max_velocity_m_s: float = Field(gt=0)
    min_pressure_margin_kpa: float = Field(ge=0)
    upstream_length_d: float = Field(default=5, ge=2, le=20)
    downstream_length_d: float = Field(default=10, ge=2, le=30)
    mesh_level: MeshLevel = "coarse"

    @model_validator(mode="after")
    def _check_inlet_mode(self) -> "Conditions":
        has_velocity = self.inlet_velocity_m_s is not None
        has_mass_flow = self.inlet_mass_flow_kg_s is not None
        if has_velocity and has_mass_flow:
            raise ValueError("only one of inlet_velocity_m_s or inlet_mass_flow_kg_s is allowed")
        if self.inlet_type == "velocity" and not has_velocity:
            raise ValueError("inlet_velocity_m_s is required when inlet_type is velocity")
        if self.inlet_type == "mass_flow" and not has_mass_flow:
            raise ValueError("inlet_mass_flow_kg_s is required when inlet_type is mass_flow")
        return self


class BomLine(_Base):
    item: int = Field(ge=1)
    part_no: str = Field(min_length=1)
    description: str = Field(min_length=1)
    material: str | None = None
    qty: int = Field(gt=0)
    remark: str | None = None


class Dimension(_Base):
    name: str = Field(min_length=1)
    nominal_mm: float = Field(gt=0)
    tolerance: str | None = None


class DrawingData(_Base):
    drawing_no: str | None = None
    title: str | None = None
    revision: str | None = None
    date: str | None = None
    scale: str | None = None
    sheet: str | None = None
    valve: ValveParams
    bom: list[BomLine] = Field(default_factory=list)
    dimensions: list[Dimension] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    heat_treatment: str | None = None
    ndt_requirement: str | None = None
    test_pressure_mpa: float | None = Field(default=None, gt=0)
    surface_roughness: str | None = None


class ProcessOptions(_Base):
    batch_size: int = Field(default=1, ge=1)
    heat_treatment: str = "in-house"
    ndt_level: str = "standard"
    surface_treatment: str = "painted"


class Roi(_Base):
    x0: float = Field(ge=0, le=1)
    y0: float = Field(ge=0, le=1)
    x1: float = Field(ge=0, le=1)
    y1: float = Field(ge=0, le=1)
    page: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _check_span(self) -> "Roi":
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            raise ValueError("roi requires x1>x0 and y1>y0")
        return self


class AnalyzeRequest(_Base):
    drawing_data: DrawingData
    conditions: Conditions
    process: ProcessOptions = Field(default_factory=ProcessOptions)
    roi: Roi | None = None


class CheckItem(_Base):
    level: CheckLevel
    title: str
    detail: str
    source: str | None = None


class ProcessStep(_Base):
    stage: str
    operation: list[str] = Field(default_factory=list)
    equipment: list[str] = Field(default_factory=list)
    control: list[str] = Field(default_factory=list)
    inspection: list[str] = Field(default_factory=list)
    source: list[str] = Field(default_factory=list)


class ProcessResult(_Base):
    route: list[ProcessStep] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    review_status: ReviewStatus = "draft"
    reviewed_by: str | None = None
    reviewed_at: str | None = None
    review_note: str | None = None
    review_filled: dict[str, str] = Field(default_factory=dict)


class CfdGeometryInfo(_Base):
    source: str = "template"
    params: dict[str, float] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)


class CfdMeshInfo(_Base):
    level: str = "coarse"
    cells: int = 0
    check_mesh: str = "pending"
    groups: list[str] = Field(default_factory=list)


class CfdSolverInfo(_Base):
    name: str = "simpleFoam"
    version: str = "pinned-by-image"
    turbulence: str = "kOmegaSST"
    iterations: int = 0
    converged: bool = False


class CfdResults(_Base):
    dp_kpa: float
    kv_100pct: float
    kv_user_opening: float
    q_2d_m2_s: float
    d_char_m: float
    max_velocity_m_s: float
    min_pressure_kpa_abs: float
    cavitation_index: float
    kv_100pct_available: bool = True


class CfdVerdict(_Base):
    hydraulic_feasible: bool | None
    reasons: list[str] = Field(default_factory=list)


class CfdResult(_Base):
    geometry: CfdGeometryInfo
    mesh: CfdMeshInfo
    solver: CfdSolverInfo
    results: CfdResults
    verdict: CfdVerdict
    images: dict[str, str] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    labels: dict[str, str] = Field(default_factory=dict)


class Narration(_Base):
    text: str
    mode: NarrationMode = "template"
    grounding_ok: bool = False


class Report(_Base):
    job_id: str
    status: str
    inputs: dict = Field(default_factory=dict)
    drawing: dict = Field(default_factory=dict)
    extraction: dict = Field(default_factory=dict)
    checks: list[CheckItem] = Field(default_factory=list)
    process: ProcessResult
    cfd: CfdResult
    narration: Narration
    custom_plots: list[dict] = Field(default_factory=list)
    summary: str = ""
    provenance: dict = Field(default_factory=dict)
