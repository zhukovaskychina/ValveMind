from __future__ import annotations

from pathlib import Path

import pymupdf

from app.engine.cfd.contour import ContourExtraction


def _ring(
    bore_mm: float,
    face_to_face_mm: float,
    upstream_mm: float,
    downstream_mm: float,
) -> list[tuple[float, float]]:
    half = bore_mm / 2
    points = [
        (-upstream_mm, half),
        (0.0, half),
        (face_to_face_mm, half),
        (face_to_face_mm + downstream_mm, half),
        (face_to_face_mm + downstream_mm, -half),
        (face_to_face_mm, -half),
        (0.0, -half),
        (-upstream_mm, -half),
    ]
    return points + [points[0]]


def extract_manual_contour(
    pdf_path: Path,
    roi,
    face_to_face_mm: float,
    upstream_mm: float,
    downstream_mm: float,
) -> ContourExtraction | None:
    doc = pymupdf.open(str(pdf_path))
    try:
        if doc.page_count == 0:
            return None
        page_index = min(max(int(roi.page), 0), doc.page_count - 1)
        rect = doc[page_index].rect
        width = (roi.x1 - roi.x0) * rect.width
        height = (roi.y1 - roi.y0) * rect.height
        if width <= 0 or height <= 0:
            return None
        scale = face_to_face_mm / width
        bore_mm = height * scale
        polygon = _ring(bore_mm, face_to_face_mm, upstream_mm, downstream_mm)
        return ContourExtraction(
            polygon=polygon,
            scale_mm_per_pt=scale,
            vertices=len(polygon) - 1,
            page=page_index,
            bore_mm=bore_mm,
            method="manual",
        )
    finally:
        doc.close()
