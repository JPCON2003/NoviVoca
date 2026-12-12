"""SQLite connection management with WAL mode, foreign keys, and atomic transactions."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_today_iso() -> str:
    """Return current local calendar date as YYYY-MM-DD."""
    return datetime.now().strftime("%Y-%m-%d")


class Database:
    """Managed SQLite database wrapper ensuring crash-safe atomic writes."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = self._open_connection(self.db_path)

    @staticmethod
    def _open_connection(path: Path) -> sqlite3.Connection:
        conn = sqlite3.connect(str(path), timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 10000;")
        return conn

    @property
    def connection(self) -> sqlite3.Connection:
        return self._conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Execute a block inside an explicit IMMEDIATE SQLite transaction."""
        in_tx = self._conn.in_transaction
        if not in_tx:
            self._conn.execute("BEGIN IMMEDIATE;")
        try:
            yield self._conn
            if not in_tx:
                self._conn.execute("COMMIT;")
        except Exception:
            if not in_tx and self._conn.in_transaction:
                self._conn.execute("ROLLBACK;")
            raise

    def execute(self, sql: str, params: tuple | dict = ()) -> sqlite3.Cursor:
        return self._conn.execute(sql, params)

    def fetchone(self, sql: str, params: tuple | dict = ()) -> sqlite3.Row | None:
        return self._conn.execute(sql, params).fetchone()

    def fetchall(self, sql: str, params: tuple | dict = ()) -> list[sqlite3.Row]:
        return self._conn.execute(sql, params).fetchall()

    def checkpoint(self) -> None:
        """Flush WAL frames to main database file safely."""
        try:
            self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        except sqlite3.Error:
            pass

    def close(self) -> None:
        if self._conn is not None:
            self.checkpoint()
            self._conn.close()
            self._conn = None  # type: ignore[assignment]

    def reopen(self) -> None:
        """Close and reopen the database connection (used after verified restore)."""
        if self._conn is not None:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass
        self._conn = self._open_connection(self.db_path)
