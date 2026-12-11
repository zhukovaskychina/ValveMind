from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from pathlib import Path

from app.params import Conditions, ValveParams


@dataclass(frozen=True)
class StandardDims:
    dn: int
    pn: int
    face_to_face_mm: float
    seat_bore_mm: float | None
    gate_thickness_mm: float | None


@dataclass
class GeometrySpec:
    polygon: list[tuple[float, float]]
    boundaries: dict[str, list[tuple[int, int]]]
    params: dict[str, float]
    assumptions: list[str]
    source: str = "template"


def load_dimensions(path: Path) -> dict[tuple[int, int], StandardDims]:
    lines = [
        line
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    result: dict[tuple[int, int], StandardDims] = {}
    for row in csv.DictReader(lines):
        seat = (row.get("seat_bore_mm") or "").strip()
        gate = (row.get("gate_thickness_mm") or "").strip()
        dims = StandardDims(
            dn=int(row["dn"]),
            pn=int(row["pn"]),
            face_to_face_mm=float(row["face_to_face_mm"]),
            seat_bore_mm=float(seat) if seat else None,
            gate_thickness_mm=float(gate) if gate else None,
        )
        result[(dims.dn, dims.pn)] = dims
    return result


def build_geometry(
    valve: ValveParams,
    conditions: Conditions,
    table_path: Path = Path("data/standards/gate_valve_dimensions.csv"),
    drawing_path: Path | None = None,
    roi=None,
) -> GeometrySpec:
    pn = valve.pn if valve.pn is not None else 16
    dimensions = load_dimensions(table_path)
    key = (valve.dn, pn)
    if key not in dimensions:
        raise KeyError(key)
    dims = dimensions[key]

    dn = float(valve.dn)
    assumptions: list[str] = []
    if valve.pn is None:
        assumptions.append("pn 未注明，按 PN16 标准表 demo 值取值")

    if valve.seat_bore_mm is not None:
        seat_bore = float(valve.seat_bore_mm)
    elif dims.seat_bore_mm is not None:
        seat_bore = float(dims.seat_bore_mm)
        assumptions.append("seat_bore_mm 未在图纸注明，采用标准表 demo 值")
    else:
        seat_bore = 0.9 * dn
        assumptions.append("seat_bore_mm 缺失，按 0.9D 取值")

    if valve.gate_thickness_mm is not None:
        gate_thickness = float(valve.gate_thickness_mm)
    elif dims.gate_thickness_mm is not None:
        gate_thickness = float(dims.gate_thickness_mm)
        assumptions.append("gate_thickness_mm 未在图纸注明，采用标准表 demo 值")
    else:
        gate_thickness = 0.08 * dn
        assumptions.append("gate_thickness_mm 缺失，按 0.08D 取值")

    face_to_face = float(valve.face_to_face_mm)
    upstream = float(conditions.upstream_length_d) * dn
    downstream = float(conditions.downstream_length_d) * dn
    pipe_h = dn
    cavity_h = 1.2 * dn
    half_pipe = pipe_h / 2
    half_cavity = cavity_h / 2
    gap = float(valve.opening_pct) / 100.0 * seat_bore
    gate_bottom = -half_pipe + float(valve.opening_pct) / 100.0 * pipe_h
    if gate_bottom >= half_cavity:
        gate_bottom = half_cavity - 1e-6
        assumptions.append("开度对应的闸板缺口超过阀腔高度，按全开处理")

    x_gate = face_to_face / 2
    x_left = x_gate - gate_thickness / 2
    x_right = x_gate + gate_thickness / 2

    polygon = [
        (-upstream, half_pipe),
        (0.0, half_pipe),
        (0.0, half_cavity),
        (x_left, half_cavity),
        (x_left, gate_bottom),
        (x_right, gate_bottom),
        (x_right, half_cavity),
        (face_to_face, half_cavity),
        (face_to_face, half_pipe),
        (face_to_face + downstream, half_pipe),
        (face_to_face + downstream, -half_pipe),
        (face_to_face, -half_pipe),
        (face_to_face, -half_cavity),
        (0.0, -half_cavity),
        (0.0, -half_pipe),
        (-upstream, -half_pipe),
        (-upstream, half_pipe),
    ]

    boundaries = {
        "inlet": [(15, 16)],
        "outlet": [(9, 10)],
        "wall": [
            (0, 1),
            (1, 2),
            (2, 3),
            (6, 7),
            (7, 8),
            (10, 11),
            (11, 12),
            (12, 13),
            (13, 14),
            (14, 15),
        ],
        "gate": [(3, 4), (4, 5), (5, 6)],
    }

    params = {
        "dn": dn,
        "pn": float(pn),
        "face_to_face_mm": face_to_face,
        "seat_bore_mm": seat_bore,
        "gate_thickness_mm": gate_thickness,
        "gap_mm": gap,
        "upstream_mm": upstream,
        "downstream_mm": downstream,
        "cavity_h_mm": cavity_h,
        "pipe_h_mm": pipe_h,
    }

    if drawing_path is not None:
        from app.engine.cfd.contour import extract_fluid_contour

        extraction = None
        if roi is not None:
            from app.engine.cfd.manual_contour import extract_manual_contour

            extraction = extract_manual_contour(
                drawing_path, roi, face_to_face, upstream, downstream
            )
            if extraction is None:
                assumptions.append("用户框选区域无效，回退自动轮廓提取")
        if extraction is None:
            extraction = extract_fluid_contour(
                drawing_path, face_to_face, upstream, downstream
            )
        if extraction is None and os.getenv("VALVEMIND_RASTER_CONTOUR", "1") != "0":
            from app.engine.cfd import raster_contour

            if raster_contour.RASTER_AVAILABLE:
                extraction = raster_contour.extract_raster_contour(
                    drawing_path,
                    face_to_face,
                    upstream,
                    downstream,
                    expected_bore_mm=seat_bore if seat_bore > 0 else None,
                )
            else:
                assumptions.append(
                    "未能从图纸提取矢量轮廓；光栅提取不可用"
                    "（未安装 opencv-python-headless）"
                )
        if extraction is not None:
            params["gap_mm"] = extraction.bore_mm
            params["contour_bore_mm"] = extraction.bore_mm
            method = getattr(extraction, "method", "vector")
            source_label = {
                "raster": "光栅扫描",
                "manual": "用户框选",
            }.get(method, "矢量路径")
            unit = "mm/px" if method == "raster" else "mm/pt"
            assumptions.append(
                f"2D 流体轮廓从图纸 {Path(drawing_path).name} "
                f"第 {extraction.page + 1} 页{source_label}提取："
                f"{extraction.vertices} 个顶点，"
                f"比例 {extraction.scale_mm_per_pt:.3f} {unit}，"
                f"流道高 {extraction.bore_mm:.1f} mm"
            )
            assumptions.append("闸板开度按图纸剖面所示流道计算，不单独建模")
            if seat_bore > 0:
                deviation = abs(extraction.bore_mm - seat_bore) / seat_bore
                if deviation > 0.25:
                    assumptions.append(
                        f"图纸流道高 {extraction.bore_mm:.1f} mm 与阀座通径 "
                        f"{seat_bore:.1f} mm 偏差 {deviation:.0%}，"
                        "CFD 与 Kv 均按图纸流道计算"
                    )
            if float(valve.opening_pct) < 100:
                assumptions.append(
                    "开度 <100%，图纸轮廓不随开度变化，100% 参考 Kv 不可用"
                )
            return GeometrySpec(
                polygon=extraction.polygon,
                boundaries={"inlet": [], "outlet": [], "wall": [], "gate": []},
                params=params,
                assumptions=assumptions,
                source="manual" if method == "manual" else "drawing",
            )
        assumptions.append("未能从图纸提取闭合流体轮廓，回退模板几何")

    assumptions.append("2D 中截面模板；几何为 demo 近似，未做实验验证")

    return GeometrySpec(
        polygon=polygon,
        boundaries=boundaries,
        params=params,
        assumptions=assumptions,
    )
