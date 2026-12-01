"""SQLite persistence for the 10 free generations of the public demo.

Only random visitor identifiers and hashed IPs are stored. No API keys, raw
IP addresses, prompts or generated images are written to this database.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from typing import Iterator

from app.core.errors import DemoLimitReachedError


class DemoStore:
    """Thread-safe quota store with per-visitor and per-IP limits."""

    def __init__(
        self,
        db_path: str,
        guest_limit: int = 10,
        ip_rate_limit: int = 30,
        ip_window_seconds: int = 60,
        provider_cooldown_seconds: int = 300,
    ) -> None:
        self.db_path = db_path
        self.guest_limit = max(1, guest_limit)
        self.ip_rate_limit = max(1, ip_rate_limit)
        self.ip_window_seconds = max(1, ip_window_seconds)
        self.provider_cooldown_seconds = max(1, provider_cooldown_seconds)

        self._write_lock = threading.Lock()
        self._locks_guard = threading.Lock()
        self._visitor_locks: dict[str, threading.Lock] = {}
        self._init_db()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path, timeout=30.0)
        connection.execute("PRAGMA busy_timeout = 30000")
        try:
            yield connection
        finally:
            connection.close()

    def _init_db(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS visitors (
                    visitor_id TEXT PRIMARY KEY,
                    used INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS ip_activity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ip_hash TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_ip_activity "
                "ON ip_activity(ip_hash, created_at)"
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS provider_failures (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                )
                """
            )
            connection.commit()

    def lock_for(self, visitor_id: str) -> threading.Lock:
        """Serialize check + generation + debit for one anonymous visitor."""
        with self._locks_guard:
            lock = self._visitor_locks.get(visitor_id)
            if lock is None:
                lock = threading.Lock()
                self._visitor_locks[visitor_id] = lock
            return lock

    def remaining(self, visitor_id: str) -> int:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT used FROM visitors WHERE visitor_id = ?", (visitor_id,)
            ).fetchone()
        used = int(row[0]) if row else 0
        return max(0, self.guest_limit - used)

    def can_generate(self, visitor_id: str) -> bool:
        return self.remaining(visitor_id) > 0

    def register_attempt(self, ip_hash: str) -> None:
        """Record one request attempt for IP rate limiting."""
        now = int(time.time())
        with self._write_lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO ip_activity(ip_hash, created_at) VALUES (?, ?)",
                (ip_hash, now),
            )
            connection.execute(
                "DELETE FROM ip_activity WHERE created_at < ?",
                (now - self.ip_window_seconds * 2,),
            )
            connection.commit()

    def rate_limited(self, ip_hash: str) -> bool:
        since = int(time.time()) - self.ip_window_seconds
        with self._connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM ip_activity WHERE ip_hash = ? AND created_at >= ?",
                (ip_hash, since),
            ).fetchone()
        return int(row[0]) >= self.ip_rate_limit

    def record_success(self, visitor_id: str) -> int:
        """Debit one use after a fully successful generation."""
        now = int(time.time())
        with self._write_lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT OR IGNORE INTO visitors(visitor_id, used, created_at, updated_at) "
                "VALUES (?, 0, ?, ?)",
                (visitor_id, now, now),
            )
            cursor = connection.execute(
                "UPDATE visitors SET used = used + 1, updated_at = ? "
                "WHERE visitor_id = ? AND used < ?",
                (now, visitor_id, self.guest_limit),
            )
            if cursor.rowcount == 0:
                connection.rollback()
                raise DemoLimitReachedError()
            connection.commit()
        return self.remaining(visitor_id)

    def record_provider_failure(self, kind: str = "quota") -> None:
        """Track provider-side quota failures separately from visitor usage."""
        with self._write_lock, self._connection() as connection:
            connection.execute(
                "INSERT INTO provider_failures(kind, created_at) VALUES (?, ?)",
                (kind, int(time.time())),
            )
            connection.commit()

    def provider_available(self) -> bool:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT MAX(created_at) FROM provider_failures WHERE kind = 'quota'"
            ).fetchone()
        last_failure = int(row[0]) if row and row[0] is not None else 0
        return int(time.time()) - last_failure >= self.provider_cooldown_seconds
