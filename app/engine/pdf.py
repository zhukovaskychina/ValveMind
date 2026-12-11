from __future__ import annotations

from pathlib import Path

import pymupdf


def render_first_page(
    pdf_path: str | Path, out_dir: str | Path, dpi: int = 110
) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(str(pdf_path))
    try:
        pix = doc[0].get_pixmap(dpi=dpi)
        out = out_dir / "page.png"
        pix.save(str(out))
        return out
    finally:
        doc.close()
