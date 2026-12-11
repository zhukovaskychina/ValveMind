from __future__ import annotations

import functools
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _locked(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


class ConversationStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                owner_id INTEGER,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS conversation_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL REFERENCES conversations(id)
                    ON DELETE CASCADE,
                role TEXT NOT NULL,
                text TEXT NOT NULL,
                meta_json TEXT NOT NULL DEFAULT '{}',
                at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_messages_conversation
                ON conversation_messages(conversation_id, id);
            CREATE INDEX IF NOT EXISTS idx_conversations_owner
                ON conversations(owner_id, updated_at);
            """
        )

    def _summary(self, row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "owner_id": row["owner_id"],
            "title": row["title"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "message_count": row["message_count"],
        }

    def _message(self, row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "role": row["role"],
            "text": row["text"],
            "meta": json.loads(row["meta_json"] or "{}"),
            "at": row["at"],
        }

    @_locked
    def create(self, owner_id: int | None, title: str = "新对话") -> dict:
        now = _now()
        conversation_id = uuid4().hex
        with self._conn:
            self._conn.execute(
                "INSERT INTO conversations (id, owner_id, title, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (conversation_id, owner_id, title, now, now),
            )
        return {
            "id": conversation_id,
            "owner_id": owner_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "message_count": 0,
            "messages": [],
        }

    @_locked
    def list(self, owner_id: int | None = None, limit: int = 50) -> list[dict]:
        where = "" if owner_id is None else " WHERE owner_id = ?"
        params = () if owner_id is None else (owner_id,)
        rows = self._conn.execute(
            f"""
            SELECT c.*, COUNT(m.id) AS message_count
            FROM conversations c
            LEFT JOIN conversation_messages m ON m.conversation_id = c.id
            {where}
            GROUP BY c.id
            ORDER BY c.updated_at DESC
            LIMIT ?
            """,
            (*params, max(1, min(int(limit or 50), 200))),
        ).fetchall()
        return [self._summary(row) for row in rows]

    @_locked
    def get(self, conversation_id: str, owner_id: int | None = None) -> dict | None:
        row = self._conn.execute(
            """
            SELECT c.*, COUNT(m.id) AS message_count
            FROM conversations c
            LEFT JOIN conversation_messages m ON m.conversation_id = c.id
            WHERE c.id = ?
            GROUP BY c.id
            """,
            (conversation_id,),
        ).fetchone()
        if row is None:
            return None
        if owner_id is not None and row["owner_id"] != owner_id:
            return None
        messages = self._conn.execute(
            "SELECT * FROM conversation_messages WHERE conversation_id = ?"
            " ORDER BY id",
            (conversation_id,),
        ).fetchall()
        detail = self._summary(row)
        detail["messages"] = [self._message(item) for item in messages]
        return detail

    @_locked
    def append_message(
        self,
        conversation_id: str,
        role: str,
        text: str,
        meta: dict | None = None,
    ) -> dict | None:
        row = self._conn.execute(
            "SELECT id FROM conversations WHERE id = ?", (conversation_id,)
        ).fetchone()
        if row is None:
            return None
        now = _now()
        with self._conn:
            self._conn.execute(
                "INSERT INTO conversation_messages"
                " (conversation_id, role, text, meta_json, at) VALUES (?, ?, ?, ?, ?)",
                (
                    conversation_id,
                    role,
                    text,
                    json.dumps(meta or {}, ensure_ascii=False),
                    now,
                ),
            )
            self._conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conversation_id),
            )
        detail = self.get(conversation_id)
        return detail

    @_locked
    def delete(self, conversation_id: str) -> bool:
        with self._conn:
            self._conn.execute(
                "DELETE FROM conversation_messages WHERE conversation_id = ?",
                (conversation_id,),
            )
            cur = self._conn.execute(
                "DELETE FROM conversations WHERE id = ?", (conversation_id,)
            )
        return cur.rowcount > 0

    @_locked
    def close(self) -> None:
        self._conn.close()
