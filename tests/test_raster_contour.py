import json
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("cv2")

from app.engine.cfd.raster_contour import extract_raster_contour  # noqa: E402
from app.params import AnalyzeRequest  # noqa: E402


def image_only_pdf(tmp_path: Path) -> Path:
    source = pymupdf.open("app/demo/sample.pdf")
    page = source[0]
    pix = page.get_pixmap(dpi=200)
    png = pix.tobytes("png")
    rect = page.rect
    source.close()

    doc = pymupdf.open()
    target = doc.new_page(width=rect.width, height=rect.height)
    target.insert_image(target.rect, stream=png)
    path = tmp_path / "scan.pdf"
    doc.save(path)
    doc.close()
    return path


def test_image_pdf_yields_passage(tmp_path):
    path = image_only_pdf(tmp_path)
    result = extract_raster_contour(
        path, 280, 750, 1500, expected_bore_mm=135, dpi=200
    )
    assert result is not None
    assert result.method == "raster"
    assert result.page == 0
    assert 70 <= result.bore_mm <= 110
    xs = [point[0] for point in result.polygon]
    assert min(xs) == pytest.approx(-750)
    assert max(xs) == pytest.approx(280 + 1500)


def test_blank_pdf_yields_none(tmp_path):
    doc = pymupdf.open()
    doc.new_page()
    path = tmp_path / "blank.pdf"
    doc.save(path)
    doc.close()
    assert extract_raster_contour(path, 280, 750, 1500, dpi=200) is None


def test_geometry_falls_back_to_raster(tmp_path):
    from app.engine.cfd.geometry import build_geometry

    request = AnalyzeRequest.model_validate_json(
        Path("app/demo/sample_params.json").read_text(encoding="utf-8")
    )
    path = image_only_pdf(tmp_path)
    geometry = build_geometry(
        request.drawing_data.valve,
        request.conditions,
        drawing_path=path,
    )
    assert geometry.source == "drawing"
    assert any("光栅" in item for item in geometry.assumptions)
