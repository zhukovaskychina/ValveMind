from __future__ import annotations

from pathlib import Path

import yaml

from app.engine.process.normalize import normalize_material, normalize_standard
from app.params import DrawingData, ProcessOptions, ProcessResult, ProcessStep


def _stage_name(stage: dict) -> str:
    return str(stage.get("name") or stage.get("id") or "")


def _step_from_entry(stage: dict, entry: dict, source: list[str]) -> ProcessStep:
    return ProcessStep(
        stage=_stage_name(stage),
        operation=list(entry.get("operations", [])),
        equipment=list(entry.get("equipment", [])),
        control=list(entry.get("controls", [])),
        inspection=list(entry.get("inspections", [])),
        source=source,
    )


def analyze_process(
    drawing: DrawingData,
    options: ProcessOptions,
    rules_path: Path = Path("app/engine/process/rules.gate.yaml"),
) -> ProcessResult:
    rules = yaml.safe_load(Path(rules_path).read_text(encoding="utf-8")) or {}
    route: list[ProcessStep] = []
    missing_info: list[str] = []
    matched_bom: set[int] = set()

    for stage in rules.get("stages", []):
        applies_to = [str(x).upper() for x in stage.get("applies_to", [])]
        if not applies_to:
            operations = list(stage.get("operations", []))
            source = [f"rule:{stage.get('id', 'stage')}"]
            standard = stage.get("test_standard")
            for note_index, note in enumerate(drawing.notes):
                normalized = normalize_standard(note)
                if normalized == "GB/T 13927":
                    standard = normalized
                    source.append(f"notes[{note_index}]")
            if standard:
                operations = [op for op in operations if op != "壳体/密封试验"]
                if not any(standard in op for op in operations):
                    operations.append(f"壳体/密封试验（{standard}）")
            route.append(
                ProcessStep(
                    stage=_stage_name(stage),
                    operation=operations,
                    source=source,
                )
            )
            continue

        by_material = stage.get("by_material", {}) or {}
        for bom_index, line in enumerate(drawing.bom):
            description = line.description.upper()
            if not any(token in description for token in applies_to):
                continue
            matched_bom.add(bom_index)
            normalized = normalize_material(line.material)
            entry = by_material.get(normalized) if normalized else None
            if entry is None and line.material:
                entry = by_material.get(line.material)
            if entry is None:
                missing_info.append(
                    f"{_stage_name(stage)}材料未匹配：{line.material or '未注明'}"
                )
                continue
            route.append(_step_from_entry(stage, entry, [f"BOM[{line.item}]"]))

    for bom_index, line in enumerate(drawing.bom):
        if bom_index not in matched_bom:
            missing_info.append(
                f"BOM 项未匹配工艺阶段：{line.item} {line.description}"
            )

    if not drawing.heat_treatment:
        missing_info.append("热处理制度未注明")
    if not drawing.ndt_requirement:
        missing_info.append("NDT 抽检比例未注明")
    if not drawing.surface_roughness:
        missing_info.append("密封面粗糙度未注明")

    risks: list[str] = []
    if drawing.valve.opening_pct < 100:
        risks.append("闸阀部分开度仅作趋势，不建议长期节流")

    review_status = rules.get("review_status", "draft")
    if review_status not in ("draft", "reviewed"):
        review_status = "draft"

    return ProcessResult(
        route=route,
        missing_info=missing_info,
        risks=risks,
        assumptions=["process options v1 仅记录，不改变路线"],
        review_status=review_status,
        reviewed_by=rules.get("reviewed_by"),
    )
