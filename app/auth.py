from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROLES = {"admin", "engineer", "viewer"}
SESSION_COOKIE = "vm_session"
USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,31}$")
PBKDF2_ITERATIONS = 210_000


class AuthError(ValueError):
    """Invalid account or session operation."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_hex, digest_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def validate_password(password: str) -> str:
    if len(password or "") < 6:
        raise AuthError("密码至少 6 位")
    return password


class AuthStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'viewer',
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                last_login_at TEXT
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
            """
        )
        self._conn.commit()

    def count_users(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()
        return int(row["n"]) if row else 0

    def count_active_admins(self) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM users WHERE role = 'admin' AND active = 1"
            ).fetchone()
        return int(row["n"]) if row else 0

    def ensure_admin(self, username: str, password: str) -> dict | None:
        if self.count_users():
            return None
        return self.create_user(username, password, role="admin")

    def create_user(self, username: str, password: str, role: str = "viewer") -> dict:
        username = (username or "").strip()
        if not USERNAME_RE.fullmatch(username):
            raise AuthError("用户名需为 3-32 位字母、数字、点、下划线或短横线")
        validate_password(password)
        if role not in ROLES:
            raise AuthError("角色必须是 admin、engineer 或 viewer")
        now = _iso(_now())
        with self._lock, self._conn:
            try:
                cur = self._conn.execute(
                    """
                    INSERT INTO users (username, password_hash, role, active, created_at)
                    VALUES (?, ?, ?, 1, ?)
                    """,
                    (username, hash_password(password), role, now),
                )
            except sqlite3.IntegrityError as exc:
                raise AuthError("用户名已存在") from exc
            user_id = int(cur.lastrowid)
        return self.get_user(user_id) or {}

    def get_user(self, user_id: int) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id, username, role, active, created_at, last_login_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return self._user_row(row)

    def list_users(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT id, username, role, active, created_at, last_login_at
                FROM users ORDER BY active DESC, role, username
                """
            ).fetchall()
        return [self._user_row(row) for row in rows if row]

    def authenticate(self, username: str, password: str) -> dict | None:
        username = (username or "").strip()
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,)
            ).fetchone()
            if row is None or not row["active"] or not verify_password(password, row["password_hash"]):
                return None
            now = _iso(_now())
            self._conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, row["id"]))
            self._conn.commit()
            return self._user_row(row, last_login=now)

    def update_user(
        self,
        user_id: int,
        *,
        actor_id: int | None = None,
        role: str | None = None,
        active: bool | None = None,
        password: str | None = None,
    ) -> dict:
        current = self.get_user(user_id)
        if current is None:
            raise AuthError("用户不存在")
        if role is not None and role not in ROLES:
            raise AuthError("角色必须是 admin、engineer 或 viewer")
        if password is not None:
            validate_password(password)
        if actor_id == user_id and active is False:
            raise AuthError("不能禁用当前登录账号")
        demotes_admin = (
            current["role"] == "admin"
            and current["active"]
            and ((role is not None and role != "admin") or active is False)
        )
        if demotes_admin and self.count_active_admins() <= 1:
            raise AuthError("至少保留一个启用的管理员")

        updates: list[str] = []
        params: list = []
        if role is not None:
            updates.append("role = ?")
            params.append(role)
        if active is not None:
            updates.append("active = ?")
            params.append(1 if active else 0)
        if password is not None:
            updates.append("password_hash = ?")
            params.append(hash_password(password))
        if not updates:
            return current
        params.append(user_id)
        with self._lock, self._conn:
            self._conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
            if active is False or password is not None:
                self._conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        return self.get_user(user_id) or {}

    def create_session(self, user_id: int, hours: int = 12) -> tuple[str, str]:
        token = secrets.token_urlsafe(32)
        now = _now()
        expires = now + timedelta(hours=max(1, hours))
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (_iso(now),))
            self._conn.execute(
                "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (_token_hash(token), user_id, _iso(now), _iso(expires)),
            )
        return token, _iso(expires)

    def get_session(self, token: str | None) -> dict | None:
        if not token:
            return None
        with self._lock:
            row = self._conn.execute(
                """
                SELECT u.id, u.username, u.role, u.active, u.created_at, u.last_login_at
                FROM sessions s JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.expires_at > ? AND u.active = 1
                """,
                (_token_hash(token), _iso(_now())),
            ).fetchone()
        return self._user_row(row)

    def delete_session(self, token: str | None) -> None:
        if not token:
            return
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))

    @staticmethod
    def _user_row(row: sqlite3.Row | None, *, last_login: str | None = None) -> dict | None:
        if row is None:
            return None
        return {
            "id": int(row["id"]),
            "username": row["username"],
            "role": row["role"],
            "active": bool(row["active"]),
            "created_at": row["created_at"],
            "last_login_at": last_login if last_login is not None else row["last_login_at"],
        }

    def close(self) -> None:
        with self._lock:
            self._conn.close()
