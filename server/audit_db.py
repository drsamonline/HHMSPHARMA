"""Separate append-only SQLite audit database (Section 9 & R10)."""

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


AUDIT_SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_local TEXT NOT NULL,
    user_id INTEGER,
    username TEXT NOT NULL,
    role TEXT NOT NULL,
    module TEXT NOT NULL,
    action TEXT NOT NULL,
    record_id TEXT NOT NULL,
    old_value TEXT,
    new_value TEXT,
    client_ip TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp_local);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log(action);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id);

CREATE TRIGGER IF NOT EXISTS trg_audit_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'Audit log is append-only: UPDATE is forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'Audit log is append-only: DELETE is forbidden');
END;
"""


class AuditDatabase:
    """Append-only audit log storage with 500 MB rotation/archival."""

    def __init__(self, db_path: str, archive_dir: str, max_size_mb: int = 500) -> None:
        self.db_path = Path(db_path)
        self.archive_dir = Path(archive_dir)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(AUDIT_SCHEMA_SQL)
            conn.commit()

    def rotate_if_needed(self) -> Optional[Path]:
        """Archive current audit.db without deleting rows if file exceeds max_size_bytes."""
        if not self.db_path.exists():
            return None
        size = self.db_path.stat().st_size
        if size < self.max_size_bytes:
            return None
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_path = self.archive_dir / f"audit_archive_{stamp}.db"
        with self._connect() as src:
            with sqlite3.connect(str(archive_path)) as dst:
                src.backup(dst)
        # Re-initialize fresh active audit.db while keeping full archived copy intact
        temp_new = self.db_path.with_suffix(".new.db")
        with sqlite3.connect(str(temp_new)) as new_conn:
            new_conn.executescript(AUDIT_SCHEMA_SQL)
            new_conn.commit()
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{self.db_path}{suffix}")
            if p.exists():
                p.unlink()
        shutil.move(str(temp_new), str(self.db_path))
        return archive_path

    def log(
        self,
        *,
        user_id: Optional[int],
        username: str,
        role: str,
        module: str,
        action: str,
        record_id: str,
        old_value: Optional[str],
        new_value: Optional[str],
        client_ip: str,
    ) -> int:
        """Append a single immutable audit event using local system time."""
        self.rotate_if_needed()
        ts_local = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO audit_log (
                    timestamp_local, user_id, username, role,
                    module, action, record_id, old_value, new_value, client_ip
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts_local,
                    user_id,
                    username,
                    role,
                    module,
                    action,
                    str(record_id),
                    old_value,
                    new_value,
                    client_ip,
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def query(self, limit: int = 200, offset: int = 0) -> List[Dict[str, Any]]:
        """Return newest audit rows first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [dict(r) for r in rows]

    def count_rows(self) -> int:
        """Return total row count in active audit_log."""
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM audit_log").fetchone()
            return int(row["cnt"])
