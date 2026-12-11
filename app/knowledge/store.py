from __future__ import annotations

import json
import math
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

_FILTER_COLUMNS = {
    "standard": "d.standard",
    "clause": "c.clause",
    "kind": "d.kind",
    "source": "d.source",
    "sensitivity": "d.sensitivity",
    "version": "d.version",
    "language": "d.language",
}

_STOP = re.compile(r"(的|了|和|与|及|或|在|对|是|有|什么|怎么|如何|请问|一下|吗|呢|吧)")
_RUN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*|[一-鿿]+")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _excerpt(text: str, limit: int = 360) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def query_terms(query: str) -> list[str]:
    cleaned = _STOP.sub(" ", query or "")
    terms: list[str] = []
    for run in _RUN.findall(cleaned):
        if run[0].isascii():
            terms.append(run.lower())
            continue
        if len(run) <= 4:
            terms.append(run)
            continue
        for size in (4, 3, 2):
            for i in range(0, len(run) - size + 1):
                terms.append(run[i : i + size])
    seen: set[str] = set()
    out: list[str] = []
    for term in terms:
        term = term.strip()
        if len(term) < 2 or term in seen:
            continue
        seen.add(term)
        out.append(term)
        if len(out) >= 24:
            break
    return out


class KnowledgeStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self.fts_enabled = self._init_schema()
        if self.fts_enabled and self.count_docs():
            self._rebuild_fts()

    def _create_fts(self) -> bool:
        try:
            self._conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
                    doc_id UNINDEXED,
                    title,
                    standard,
                    clause,
                    tags,
                    text,
                    tokenize='trigram'
                )
                """
            )
            self._conn.commit()
            return True
        except sqlite3.OperationalError:
            try:
                self._conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
                        doc_id UNINDEXED,
                        title,
                        standard,
                        clause,
                        tags,
                        text
                    )
                    """
                )
                self._conn.commit()
                return True
            except sqlite3.OperationalError:
                return False

    def _init_schema(self) -> bool:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS knowledge_docs (
                doc_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                standard TEXT NOT NULL,
                version TEXT NOT NULL,
                effective_date TEXT NOT NULL,
                source TEXT NOT NULL,
                sensitivity TEXT NOT NULL,
                language TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'standard',
                tags_json TEXT NOT NULL DEFAULT '[]',
                context TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'current',
                file_name TEXT,
                file_path TEXT,
                content_hash TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                clause TEXT NOT NULL DEFAULT '',
                section TEXT NOT NULL DEFAULT '',
                page INTEGER,
                text TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            );
            CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_doc
                ON knowledge_chunks(doc_id, chunk_index);
            CREATE INDEX IF NOT EXISTS idx_knowledge_docs_status
                ON knowledge_docs(status, sensitivity);
            CREATE TABLE IF NOT EXISTS knowledge_vectors (
                chunk_id INTEGER PRIMARY KEY,
                doc_id TEXT NOT NULL,
                vector_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_knowledge_vectors_doc
                ON knowledge_vectors(doc_id);
            """
        )
        try:
            columns = {
                row["name"]
                for row in self._conn.execute("PRAGMA table_info(knowledge_docs)")
            }
            if "content_hash" not in columns:
                self._conn.execute(
                    "ALTER TABLE knowledge_docs ADD COLUMN content_hash TEXT NOT NULL DEFAULT ''"
                )
                self._conn.commit()
        except sqlite3.OperationalError:
            pass
        enabled = self._create_fts()
        if not enabled:
            return False
        try:
            columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(knowledge_fts)")}
        except sqlite3.OperationalError:
            return False
        if "tags" not in columns:
            try:
                self._conn.execute("DROP TABLE knowledge_fts")
            except sqlite3.OperationalError:
                return False
            return self._create_fts()
        return True

    def _rebuild_fts(self) -> None:
        if not self.fts_enabled:
            return
        rows = self._conn.execute(
            """
            SELECT c.id, c.doc_id, c.clause, c.text, d.title, d.standard, d.tags_json
            FROM knowledge_chunks c JOIN knowledge_docs d ON d.doc_id = c.doc_id
            """
        ).fetchall()
        with self._conn:
            self._conn.execute("DELETE FROM knowledge_fts")
            for row in rows:
                tags = " ".join(json.loads(row["tags_json"] or "[]"))
                self._conn.execute(
                    """
                    INSERT INTO knowledge_fts(rowid, doc_id, title, standard, clause, tags, text)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["id"],
                        row["doc_id"],
                        row["title"],
                        row["standard"],
                        row["clause"],
                        tags,
                        row["text"],
                    ),
                )

    def count_docs(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM knowledge_docs").fetchone()
        return int(row["n"]) if row else 0

    def upsert_doc(
        self,
        meta: dict,
        chunks: list[dict],
        file_name: str | None = None,
        file_path: str | None = None,
        vectors: list[list[float]] | None = None,
    ) -> dict:
        doc_id = meta["doc_id"]
        now = _now()
        with self._lock, self._conn:
            if self._conn.execute(
                "SELECT 1 FROM knowledge_docs WHERE doc_id = ?", (doc_id,)
            ).fetchone():
                self._conn.execute("DELETE FROM knowledge_chunks WHERE doc_id = ?", (doc_id,))
                self._conn.execute("DELETE FROM knowledge_vectors WHERE doc_id = ?", (doc_id,))
                if self.fts_enabled:
                    self._conn.execute("DELETE FROM knowledge_fts WHERE doc_id = ?", (doc_id,))
            if meta.get("version"):
                self._conn.execute(
                    """
                    UPDATE knowledge_docs
                    SET status = 'superseded', updated_at = ?
                    WHERE standard = ? AND doc_id <> ? AND status = 'current'
                      AND version <> ?
                    """,
                    (now, meta["standard"], doc_id, meta["version"]),
                )
            self._conn.execute(
                """
                INSERT INTO knowledge_docs
                (doc_id, title, standard, version, effective_date, source,
                 sensitivity, language, kind, tags_json, context, status,
                 file_name, file_path, content_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'current', ?, ?, ?, ?, ?)
                ON CONFLICT(doc_id) DO UPDATE SET
                    title = excluded.title,
                    standard = excluded.standard,
                    version = excluded.version,
                    effective_date = excluded.effective_date,
                    source = excluded.source,
                    sensitivity = excluded.sensitivity,
                    language = excluded.language,
                    kind = excluded.kind,
                    tags_json = excluded.tags_json,
                    context = excluded.context,
                    status = 'current',
                    file_name = excluded.file_name,
                    file_path = excluded.file_path,
                    content_hash = excluded.content_hash,
                    updated_at = excluded.updated_at
                """,
                (
                    doc_id,
                    meta["title"],
                    meta["standard"],
                    meta["version"],
                    meta["effective_date"],
                    meta["source"],
                    meta["sensitivity"],
                    meta["language"],
                    meta.get("kind", "standard"),
                    json.dumps(meta.get("tags", []), ensure_ascii=False),
                    meta.get("context", ""),
                    file_name,
                    file_path,
                    meta.get("content_hash", ""),
                    now,
                    now,
                ),
            )
            chunk_ids = []
            for index, chunk in enumerate(chunks):
                cur = self._conn.execute(
                    """
                    INSERT INTO knowledge_chunks
                    (doc_id, chunk_index, clause, section, page, text, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc_id,
                        index,
                        chunk.get("clause", ""),
                        chunk.get("section", ""),
                        chunk.get("page"),
                        chunk["text"],
                        json.dumps(chunk.get("metadata", {}), ensure_ascii=False),
                    ),
                )
                chunk_ids.append(cur.lastrowid)
                if self.fts_enabled:
                    tags = " ".join(meta.get("tags", []))
                    self._conn.execute(
                        """
                        INSERT INTO knowledge_fts(rowid, doc_id, title, standard, clause, tags, text)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            cur.lastrowid,
                            doc_id,
                            meta["title"],
                            meta["standard"],
                            chunk.get("clause", ""),
                            tags,
                            chunk["text"],
                        ),
                    )
            if vectors:
                for chunk_id, vector in zip(chunk_ids, vectors):
                    self._conn.execute(
                        """
                        INSERT INTO knowledge_vectors (chunk_id, doc_id, vector_json)
                        VALUES (?, ?, ?)
                        """,
                        (chunk_id, doc_id, json.dumps(vector)),
                    )
        return self.get_doc(doc_id) or {}

    def list_docs(
        self,
        include_internal: bool = False,
        offset: int = 0,
        limit: int | None = None,
        query: str | None = None,
    ) -> list[dict]:
        clauses = [] if include_internal else ["d.sensitivity = 'public'"]
        params: list = []
        if query:
            pattern = f"%{query.strip()}%"
            clauses.append(
                "(d.title LIKE ? OR d.standard LIKE ? OR d.doc_id LIKE ?"
                " OR d.tags_json LIKE ? OR EXISTS("
                "SELECT 1 FROM knowledge_chunks c2"
                " WHERE c2.doc_id = d.doc_id"
                " AND (c2.text LIKE ? OR c2.section LIKE ?)))"
            )
            params.extend([pattern] * 6)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        paging = ""
        if limit is not None:
            paging = " LIMIT ? OFFSET ?"
            params.extend([max(1, int(limit)), max(0, int(offset))])
        with self._lock:
            rows = self._conn.execute(
                f"""
                SELECT d.*, COUNT(c.id) AS chunk_count
                FROM knowledge_docs d
                LEFT JOIN knowledge_chunks c ON c.doc_id = d.doc_id
                {where}
                GROUP BY d.doc_id
                ORDER BY d.updated_at DESC
                {paging}
                """,
                params,
            ).fetchall()
            return [self._doc_row(row, with_chunks=False) for row in rows]

    def find_by_hash(self, content_hash: str) -> str | None:
        if not content_hash:
            return None
        with self._lock:
            row = self._conn.execute(
                "SELECT doc_id FROM knowledge_docs WHERE content_hash = ? LIMIT 1",
                (content_hash,),
            ).fetchone()
        return row["doc_id"] if row else None

    def rebuild_index(self) -> int:
        self._rebuild_fts()
        return self.count_docs()

    def get_doc(self, doc_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM knowledge_docs WHERE doc_id = ?", (doc_id,)
            ).fetchone()
            if row is None:
                return None
            return self._doc_row(row, with_chunks=True)

    def _doc_row(self, row: sqlite3.Row, with_chunks: bool) -> dict:
        doc = {
            "doc_id": row["doc_id"],
            "title": row["title"],
            "standard": row["standard"],
            "version": row["version"],
            "effective_date": row["effective_date"],
            "source": row["source"],
            "sensitivity": row["sensitivity"],
            "language": row["language"],
            "kind": row["kind"],
            "tags": json.loads(row["tags_json"] or "[]"),
            "context": row["context"] or "",
            "status": row["status"],
            "file_name": row["file_name"],
            "file_path": row["file_path"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        if "chunk_count" in row.keys():
            doc["chunk_count"] = int(row["chunk_count"] or 0)
        if with_chunks:
            chunks = self._conn.execute(
                """
                SELECT id, clause, section, page, text, metadata_json
                FROM knowledge_chunks WHERE doc_id = ? ORDER BY chunk_index, id
                """,
                (row["doc_id"],),
            ).fetchall()
            doc["chunk_count"] = len(chunks)
            doc["chunks"] = [
                {
                    "id": chunk["id"],
                    "clause": chunk["clause"] or "全文",
                    "section": chunk["section"] or "",
                    "page": chunk["page"],
                    "text": chunk["text"],
                    "excerpt": _excerpt(chunk["text"]),
                }
                for chunk in chunks
            ]
        return doc

    def search(
        self,
        query: str,
        filters: dict | None = None,
        k: int = 6,
        public_only: bool = True,
    ) -> list[dict]:
        query = (query or "").strip()
        if not query:
            return []
        filters = filters or {}
        k = max(1, min(int(k or 6), 20))
        terms = query_terms(query)
        if not terms:
            terms = [query]
        with self._lock:
            if self.fts_enabled:
                fts_terms = [term for term in terms if len(term) >= 3]
                if fts_terms:
                    try:
                        hits = self._search_fts(
                            " OR ".join(f'"{term.replace(chr(34), "")}"' for term in fts_terms),
                            filters,
                            k,
                            public_only,
                        )
                        if hits:
                            return hits
                    except sqlite3.OperationalError:
                        pass
            return self._search_like(terms, filters, k, public_only)

    def _where(self, filters: dict, public_only: bool, alias: str = "d") -> tuple[list[str], list]:
        clauses: list[str] = []
        params: list = []
        if public_only:
            clauses.append(f"{alias}.sensitivity = 'public'")
        if not filters.get("include_superseded"):
            clauses.append(f"{alias}.status = 'current'")
        for key, column in _FILTER_COLUMNS.items():
            value = filters.get(key)
            if value is None or value == "":
                continue
            if key == "clause":
                clauses.append(f"{column} = ?")
                params.append(str(value))
            else:
                clauses.append(f"{column} LIKE ?")
                params.append(f"%{value}%")
        return clauses, params

    def _search_fts(self, match: str, filters: dict, k: int, public_only: bool) -> list[dict]:
        clauses, params = self._where(filters, public_only)
        where = (" AND " + " AND ".join(clauses)) if clauses else ""
        rows = self._conn.execute(
            f"""
            SELECT c.id AS chunk_id, c.doc_id, c.clause, c.section, c.page,
                   c.text, d.title, d.standard, d.version, d.effective_date,
                   d.source, d.sensitivity, d.language, d.kind, d.tags_json,
                   d.context, d.status, bm25(knowledge_fts) AS rank
            FROM knowledge_fts f
            JOIN knowledge_chunks c ON c.id = f.rowid
            JOIN knowledge_docs d ON d.doc_id = c.doc_id
            WHERE knowledge_fts MATCH ? {where}
            ORDER BY rank
            LIMIT ?
            """,
            (match, *params, k),
        ).fetchall()
        return [self._hit(row, row["rank"]) for row in rows]

    def _search_like(self, terms: list[str], filters: dict, k: int, public_only: bool) -> list[dict]:
        clauses, params = self._where(filters, public_only)
        # Short n-grams carry the recall for Chinese LIKE matching; the long
        # n-grams come first from query_terms and would crowd them out of the cap.
        like_terms = sorted(
            (term for term in terms if len(term) >= 2), key=len
        )[:8] or terms[:1]
        like_parts = []
        for term in like_terms:
            like_parts.append("(c.text LIKE ? OR d.title LIKE ? OR d.standard LIKE ? OR d.tags_json LIKE ?)")
            pattern = f"%{term}%"
            params.extend([pattern, pattern, pattern, pattern])
        if like_parts:
            clauses.append("(" + " OR ".join(like_parts) + ")")
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = self._conn.execute(
            f"""
            SELECT c.id AS chunk_id, c.doc_id, c.clause, c.section, c.page,
                   c.text, d.title, d.standard, d.version, d.effective_date,
                   d.source, d.sensitivity, d.language, d.kind, d.tags_json,
                   d.context, d.status, 0.0 AS rank
            FROM knowledge_chunks c
            JOIN knowledge_docs d ON d.doc_id = c.doc_id
            {where}
            ORDER BY d.updated_at DESC, c.chunk_index
            LIMIT ?
            """,
            (*params, k),
        ).fetchall()
        return [self._hit(row, 0.0) for row in rows]

    def _hit(self, row: sqlite3.Row, rank: float) -> dict:
        excerpt = _excerpt(row["text"])
        return {
            "id": f"{row['doc_id']}:{row['chunk_id']}",
            "chunk_id": row["chunk_id"],
            "doc_id": row["doc_id"],
            "title": row["title"],
            "standard": row["standard"],
            "version": row["version"],
            "effective_date": row["effective_date"],
            "source": row["source"],
            "sensitivity": row["sensitivity"],
            "language": row["language"],
            "kind": row["kind"],
            "tags": json.loads(row["tags_json"] or "[]"),
            "context": row["context"] or "",
            "status": row["status"],
            "clause": row["clause"] or "全文",
            "section": row["section"] or "",
            "page": row["page"],
            "text": excerpt,
            "excerpt": excerpt,
            "score": round(-float(rank or 0), 4),
        }

    @staticmethod
    def _cosine(left: list[float], right: list[float]) -> float:
        if not left or not right or len(left) != len(right):
            return 0.0
        dot = sum(a * b for a, b in zip(left, right))
        norm_left = math.sqrt(sum(a * a for a in left))
        norm_right = math.sqrt(sum(b * b for b in right))
        if not norm_left or not norm_right:
            return 0.0
        return dot / (norm_left * norm_right)

    def vector_search(
        self,
        vector: list[float],
        filters: dict | None = None,
        k: int = 6,
        public_only: bool = True,
    ) -> list[dict]:
        if not vector:
            return []
        filters = filters or {}
        k = max(1, min(int(k or 6), 20))
        clauses, params = self._where(filters, public_only)
        where = (" AND " + " AND ".join(clauses)) if clauses else ""
        with self._lock:
            rows = self._conn.execute(
                f"""
                SELECT c.id AS chunk_id, c.doc_id, c.clause, c.section, c.page,
                       c.text, d.title, d.standard, d.version, d.effective_date,
                       d.source, d.sensitivity, d.language, d.kind, d.tags_json,
                       d.context, d.status, v.vector_json
                FROM knowledge_vectors v
                JOIN knowledge_chunks c ON c.id = v.chunk_id
                JOIN knowledge_docs d ON d.doc_id = c.doc_id
                WHERE 1 = 1 {where}
                """,
                params,
            ).fetchall()
        scored = []
        for row in rows:
            score = self._cosine(vector, json.loads(row["vector_json"]))
            if score > 0:
                scored.append((score, row))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [self._hit(row, -score) for score, row in scored[:k]]

    def chunk_texts(self) -> list[tuple[int, str]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT c.id, c.text FROM knowledge_chunks c
                ORDER BY c.doc_id, c.chunk_index
                """
            ).fetchall()
        return [(row["id"], row["text"]) for row in rows]

    def set_vectors(self, pairs: list[tuple[int, list[float]]]) -> int:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM knowledge_vectors")
            doc_ids = {
                row["id"]: row["doc_id"]
                for row in self._conn.execute("SELECT id, doc_id FROM knowledge_chunks")
            }
            for chunk_id, vector in pairs:
                if chunk_id not in doc_ids:
                    continue
                self._conn.execute(
                    """
                    INSERT INTO knowledge_vectors (chunk_id, doc_id, vector_json)
                    VALUES (?, ?, ?)
                    """,
                    (chunk_id, doc_ids[chunk_id], json.dumps(vector)),
                )
        return len(pairs)

    def delete_doc(self, doc_id: str) -> bool:
        with self._lock, self._conn:
            if not self._conn.execute(
                "SELECT 1 FROM knowledge_docs WHERE doc_id = ?", (doc_id,)
            ).fetchone():
                return False
            self._conn.execute("DELETE FROM knowledge_chunks WHERE doc_id = ?", (doc_id,))
            self._conn.execute("DELETE FROM knowledge_vectors WHERE doc_id = ?", (doc_id,))
            if self.fts_enabled:
                self._conn.execute("DELETE FROM knowledge_fts WHERE doc_id = ?", (doc_id,))
            self._conn.execute("DELETE FROM knowledge_docs WHERE doc_id = ?", (doc_id,))
        return True

    def close(self) -> None:
        self._conn.close()
