from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf

_EDGE_TOL = 0.5
_MIN_WIDTH = 50.0
_MIN_HEIGHT = 10.0


@dataclass(frozen=True)
class ContourExtraction:
    polygon: list[tuple[float, float]]
    scale_mm_per_pt: float
    vertices: int
    page: int
    bore_mm: float
    method: str = "vector"


def _same_point(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return abs(a[0] - b[0]) <= 1e-6 and abs(a[1] - b[1]) <= 1e-6


def _subpaths(drawing: dict) -> list[list[tuple[float, float]]]:
    paths: list[list[tuple[float, float]]] = []
    current: list[tuple[float, float]] = []
    for item in drawing["items"]:
        if item[0] != "l":
            if len(current) >= 4:
                paths.append(current)
            current = []
            continue
        start = (float(item[1].x), float(item[1].y))
        end = (float(item[2].x), float(item[2].y))
        if current and not _same_point(current[-1], start):
            if len(current) >= 4:
                paths.append(current)
            current = []
        if not current:
            current = [start]
        current.append(end)
    if len(current) >= 4:
        paths.append(current)
    return paths


def _bbox(points: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def _signed_area(points: list[tuple[float, float]]) -> float:
    total = 0.0
    for i in range(len(points)):
        x0, y0 = points[i]
        x1, y1 = points[(i + 1) % len(points)]
        total += x0 * y1 - x1 * y0
    return total / 2.0


def _edge(points, x_target: float) -> list[tuple[float, float]]:
    return [p for p in points if abs(p[0] - x_target) <= _EDGE_TOL]


def _is_flow_candidate(points: list[tuple[float, float]]) -> bool:
    x_min, y_min, x_max, y_max = _bbox(points)
    width = x_max - x_min
    height = y_max - y_min
    if width < _MIN_WIDTH or height < _MIN_HEIGHT:
        return False
    left = _edge(points, x_min)
    right = _edge(points, x_max)
    if len(left) < 2 or len(right) < 2:
        return False
    left_len = max(p[1] for p in left) - min(p[1] for p in left)
    right_len = max(p[1] for p in right) - min(p[1] for p in right)
    if left_len < _MIN_HEIGHT or right_len < _MIN_HEIGHT:
        return False
    if abs(left_len - right_len) > 0.2 * max(left_len, right_len):
        return False
    left_center = (max(p[1] for p in left) + min(p[1] for p in left)) / 2
    right_center = (max(p[1] for p in right) + min(p[1] for p in right)) / 2
    if abs(left_center - right_center) > 0.1 * height:
        return False
    # A flow passage is far longer than its inlet/outlet edge; a body outline or
    # a plain rectangle is not.
    return width >= 1.5 * max(left_len, right_len)


def _contains(
    outer: tuple[float, float, float, float],
    inner: tuple[float, float, float, float],
) -> bool:
    return (
        outer[0] - _EDGE_TOL <= inner[0]
        and outer[1] - _EDGE_TOL <= inner[1]
        and outer[2] + _EDGE_TOL >= inner[2]
        and outer[3] + _EDGE_TOL >= inner[3]
    )


def _candidate(
    pdf_path: Path,
) -> tuple[list[tuple[float, float]], int] | None:
    doc = pymupdf.open(pdf_path)
    try:
        found: list[tuple] = []
        for page_index in range(doc.page_count):
            for drawing in doc[page_index].get_drawings():
                if drawing.get("fill") is None:
                    continue
                for points in _subpaths(drawing):
                    if not _is_flow_candidate(points):
                        continue
                    found.append(
                        (
                            points,
                            page_index,
                            abs(_signed_area(points)),
                            _bbox(points),
                        )
                    )
        if not found:
            return None
        max_width = max(item[3][2] - item[3][0] for item in found)
        widest = [
            item
            for item in found
            if item[3][2] - item[3][0] >= max_width * 0.95
        ]
        nested = [
            item
            for item in widest
            if any(
                other is not item
                and _contains(other[3], item[3])
                and other[2] > item[2] * 1.2
                for other in widest
            )
        ]
        best = (
            min(nested, key=lambda item: item[2])
            if nested
            else max(widest, key=lambda item: item[2])
        )
        return best[0], best[1]
    finally:
        doc.close()


def _walk(
    loop: list[tuple[float, float]], start: int, end: int
) -> list[tuple[float, float]]:
    result: list[tuple[float, float]] = []
    index = start
    while True:
        result.append(loop[index])
        if index == end:
            return result
        index = (index + 1) % len(loop)


def _index_of(loop, point) -> int:
    for i, candidate in enumerate(loop):
        if _same_point(candidate, point):
            return i
    raise ValueError(f"{point} not in contour")


def _simplify(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    result: list[tuple[float, float]] = []
    for point in points:
        if result and _same_point(result[-1], point):
            continue
        result.append(point)
    if len(result) > 1 and _same_point(result[0], result[-1]):
        result.pop()
    while len(result) > 3:
        changed = False
        kept: list[tuple[float, float]] = []
        count = len(result)
        for i, point in enumerate(result):
            prev = result[(i - 1) % count]
            nxt = result[(i + 1) % count]
            cross = (point[0] - prev[0]) * (nxt[1] - point[1]) - (
                point[1] - prev[1]
            ) * (nxt[0] - point[0])
            between = (
                min(prev[0], nxt[0]) - 1e-9
                <= point[0]
                <= max(prev[0], nxt[0]) + 1e-9
                and min(prev[1], nxt[1]) - 1e-9
                <= point[1]
                <= max(prev[1], nxt[1]) + 1e-9
            )
            if abs(cross) <= 1e-9 and between:
                changed = True
                continue
            kept.append(point)
        if not changed:
            break
        result = kept
    return result


def _assemble(
    loop: list[tuple[float, float]],
    face_to_face_mm: float,
    upstream_mm: float,
    downstream_mm: float,
) -> list[tuple[float, float]]:
    x_min = min(p[0] for p in loop)
    x_max = max(p[0] for p in loop)
    left = _edge(loop, x_min)
    right = _edge(loop, x_max)
    left_top = min(left, key=lambda p: p[1])
    left_bottom = max(left, key=lambda p: p[1])
    right_top = min(right, key=lambda p: p[1])
    right_bottom = max(right, key=lambda p: p[1])

    i_left_top = _index_of(loop, left_top)
    i_left_bottom = _index_of(loop, left_bottom)
    i_right_top = _index_of(loop, right_top)
    i_right_bottom = _index_of(loop, right_bottom)

    n = len(loop)
    forward_to_top = (i_right_top - i_left_top) % n
    forward_to_bottom = (i_left_bottom - i_left_top) % n
    if forward_to_bottom < forward_to_top:
        loop = loop[::-1]
        i_left_top = _index_of(loop, left_top)
        i_left_bottom = _index_of(loop, left_bottom)
        i_right_top = _index_of(loop, right_top)
        i_right_bottom = _index_of(loop, right_bottom)

    raw: list[tuple[float, float]] = [(-upstream_mm, left_top[1])]
    raw.extend(_walk(loop, i_left_top, i_right_top))
    raw.append((face_to_face_mm + downstream_mm, right_top[1]))
    raw.append((face_to_face_mm + downstream_mm, right_bottom[1]))
    raw.extend(_walk(loop, i_right_bottom, i_left_bottom))
    raw.append((-upstream_mm, left_bottom[1]))
    ring = _simplify(raw)
    return ring + [ring[0]]


def extract_fluid_contour(
    pdf_path: Path,
    face_to_face_mm: float,
    upstream_mm: float,
    downstream_mm: float,
) -> ContourExtraction | None:
    pdf_path = Path(pdf_path)
    found = _candidate(pdf_path)
    if found is None:
        return None
    points, page = found

    x_min, _, x_max, _ = _bbox(points)
    width = x_max - x_min
    if width <= 0:
        return None
    scale = face_to_face_mm / width

    left = _edge(points, x_min)
    y_ref = (max(p[1] for p in left) + min(p[1] for p in left)) / 2
    loop = [
        ((x - x_min) * scale, (y_ref - y) * scale) for x, y in points
    ]
    bore_mm = (max(p[1] for p in left) - min(p[1] for p in left)) * scale
    polygon = _assemble(loop, face_to_face_mm, upstream_mm, downstream_mm)
    return ContourExtraction(
        polygon=polygon,
        scale_mm_per_pt=scale,
        vertices=len(polygon) - 1,
        page=page,
        bore_mm=bore_mm,
    )
