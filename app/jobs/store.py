from __future__ import annotations

import functools
import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def _locked(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


@dataclass(frozen=True)
class Job:
    id: str
    status: str
    stage: str
    progress: int
    request_json: str
    file_path: str | None
    result_path: str | None
    error: str | None
    current_run_id: str | None
    latest_success_run_id: str | None
    created_at: str
    updated_at: str
    owner_id: int | None = None


_JOB_FIELDS = {
    "status",
    "stage",
    "progress",
    "request_json",
    "file_path",
    "result_path",
    "error",
    "current_run_id",
    "latest_success_run_id",
}
_RUN_FIELDS = {
    "status",
    "stage",
    "progress",
    "params_json",
    "error",
    "started_at",
    "finished_at",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class JobStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                stage TEXT NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                request_json TEXT NOT NULL,
                file_path TEXT,
                result_path TEXT,
                error TEXT,
                current_run_id TEXT,
                latest_success_run_id TEXT,
                owner_id INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                status TEXT NOT NULL,
                stage TEXT NOT NULL DEFAULT '',
                progress INTEGER NOT NULL DEFAULT 0,
                params_json TEXT NOT NULL,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                job_id TEXT NOT NULL,
                seq INTEGER NOT NULL,
                at TEXT NOT NULL,
                stage TEXT NOT NULL,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL DEFAULT '',
                raw TEXT NOT NULL DEFAULT '[]',
                UNIQUE(run_id, seq)
            );
            CREATE TABLE IF NOT EXISTS reviews (
                job_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                reviewer TEXT,
                note TEXT,
                filled_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS artifacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                run_id TEXT,
                name TEXT NOT NULL,
                path TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_events_job_seq ON events(job_id, seq);
            CREATE INDEX IF NOT EXISTS idx_runs_job ON runs(job_id, created_at);
            """
        )
        columns = {
            row["name"] for row in self._conn.execute("PRAGMA table_info(jobs)")
        }
        if "owner_id" not in columns:
            self._conn.execute("ALTER TABLE jobs ADD COLUMN owner_id INTEGER")
            self._conn.commit()

    @_locked
    def create(
        self, request_json: str, file_path: str | None, owner_id: int | None = None
    ) -> str:
        job_id = uuid4().hex
        now = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO jobs
                (id, status, stage, progress, request_json, file_path,
                 result_path, error, current_run_id, latest_success_run_id,
                 owner_id, created_at, updated_at)
                VALUES (?, 'queued', 'queued', 0, ?, ?, NULL, NULL, NULL, NULL, ?, ?, ?)
                """,
                (job_id, request_json, file_path, owner_id, now, now),
            )
        return job_id

    @_locked
    def get(self, job_id: str) -> Job | None:
        row = self._conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return Job(**dict(row)) if row else None

    @_locked
    def update(self, job_id: str, **fields) -> None:
        updates = {k: v for k, v in fields.items() if k in _JOB_FIELDS}
        if not updates:
            return
        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self._conn:
            self._conn.execute(
                f"UPDATE jobs SET {assignments} WHERE id = ?",
                (*updates.values(), job_id),
            )

    @_locked
    def list(self, owner_id: int | None = None) -> list[Job]:
        if owner_id is None:
            rows = self._conn.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC"
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM jobs WHERE owner_id = ? ORDER BY created_at DESC",
                (owner_id,),
            ).fetchall()
        return [Job(**dict(row)) for row in rows]

    @_locked
    def create_run(self, run_id: str, job_id: str, kind: str, params_json: str) -> None:
        now = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO runs
                (id, job_id, kind, status, stage, progress, params_json,
                 error, created_at, updated_at, started_at, finished_at)
                VALUES (?, ?, ?, 'queued', '', 0, ?, NULL, ?, ?, NULL, NULL)
                """,
                (run_id, job_id, kind, params_json, now, now),
            )

    @_locked
    def get_run(self, run_id: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return dict(row) if row else None

    @_locked
    def update_run(self, run_id: str, **fields) -> None:
        updates = {k: v for k, v in fields.items() if k in _RUN_FIELDS}
        if not updates:
            return
        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self._conn:
            self._conn.execute(
                f"UPDATE runs SET {assignments} WHERE id = ?",
                (*updates.values(), run_id),
            )

    @_locked
    def append_event(self, run_id: str, job_id: str, event: dict) -> None:
        seq = int(event.get("seq") or 0)
        if seq <= 0:
            row = self._conn.execute(
                "SELECT COALESCE(MAX(seq), 0) FROM events WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            seq = int(row[0]) + 1
        raw = event.get("raw", [])
        with self._conn:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO events
                (run_id, job_id, seq, at, stage, type, title, body, raw)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    job_id,
                    seq,
                    event.get("at", ""),
                    event.get("stage", ""),
                    event.get("type", "log"),
                    event.get("title", event.get("stage", "")),
                    event.get("body", ""),
                    json.dumps(raw, ensure_ascii=False),
                ),
            )

    @_locked
    def list_events(self, run_id: str, after: int = 0) -> list[dict]:
        rows = self._conn.execute(
            """
            SELECT seq, at, run_id, stage, type, title, body, raw
            FROM events WHERE run_id = ? AND seq > ? ORDER BY seq
            """,
            (run_id, after),
        ).fetchall()
        return [
            {
                "seq": row["seq"],
                "at": row["at"],
                "run_id": row["run_id"],
                "stage": row["stage"],
                "type": row["type"],
                "title": row["title"],
                "body": row["body"],
                "raw": json.loads(row["raw"] or "[]"),
            }
            for row in rows
        ]

    @_locked
    def list_events_for_job(self, job_id: str, after: int = 0) -> list[dict] | None:
        job = self.get(job_id)
        if job is None:
            return None
        if not job.current_run_id:
            return []
        return self.list_events(job.current_run_id, after)

    @_locked
    def save_review(self, job_id: str, review: dict) -> None:
        now = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO reviews
                (job_id, status, reviewer, note, filled_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status = excluded.status,
                    reviewer = excluded.reviewer,
                    note = excluded.note,
                    filled_json = excluded.filled_json,
                    updated_at = excluded.updated_at
                """,
                (
                    job_id,
                    review.get("status", "pending"),
                    review.get("reviewer"),
                    review.get("note"),
                    json.dumps(review.get("filled", {}), ensure_ascii=False),
                    now,
                    now,
                ),
            )

    @_locked
    def get_review(self, job_id: str) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM reviews WHERE job_id = ?", (job_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "status": row["status"],
            "reviewer": row["reviewer"],
            "confirmedAt": row["updated_at"],
            "note": row["note"],
            "filled": json.loads(row["filled_json"] or "{}"),
        }

    @_locked
    def close(self) -> None:
        self._conn.close()
