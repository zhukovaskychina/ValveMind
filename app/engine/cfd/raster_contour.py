from __future__ import annotations

from pathlib import Path

import numpy as np
import pymupdf

from app.engine.cfd.contour import ContourExtraction

try:
    import cv2
except ImportError:  # pragma: no cover - optional dependency
    cv2 = None

RASTER_AVAILABLE = cv2 is not None

_WALL_ROW_FRACTION = 0.15
_MIN_GAP_PX = 8


def _ink_mask(image: np.ndarray) -> np.ndarray:
    rgb = image.astype(np.int16)
    red = (rgb[:, :, 0] - rgb[:, :, 1] > 40) & (
        rgb[:, :, 0] - rgb[:, :, 2] > 40
    )
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    return ((gray < 100) & ~red).astype(np.uint8)


def _bands(mask: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    bands: list[tuple[int, int]] = []
    start = None
    for index, value in enumerate(mask):
        if value and start is None:
            start = index
        elif not value and start is not None:
            if index - start >= min_len:
                bands.append((start, index - 1))
            start = None
    if start is not None and len(mask) - start >= min_len:
        bands.append((start, len(mask) - 1))
    return bands


def _runs(mask: np.ndarray) -> list[tuple[int, int, int]]:
    padded = np.concatenate(([0], mask.astype(np.int8), [0]))
    diff = np.diff(padded)
    starts = np.where(diff == 1)[0]
    ends = np.where(diff == -1)[0]
    return [(int(a), int(b - 1), int(b - a)) for a, b in zip(starts, ends)]


def _band_extent(
    horizontal: np.ndarray, top: int, bottom: int
) -> tuple[int, int]:
    columns = horizontal[top : bottom + 1].sum(axis=0)
    xs = np.where(columns > 0)[0]
    if len(xs) == 0:
        return 0, horizontal.shape[1] - 1
    return int(xs.min()), int(xs.max())


def _row_span(row_white: np.ndarray) -> tuple[int, int] | None:
    runs = _runs(row_white)
    if not runs:
        return None
    longest = max(runs, key=lambda run: run[2])
    if longest[2] < 40:
        return None
    start, end = longest[0], longest[1]
    for run in sorted(runs, key=lambda run: run[2], reverse=True)[1:]:
        if run[2] < 0.15 * longest[2]:
            continue
        if run[0] > end:
            if run[0] - end - 1 <= 0.35 * longest[2]:
                end = run[1]
        elif run[1] < start:
            if start - run[1] - 1 <= 0.35 * longest[2]:
                start = run[0]
        else:
            start, end = min(start, run[0]), max(end, run[1])
    return start, end


def _passage_span(
    roi: np.ndarray, gap_top: int, gap_bottom: int
) -> tuple[int, int] | None:
    rows = sorted(
        {
            gap_top + int((gap_bottom - gap_top) * 0.3),
            gap_top + int((gap_bottom - gap_top) * 0.7),
        }
    )
    spans = []
    for row in rows:
        span = _row_span(roi[row] == 0)
        if span is not None:
            spans.append(span)
    if not spans:
        return None
    start = max(span[0] for span in spans)
    end = min(span[1] for span in spans)
    if end <= start:
        return None
    return start, end


def _white_fraction(
    roi: np.ndarray, gap_top: int, gap_bottom: int, start: int, end: int
) -> float:
    region = roi[gap_top : gap_bottom + 1, start : end + 1]
    if region.size == 0:
        return 0.0
    return float((region == 0).mean())


def _build_extraction(
    bore_mm: float,
    face_to_face_mm: float,
    upstream_mm: float,
    downstream_mm: float,
    scale: float,
    page: int,
) -> ContourExtraction:
    half = bore_mm / 2
    ring = [
        (-upstream_mm, half),
        (0.0, half),
        (face_to_face_mm, half),
        (face_to_face_mm + downstream_mm, half),
        (face_to_face_mm + downstream_mm, -half),
        (face_to_face_mm, -half),
        (0.0, -half),
        (-upstream_mm, -half),
    ]
    polygon = ring + [ring[0]]
    return ContourExtraction(
        polygon=polygon,
        scale_mm_per_pt=scale,
        vertices=len(polygon) - 1,
        page=page,
        bore_mm=bore_mm,
        method="raster",
    )


def _component_passage(
    roi: np.ndarray,
    page: int,
    face_to_face_mm: float,
    upstream_mm: float,
    downstream_mm: float,
    expected_bore_mm: float | None,
) -> tuple[float, ContourExtraction] | None:
    height, width = roi.shape
    if width < 50 or height < 50:
        return None
    kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT, (max(30, width // 8), 1)
    )
    horizontal = cv2.morphologyEx(roi, cv2.MORPH_OPEN, kernel)
    bands = _bands(horizontal.mean(axis=1) >= _WALL_ROW_FRACTION, min_len=3)
    best: tuple[float, ContourExtraction] | None = None
    for (top_start, top_end), (bottom_start, _) in zip(bands, bands[1:]):
        gap_top, gap_bottom = top_end + 1, bottom_start - 1
        gap_height = gap_bottom - gap_top + 1
        if gap_height < _MIN_GAP_PX or gap_height > 0.5 * height:
            continue
        left, right = _band_extent(horizontal, top_start, top_end)
        if right - left + 1 < 0.3 * width:
            continue
        window = roi[:, left : right + 1]
        span = _passage_span(window, gap_top, gap_bottom)
        if span is None:
            continue
        start, end = span[0] + left, span[1] + left
        passage_width = end - start + 1
        if passage_width < 0.15 * width:
            continue
        scale = face_to_face_mm / passage_width
        bore_mm = gap_height * scale
        if expected_bore_mm and not (
            0.4 * expected_bore_mm <= bore_mm <= 2.0 * expected_bore_mm
        ):
            continue
        fill = _white_fraction(roi, gap_top, gap_bottom, start, end)
        if fill < 0.3:
            continue
        score = fill
        if expected_bore_mm:
            score -= abs(bore_mm - expected_bore_mm) / expected_bore_mm
        extraction = _build_extraction(
            bore_mm,
            face_to_face_mm,
            upstream_mm,
            downstream_mm,
            scale,
            page,
        )
        if best is None or score > best[0]:
            best = (score, extraction)
    return best


def _page_passage(
    image: np.ndarray,
    page: int,
    face_to_face_mm: float,
    upstream_mm: float,
    downstream_mm: float,
    expected_bore_mm: float | None,
) -> tuple[float, ContourExtraction] | None:
    ink = _ink_mask(image)
    height, width = ink.shape
    count, _, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    components = []
    for index in range(1, count):
        x, y, w, h, area = stats[index]
        if area < width * height * 0.0005:
            continue
        if w > 0.9 * width and h > 0.9 * height:
            continue
        if w < 50 or h < 50:
            continue
        components.append((int(area), int(x), int(y), int(w), int(h)))
    components.sort(reverse=True)
    best = None
    for _, x, y, w, h in components[:8]:
        candidate = _component_passage(
            ink[y : y + h, x : x + w],
            page,
            face_to_face_mm,
            upstream_mm,
            downstream_mm,
            expected_bore_mm,
        )
        if candidate is not None and (best is None or candidate[0] > best[0]):
            best = candidate
    return best


def extract_raster_contour(
    pdf_path: Path,
    face_to_face_mm: float,
    upstream_mm: float,
    downstream_mm: float,
    expected_bore_mm: float | None = None,
    dpi: int = 300,
) -> ContourExtraction | None:
    if cv2 is None:
        return None
    doc = pymupdf.open(str(pdf_path))
    try:
        best = None
        for page_index in range(doc.page_count):
            pix = doc[page_index].get_pixmap(dpi=dpi)
            image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                pix.height, pix.width, pix.n
            )[:, :, :3]
            candidate = _page_passage(
                image,
                page_index,
                face_to_face_mm,
                upstream_mm,
                downstream_mm,
                expected_bore_mm,
            )
            if candidate is not None and (best is None or candidate[0] > best[0]):
                best = candidate
        return best[1] if best is not None else None
    finally:
        doc.close()
