from __future__ import annotations

from app.params import CheckItem, DrawingData


def run_checks(drawing: DrawingData) -> list[CheckItem]:
    items: list[CheckItem] = []

    if not drawing.drawing_no:
        items.append(CheckItem(
            level="warn", title="缺少图号",
            detail="标题栏图号为空，报告追溯可能不完整。",
            source="drawing.drawing_no",
        ))
    if not drawing.title:
        items.append(CheckItem(
            level="warn", title="缺少图名",
            detail="标题栏图名为空。",
            source="drawing.title",
        ))
    if not drawing.bom:
        items.append(CheckItem(
            level="warn", title="BOM 为空",
            detail="未提供 BOM，无法核对零件号与数量。",
            source="drawing.bom",
        ))

    part_nos = [line.part_no for line in drawing.bom]
    duplicate_parts = sorted({p for p in part_nos if part_nos.count(p) > 1})
    if duplicate_parts:
        items.append(CheckItem(
            level="error", title="BOM 零件号重复",
            detail=f"重复零件号：{', '.join(duplicate_parts)}",
            source="drawing.bom",
        ))

    item_numbers = [line.item for line in drawing.bom]
    duplicate_items = sorted({i for i in item_numbers if item_numbers.count(i) > 1})
    if duplicate_items:
        items.append(CheckItem(
            level="error", title="BOM 序号重复",
            detail=f"重复序号：{', '.join(map(str, duplicate_items))}",
            source="drawing.bom",
        ))

    bad_dimensions = [d.name for d in drawing.dimensions if d.nominal_mm <= 0]
    if bad_dimensions:
        items.append(CheckItem(
            level="error", title="尺寸数值非正",
            detail=f"以下尺寸数值不大于 0：{', '.join(bad_dimensions)}",
            source="drawing.dimensions",
        ))

    if not drawing.heat_treatment:
        items.append(CheckItem(
            level="warn", title="缺少热处理要求",
            detail="图纸未注明热处理/硬度，工艺路线需补充。",
            source="drawing.heat_treatment",
        ))
    if not drawing.ndt_requirement:
        items.append(CheckItem(
            level="warn", title="缺少无损检测要求",
            detail="图纸未注明 NDT 方法或比例。",
            source="drawing.ndt_requirement",
        ))
    if drawing.test_pressure_mpa is None:
        items.append(CheckItem(
            level="warn", title="缺少试验压力",
            detail="图纸未注明壳体/密封试验压力。",
            source="drawing.test_pressure_mpa",
        ))
    if not drawing.surface_roughness:
        items.append(CheckItem(
            level="warn", title="缺少表面粗糙度",
            detail="图纸未注明密封面/加工面粗糙度。",
            source="drawing.surface_roughness",
        ))

    if drawing.valve.seat_bore_mm is None:
        items.append(CheckItem(
            level="info", title="缺少阀座孔径",
            detail="CFD 将使用标准表或 0.9D 默认值，并写入假设。",
            source="valve.seat_bore_mm",
        ))
    if drawing.valve.gate_thickness_mm is None:
        items.append(CheckItem(
            level="info", title="缺少闸板厚度",
            detail="CFD 将使用标准表或 0.08D 默认值，并写入假设。",
            source="valve.gate_thickness_mm",
        ))

    if not any(("GB/T 13927" in note) or ("API 598" in note) for note in drawing.notes):
        items.append(CheckItem(
            level="warn", title="缺少压力试验标准",
            detail="技术要求中未找到 GB/T 13927 或 API 598。",
            source="drawing.notes",
        ))

    return items
