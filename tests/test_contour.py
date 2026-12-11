from pathlib import Path

import pymupdf
import pytest

from app.engine.cfd.contour import extract_fluid_contour


def _make_pdf(
    path: Path,
    inner: list[tuple[float, float]],
    outer: list[tuple[float, float]] | None = None,
) -> Path:
    if outer is None:
        outer = [(100, 100), (300, 100), (300, 300), (100, 300), (100, 100)]
    doc = pymupdf.open()
    page = doc.new_page(width=400, height=400)
    shape = page.new_shape()
    shape.draw_polyline([pymupdf.Point(*p) for p in outer])
    shape.draw_polyline([pymupdf.Point(*p) for p in inner])
    shape.finish(color=(0, 0, 0), fill=(0, 0, 0), even_odd=True)
    shape.commit()
    doc.save(path)
    doc.close()
    return path


def test_extract_contour_from_sample_drawing():
    result = extract_fluid_contour(
        Path("app/demo/sample.pdf"),
        face_to_face_mm=280,
        upstream_mm=750,
        downstream_mm=1500,
    )
    assert result is not None
    xs = [p[0] for p in result.polygon]
    ys = [p[1] for p in result.polygon]
    assert min(xs) == pytest.approx(-750, abs=1e-6)
    assert max(xs) == pytest.approx(1780, abs=1e-6)
    assert result.scale_mm_per_pt == pytest.approx(1.0, abs=0.05)
    assert max(ys) >= 80
    assert min(ys) <= -80
    assert len(result.polygon) >= 8
    assert result.polygon[0] == result.polygon[-1]


def test_contour_follows_the_drawn_passage(tmp_path):
    narrow = _make_pdf(
        tmp_path / "narrow.pdf",
        [(100, 180), (300, 180), (300, 220), (100, 220), (100, 180)],
    )
    wide = _make_pdf(
        tmp_path / "wide.pdf",
        [(100, 160), (300, 160), (300, 240), (100, 240), (100, 160)],
    )
    a = extract_fluid_contour(narrow, 200, 100, 100)
    b = extract_fluid_contour(wide, 200, 100, 100)
    assert a is not None and b is not None
    height_a = max(p[1] for p in a.polygon) - min(p[1] for p in a.polygon)
    height_b = max(p[1] for p in b.polygon) - min(p[1] for p in b.polygon)
    assert height_a == pytest.approx(40, abs=1.0)
    assert height_b == pytest.approx(80, abs=1.0)
    assert a.polygon != b.polygon


def test_inner_passage_wins_over_body_outline(tmp_path):
    outer = [(100, 100), (500, 100), (500, 300), (100, 300), (100, 100)]
    inner = [
        (100, 180), (500, 180), (500, 220), (400, 220),
        (400, 260), (200, 260), (200, 220), (100, 220), (100, 180),
    ]
    path = _make_pdf(tmp_path / "nested.pdf", inner, outer=outer)
    result = extract_fluid_contour(path, 400, 100, 100)
    assert result is not None
    ys = [p[1] for p in result.polygon]
    assert max(ys) <= 60
    assert min(ys) <= -55
    assert result.bore_mm == pytest.approx(40, abs=1)


def test_plain_page_has_no_contour(tmp_path):
    path = tmp_path / "plain.pdf"
    doc = pymupdf.open()
    doc.new_page(width=400, height=400)
    doc.save(path)
    doc.close()
    assert extract_fluid_contour(path, 280, 750, 1500) is None
