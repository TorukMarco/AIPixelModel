"""SQLite persistence for the 10 free generations of the public demo.

Quota uses explicit atomic **reservations** in the database: a use is reserved
before contacting the paid provider, confirmed only on success and released on
failure or expiration. Only random visitor ids, hashed IPs, reservation ids and
timestamps are stored -- never keys, prompts, raw IPs or images.
"""

from __future__ import annotations

import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from typing import Iterator

from app.core.errors import DemoLimitReachedError, ReservationError

RESERVATION_TTL_SECONDS = 180


class DemoStore:
    """Thread-safe, transaction-based quota store."""

    def __init__(
        self,
        db_path: str,
        guest_limit: int = 10,
        ip_rate_limit: int = 30,
        ip_window_seconds: int = 60,
        provider_cooldown_seconds: int = 300,
        reservation_ttl_seconds: int = RESERVATION_TTL_SECONDS,
    ) -> None:
        self.db_path = db_path
        self.guest_limit = max(1, guest_limit)
        self.ip_rate_limit = max(1, ip_rate_limit)
        self.ip_window_seconds = max(1, ip_window_seconds)
        self.provider_cooldown_seconds = max(1, provider_cooldown_seconds)
        self.reservation_ttl_seconds = max(1, reservation_ttl_seconds)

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
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS reservations (
                    id TEXT PRIMARY KEY,
                    visitor_id TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_reservations_visitor "
                "ON reservations(visitor_id, expires_at)"
            )
            connection.commit()

    def lock_for(self, visitor_id: str) -> threading.Lock:
        """Serialize one visitor inside this process; the DB lock spans processes."""
        with self._locks_guard:
            lock = self._visitor_locks.get(visitor_id)
            if lock is None:
                lock = threading.Lock()
                self._visitor_locks[visitor_id] = lock
            return lock

    def remaining(self, visitor_id: str) -> int:
        now = int(time.time())
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT
                    COALESCE((SELECT used FROM visitors WHERE visitor_id = ?), 0)
                    + (SELECT COUNT(*) FROM reservations
                       WHERE visitor_id = ? AND expires_at > ?)
                """,
                (visitor_id, visitor_id, now),
            ).fetchone()
        used_and_reserved = int(row[0]) if row else 0
        return max(0, self.guest_limit - used_and_reserved)

    def can_generate(self, visitor_id: str) -> bool:
        return self.remaining(visitor_id) > 0

    def check_and_register_ip(self, ip_hash: str) -> bool:
        """Atomically test and record one attempt. False means rate-limited."""
        now = int(time.time())
        since = now - self.ip_window_seconds
        with self._write_lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM ip_activity WHERE created_at < ?",
                (now - self.ip_window_seconds * 2,),
            )
            count = int(
                connection.execute(
                    "SELECT COUNT(*) FROM ip_activity WHERE ip_hash = ? AND created_at >= ?",
                    (ip_hash, since),
                ).fetchone()[0]
            )
            if count >= self.ip_rate_limit:
                connection.rollback()
                return False
            connection.execute(
                "INSERT INTO ip_activity(ip_hash, created_at) VALUES (?, ?)",
                (ip_hash, now),
            )
            connection.commit()
            return True

    def reserve(self, visitor_id: str) -> str:
        """Atomically reserve one use before calling the provider."""
        now = int(time.time())
        with self._write_lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM reservations WHERE expires_at <= ?", (now,))
            used = int(
                connection.execute(
                    "SELECT COALESCE((SELECT used FROM visitors WHERE visitor_id = ?), 0) "
                    "+ (SELECT COUNT(*) FROM reservations WHERE visitor_id = ?)",
                    (visitor_id, visitor_id),
                ).fetchone()[0]
            )
            if used >= self.guest_limit:
                connection.rollback()
                raise DemoLimitReachedError()
            connection.execute(
                "INSERT OR IGNORE INTO visitors(visitor_id, used, created_at, updated_at) "
                "VALUES (?, 0, ?, ?)",
                (visitor_id, now, now),
            )
            reservation_id = secrets.token_urlsafe(16)
            connection.execute(
                "INSERT INTO reservations(id, visitor_id, created_at, expires_at) "
                "VALUES (?, ?, ?, ?)",
                (reservation_id, visitor_id, now, now + self.reservation_ttl_seconds),
            )
            connection.commit()
            return reservation_id

    def confirm(self, reservation_id: str, visitor_id: str) -> int:
        """Convert a successful reservation into a consumed use."""
        now = int(time.time())
        with self._write_lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT visitor_id FROM reservations WHERE id = ? AND expires_at > ?",
                (reservation_id, now),
            ).fetchone()
            if row is None or row[0] != visitor_id:
                connection.rollback()
                raise ReservationError()
            connection.execute("DELETE FROM reservations WHERE id = ?", (reservation_id,))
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

    def release(self, reservation_id: str) -> None:
        """Release a reservation after a failed or incomplete generation."""
        with self._write_lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM reservations WHERE id = ?", (reservation_id,))
            connection.commit()

    def record_provider_failure(self, kind: str = "quota") -> None:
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
