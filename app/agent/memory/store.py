from __future__ import annotations

import functools
import json
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

_DN_RE = re.compile(r"\bDN\s*(\d+)", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\b(\d{2,4})\b")
_FILTER_COLUMNS = {
    "dn": "dn",
    "pn": "pn",
    "material": "material",
    "valve_type": "valve_type",
    "verdict_state": "verdict_state",
    "review": "review",
    "sensitivity": "sensitivity",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _locked(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


class CaseStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cases (
                case_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                sensitivity TEXT NOT NULL DEFAULT 'public',
                dn INTEGER,
                pn INTEGER,
                valve_type TEXT,
                material TEXT,
                opening REAL,
                fluid TEXT,
                verdict_state TEXT,
                review TEXT,
                date TEXT,
                card_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_cases_dn ON cases(dn, sensitivity);
            """
        )

    def _card(self, row: sqlite3.Row) -> dict:
        card = json.loads(row["card_json"])
        card["sensitivity"] = row["sensitivity"]
        return card

    @_locked
    def upsert(self, card: dict) -> dict:
        card = dict(card)
        case_id = str(card.get("case_id") or card.get("job_id") or "")
        if not case_id:
            raise ValueError("case card needs case_id")
        card["case_id"] = case_id
        sensitivity = str(card.get("sensitivity", "public"))
        if sensitivity not in ("public", "internal"):
            raise ValueError("sensitivity must be public or internal")
        card["sensitivity"] = sensitivity
        now = _now()
        verdict = card.get("verdict") or {}
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO cases
                (case_id, job_id, sensitivity, dn, pn, valve_type, material,
                 opening, fluid, verdict_state, review, date, card_json,
                 created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(case_id) DO UPDATE SET
                    sensitivity = excluded.sensitivity,
                    dn = excluded.dn,
                    pn = excluded.pn,
                    valve_type = excluded.valve_type,
                    material = excluded.material,
                    opening = excluded.opening,
                    fluid = excluded.fluid,
                    verdict_state = excluded.verdict_state,
                    review = excluded.review,
                    date = excluded.date,
                    card_json = excluded.card_json,
                    updated_at = excluded.updated_at
                """,
                (
                    case_id,
                    card.get("job_id", case_id),
                    sensitivity,
                    card.get("dn"),
                    card.get("pn"),
                    card.get("valve_type"),
                    card.get("material"),
                    card.get("opening"),
                    card.get("fluid"),
                    verdict.get("state", ""),
                    card.get("review", ""),
                    card.get("date", ""),
                    json.dumps(card, ensure_ascii=False, default=str),
                    now,
                    now,
                ),
            )
        return card

    def _where(self, filters: dict, public_only: bool) -> tuple[list[str], list]:
        clauses = ["sensitivity = 'public'"] if public_only else []
        params: list = []
        for key, column in _FILTER_COLUMNS.items():
            value = filters.get(key)
            if value is None or value == "":
                continue
            clauses.append(f"{column} = ?")
            params.append(value)
        return clauses, params

    @_locked
    def search(
        self,
        query: str = "",
        filters: dict | None = None,
        k: int = 10,
        public_only: bool = True,
    ) -> list[dict]:
        filters = filters or {}
        k = max(1, min(int(k or 10), 50))
        clauses, params = self._where(filters, public_only)
        query = (query or "").strip()
        if query:
            match = _DN_RE.search(query) or _NUMBER_RE.search(query)
            if match:
                clauses.append("dn = ?")
                params.append(int(match.group(1)))
            else:
                pattern = f"%{query}%"
                clauses.append(
                    "(title LIKE ? OR material LIKE ? OR valve_type LIKE ? OR card_json LIKE ?)"
                )
                params.extend([pattern] * 4)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = self._conn.execute(
            f"SELECT * FROM cases{where} ORDER BY updated_at DESC LIMIT ?",
            (*params, k),
        ).fetchall()
        return [self._card(row) for row in rows]

    @_locked
    def list(self, public_only: bool = True, k: int = 50) -> list[dict]:
        return self.search("", public_only=public_only, k=k)

    @_locked
    def get(self, case_id: str, public_only: bool = False) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM cases WHERE case_id = ?", (case_id,)
        ).fetchone()
        if row is None:
            return None
        card = self._card(row)
        if public_only and card["sensitivity"] != "public":
            return None
        return card

    @_locked
    def delete(self, case_id: str) -> bool:
        with self._conn:
            cur = self._conn.execute("DELETE FROM cases WHERE case_id = ?", (case_id,))
        return cur.rowcount > 0

    @_locked
    def close(self) -> None:
        self._conn.close()
