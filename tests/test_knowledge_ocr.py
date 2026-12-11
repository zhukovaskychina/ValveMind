import pymupdf
import pytest

from app.knowledge import ingest
from app.knowledge.ingest import KnowledgeError, extract_pages


def _blank_pdf() -> bytes:
    doc = pymupdf.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


def test_textless_pdf_falls_back_to_ocr(monkeypatch):
    monkeypatch.setattr(ingest, "_ocr_page", lambda page: "第 1 条 范围\n本文件适用于阀门。")
    pages = extract_pages("scan.pdf", _blank_pdf())
    assert pages == [(1, "第 1 条 范围\n本文件适用于阀门。")]


def test_textless_pdf_without_ocr_reports_reason(monkeypatch):
    monkeypatch.setattr(ingest, "_ocr_page", lambda page: None)
    with pytest.raises(KnowledgeError, match="OCR"):
        extract_pages("scan.pdf", _blank_pdf())
