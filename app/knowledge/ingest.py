from __future__ import annotations

import hashlib
import os
import re
from datetime import date
from pathlib import Path

from app.knowledge.store import KnowledgeStore

REQUIRED_META = (
    "doc_id",
    "title",
    "standard",
    "version",
    "effective_date",
    "source",
    "sensitivity",
    "language",
)
_DOC_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_CLAUSE = re.compile(
    r"^\s*#*\s*(?P<clause>\d{1,2}(?:\.\d{1,2}){1,3})\s*[、.．:：\s-]+\s*(?P<section>.*)$"
)
_LETTER_CLAUSE = re.compile(
    r"^\s*#*\s*(?P<clause>[A-Z]\.\d+(?:\.\d+)*)\s*[、.．:：\s-]+\s*(?P<section>.*)$"
)
_CHINESE_CLAUSE = re.compile(
    r"^\s*第\s*(?P<clause>[0-9一二三四五六七八九十百.]+)\s*条\s*(?P<section>.*)$"
)
_HEADING = re.compile(r"^\s*#{1,6}\s+(?P<section>\S.*)$")


class KnowledgeError(ValueError):
    """Invalid or unsupported knowledge ingestion input."""


def validate_meta(raw: dict) -> dict:
    missing = [key for key in REQUIRED_META if not str(raw.get(key, "")).strip()]
    if missing:
        raise KnowledgeError(f"missing metadata: {', '.join(missing)}")
    doc_id = str(raw["doc_id"]).strip()
    if not _DOC_ID.fullmatch(doc_id):
        raise KnowledgeError("doc_id must match [A-Za-z0-9][A-Za-z0-9._-]{0,79}")
    sensitivity = str(raw["sensitivity"]).strip().lower()
    if sensitivity not in {"public", "internal"}:
        raise KnowledgeError("sensitivity must be public or internal")
    try:
        effective = date.fromisoformat(str(raw["effective_date"]).strip()).isoformat()
    except ValueError as exc:
        raise KnowledgeError("effective_date must be YYYY-MM-DD") from exc
    tags = raw.get("tags", [])
    if isinstance(tags, str):
        tags = [part.strip() for part in re.split(r"[,，、;；]", tags) if part.strip()]
    if not isinstance(tags, list):
        raise KnowledgeError("tags must be a list or comma-separated string")
    kind = str(raw.get("kind", "standard")).strip().lower()
    if kind not in {"standard", "rule"}:
        raise KnowledgeError("kind must be standard or rule")
    return {
        "doc_id": doc_id,
        "title": str(raw["title"]).strip(),
        "standard": str(raw["standard"]).strip(),
        "version": str(raw["version"]).strip(),
        "effective_date": effective,
        "source": str(raw["source"]).strip(),
        "sensitivity": sensitivity,
        "language": str(raw["language"]).strip(),
        "kind": kind,
        "tags": [str(tag).strip() for tag in tags if str(tag).strip()],
        "context": str(raw.get("context", "")).strip(),
    }


def _ocr_page(page) -> str | None:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return None
    try:
        pix = page.get_pixmap(dpi=200)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        text = pytesseract.image_to_string(
            image, lang=os.getenv("VALVEMIND_OCR_LANG", "chi_sim+eng")
        )
    except Exception as exc:
        raise KnowledgeError(f"OCR failed: {exc}") from exc
    return text if text.strip() else None


def extract_pages(file_name: str, data: bytes) -> list[tuple[int, str]]:
    suffix = Path(file_name or "").suffix.lower()
    if suffix == ".pdf":
        try:
            import pymupdf as fitz
        except ImportError as exc:
            raise KnowledgeError("PDF ingestion requires PyMuPDF") from exc
        try:
            doc = fitz.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise KnowledgeError("unable to read PDF") from exc
        pages = []
        ocr_unavailable = False
        try:
            for index, page in enumerate(doc, start=1):
                text = page.get_text("text")
                if not text.strip():
                    text = _ocr_page(page) or ""
                    if not text:
                        ocr_unavailable = True
                        continue
                pages.append((index, text))
        finally:
            doc.close()
        if not pages:
            if ocr_unavailable:
                raise KnowledgeError(
                    "PDF contains no extractable text; OCR requires pytesseract and Pillow"
                )
            raise KnowledgeError("PDF contains no extractable text")
        return pages
    if suffix in {".txt", ".md", ".markdown"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
        if not text.strip():
            raise KnowledgeError("file is empty")
        return [(1, text)]
    raise KnowledgeError("only PDF, TXT, and Markdown files are supported")


def match_clause(line: str) -> tuple[str, str] | None:
    match = _CHINESE_CLAUSE.match(line)
    if match:
        return match.group("clause"), match.group("section").strip()
    match = _LETTER_CLAUSE.match(line)
    if match:
        return match.group("clause"), match.group("section").strip()
    match = _CLAUSE.match(line)
    if match:
        first = int(match.group("clause").split(".")[0])
        if first <= 99:
            return match.group("clause"), match.group("section").strip()
    return None


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    if not paragraphs:
        paragraphs = [text.strip()] if text.strip() else []
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            while start < len(paragraph):
                end = min(start + max_chars, len(paragraph))
                chunks.append(paragraph[start:end].strip())
                if end >= len(paragraph):
                    break
                start = max(end - overlap, start + 1)
            continue
        candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            current = paragraph
    if current:
        chunks.append(current.strip())
    return [chunk for chunk in chunks if chunk]


def chunk_text(
    text: str,
    *,
    page: int | None = None,
    max_chars: int = 1200,
    overlap: int = 100,
) -> list[dict]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sections: list[dict] = []
    current = {"clause": "", "section": "", "lines": []}
    for line in lines:
        clause = match_clause(line)
        if clause:
            if any(part.strip() for part in current["lines"]):
                sections.append(current)
            current = {"clause": clause[0], "section": clause[1], "lines": []}
            continue
        heading = _HEADING.match(line)
        if heading:
            if any(part.strip() for part in current["lines"]):
                sections.append(current)
            current = {"clause": "", "section": heading.group("section").strip(), "lines": []}
            continue
        current["lines"].append(line)
    if any(part.strip() for part in current["lines"]):
        sections.append(current)

    chunks: list[dict] = []
    for section in sections:
        body = "\n".join(section["lines"]).strip()
        if not body:
            continue
        parts = [body] if len(body) <= max_chars else _split_long(body, max_chars, overlap)
        for index, part in enumerate(parts):
            chunks.append(
                {
                    "clause": section["clause"],
                    "section": section["section"],
                    "page": page,
                    "text": part,
                    "metadata": {"part": index + 1, "parts": len(parts)},
                }
            )
    if not chunks:
        body = text.strip()
        if body:
            chunks = [
                {"clause": "", "section": "", "page": page, "text": part, "metadata": {"part": i + 1}}
                for i, part in enumerate(
                    [body] if len(body) <= max_chars else _split_long(body, max_chars, overlap)
                )
            ]
    return chunks


def chunk_pages(
    pages: list[tuple[int, str]],
    *,
    max_chars: int = 1200,
    overlap: int = 100,
) -> list[dict]:
    chunks: list[dict] = []
    for page, text in pages:
        chunks.extend(chunk_text(text, page=page, max_chars=max_chars, overlap=overlap))
    return chunks


def _rrf_fuse(
    lexical: list[dict], semantic: list[dict], limit: int, rank_constant: int = 60
) -> list[dict]:
    scores: dict[str, float] = {}
    hits: dict[str, dict] = {}
    for items in (lexical, semantic):
        for rank, hit in enumerate(items, start=1):
            key = hit.get("id") or f"{hit.get('doc_id')}:{hit.get('chunk_id')}"
            scores[key] = scores.get(key, 0.0) + 1.0 / (rank_constant + rank)
            hits.setdefault(key, hit)
    ordered = sorted(scores, key=lambda key: scores[key], reverse=True)[:limit]
    fused = []
    for key in ordered:
        item = dict(hits[key])
        item["score"] = round(scores[key], 6)
        fused.append(item)
    return fused


class KnowledgeService:
    def __init__(self, store: KnowledgeStore, files_dir: str | Path, embedder=None):
        self.store = store
        self.files_dir = Path(files_dir)
        self.embedder = embedder

    def _embed(self, texts: list[str]) -> list[list[float]] | None:
        if self.embedder is None or not texts:
            return None
        try:
            vectors = self.embedder.embed(texts)
        except Exception:
            return None
        return vectors if len(vectors) == len(texts) else None

    def ingest(
        self, file_name: str, data: bytes, meta: dict, force: bool = False
    ) -> dict:
        normalized = validate_meta(meta)
        digest = hashlib.sha256(data).hexdigest()
        if not force:
            existing = self.store.find_by_hash(digest)
            if existing:
                raise KnowledgeError(
                    f"duplicate content already ingested as {existing}; pass force to override"
                )
        normalized["content_hash"] = digest
        pages = extract_pages(file_name, data)
        chunks = chunk_pages(pages)
        if not chunks:
            raise KnowledgeError("no text chunks produced")
        suffix = Path(file_name or "").suffix.lower() or ".bin"
        target_dir = self.files_dir / normalized["doc_id"]
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"source{suffix}"
        target.write_bytes(data)
        return self.store.upsert_doc(
            normalized,
            chunks,
            file_name=Path(file_name).name,
            file_path=str(target),
            vectors=self._embed([chunk["text"] for chunk in chunks]),
        )

    def rebuild_vectors(self) -> int:
        if self.embedder is None:
            return 0
        pairs = self.store.chunk_texts()
        if not pairs:
            return 0
        vectors: list[list[float]] = []
        for start in range(0, len(pairs), 64):
            batch = [text for _chunk_id, text in pairs[start : start + 64]]
            try:
                embedded = self.embedder.embed(batch)
            except Exception:
                return 0
            if len(embedded) != len(batch):
                return 0
            vectors.extend(embedded)
        return self.store.set_vectors(
            [(chunk_id, vector) for (chunk_id, _text), vector in zip(pairs, vectors)]
        )

    def search(self, query: str, filters: dict | None = None, k: int = 6, public_only: bool = True) -> list[dict]:
        lexical = self.store.search(
            query, filters=filters, k=k, public_only=public_only
        )
        if self.embedder is None:
            return lexical
        query_vectors = self._embed([query])
        if not query_vectors:
            return lexical
        semantic = self.store.vector_search(
            query_vectors[0], filters=filters, k=k, public_only=public_only
        )
        if not semantic:
            return lexical
        return _rrf_fuse(lexical, semantic, limit=k)

    def list_docs(
        self,
        include_internal: bool = False,
        offset: int = 0,
        limit: int | None = None,
        query: str | None = None,
    ) -> list[dict]:
        return self.store.list_docs(
            include_internal=include_internal,
            offset=offset,
            limit=limit,
            query=query,
        )

    def get_doc(self, doc_id: str) -> dict | None:
        return self.store.get_doc(doc_id)

    def delete_doc(self, doc_id: str) -> bool:
        doc = self.store.get_doc(doc_id)
        if doc is None:
            return False
        file_path = (doc.get("file_path") or "").strip()
        if file_path:
            path = Path(file_path)
            try:
                if path.resolve().is_relative_to(self.files_dir.resolve()):
                    path.unlink(missing_ok=True)
            except (OSError, ValueError):
                pass
        return self.store.delete_doc(doc_id)
