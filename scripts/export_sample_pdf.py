from __future__ import annotations

from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
SVG_PATH = ROOT / "app" / "web" / "sample-drawing.svg"
PDF_PATH = ROOT / "app" / "demo" / "sample.pdf"


def export_sample_pdf(svg_path: Path = SVG_PATH, pdf_path: Path = PDF_PATH) -> Path:
    doc = pymupdf.open(stream=svg_path.read_bytes(), filetype="svg")
    pdf_bytes = doc.convert_to_pdf()
    doc.close()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = pdf_path.with_suffix(".pdf.tmp")
    tmp.write_bytes(pdf_bytes)
    tmp.replace(pdf_path)
    return pdf_path


def main() -> None:
    path = export_sample_pdf()
    print(f"wrote {path} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
