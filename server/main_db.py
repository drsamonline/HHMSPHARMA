"""Main SQLite WAL database on Server PC (Slice 0 core tables)."""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.roles import DEFAULT_ROLE_PERMISSIONS, MENU_CATALOG, ROLES, resolve_effective_permissions
from shared.version import APP_VERSION, MIN_SUPPORTED_CLIENT_VERSION


def parse_ddmmyyyy(date_str: str) -> datetime:
    """Parse a user-entered date across the formats accepted by the legacy UI."""
    s = (date_str or "").strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"Enter proper date (dd/MM/yyyy): {date_str!r}")


MAIN_SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS system_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    server_version TEXT NOT NULL,
    min_supported_client_version TEXT NOT NULL,
    max_concurrent_users INTEGER NOT NULL DEFAULT 25,
    session_timeout_minutes INTEGER NOT NULL DEFAULT 30,
    date_format TEXT NOT NULL DEFAULT 'dd/MM/yyyy',
    currency_symbol TEXT NOT NULL DEFAULT 'INR',
    initialized_at_local TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS company_info (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    companyname TEXT NOT NULL,
    fromdate TEXT NOT NULL,
    todate TEXT NOT NULL,
    address TEXT DEFAULT '',
    city TEXT DEFAULT '',
    state TEXT DEFAULT '',
    pincode TEXT DEFAULT '',
    phone_no TEXT DEFAULT '',
    mobile TEXT DEFAULT '',
    email TEXT DEFAULT '',
    gstin TEXT DEFAULT '',
    licno1 TEXT DEFAULT '',
    licno2 TEXT DEFAULT '',
    licno3 TEXT DEFAULT '',
    licno4 TEXT DEFAULT '',
    vattype TEXT DEFAULT 'RG',
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS users (
    uid INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    dep_id INTEGER DEFAULT 0,
    drno INTEGER DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at_local TEXT NOT NULL,
    updated_at_local TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_crud_permissions (
    username TEXT PRIMARY KEY,
    can_add INTEGER NOT NULL DEFAULT 1,
    can_edit INTEGER NOT NULL DEFAULT 1,
    can_delete INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS window_access (
    uid INTEGER NOT NULL,
    windowid TEXT NOT NULL,
    flag TEXT NOT NULL DEFAULT '1',
    PRIMARY KEY (uid, windowid),
    FOREIGN KEY (uid) REFERENCES users(uid) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS active_sessions (
    session_id TEXT PRIMARY KEY,
    uid INTEGER NOT NULL,
    username TEXT NOT NULL,
    role TEXT NOT NULL,
    client_ip TEXT NOT NULL,
    created_at_local TEXT NOT NULL,
    last_seen_local TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (uid) REFERENCES users(uid) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS backup_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_local TEXT NOT NULL,
    backup_folder TEXT NOT NULL,
    main_db_sha256 TEXT NOT NULL,
    audit_db_sha256 TEXT NOT NULL,
    main_row_counts_json TEXT NOT NULL,
    audit_row_count INTEGER NOT NULL,
    verified INTEGER NOT NULL,
    status_message TEXT NOT NULL
);
"""


class MainDatabase:
    """Server-local SQLite WAL database manager."""

    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(MAIN_SCHEMA_SQL)
            conn.commit()

    def is_initialized(self) -> bool:
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'System Administrator'").fetchone()
            return int(row["cnt"]) > 0

    def initialize_first_run(
        self,
        *,
        admin_username: str,
        admin_password_hash: str,
        hospital_name: str,
        pharmacy_name: str,
        fromdate: str,
        todate: str,
        max_concurrent_users: int,
        session_timeout_minutes: int,
    ) -> int:
        """Create initial system_config, company_info, and System Administrator user."""
        now_local = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.connect() as conn:
            existing = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
            if int(existing["cnt"]) > 0:
                raise RuntimeError("System is already initialized.")
            conn.execute(
                """
                INSERT OR REPLACE INTO system_config (
                    id, server_version, min_supported_client_version,
                    max_concurrent_users, session_timeout_minutes,
                    date_format, currency_symbol, initialized_at_local
                ) VALUES (1, ?, ?, ?, ?, 'dd/MM/yyyy', 'INR', ?)
                """,
                (APP_VERSION, MIN_SUPPORTED_CLIENT_VERSION, max_concurrent_users, session_timeout_minutes, now_local),
            )
            conn.execute(
                """
                INSERT INTO company_info (
                    code, name, companyname, fromdate, todate, is_active
                ) VALUES ('1', ?, ?, ?, ?, 1)
                """,
                (hospital_name, pharmacy_name, fromdate, todate),
            )
            cur = conn.execute(
                """
                INSERT INTO users (
                    username, password_hash, role, dep_id, drno, is_active, created_at_local, updated_at_local
                ) VALUES (?, ?, 'System Administrator', 0, 0, 1, ?, ?)
                """,
                (admin_username, admin_password_hash, now_local, now_local),
            )
            uid = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO user_crud_permissions (username, can_add, can_edit, can_delete) VALUES (?, 1, 1, 1)",
                (admin_username,),
            )
            for item in MENU_CATALOG:
                conn.execute(
                    "INSERT INTO window_access (uid, windowid, flag) VALUES (?, ?, '1')",
                    (uid, item["windowid"]),
                )
            conn.commit()
            return uid

    def get_system_config(self) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM system_config WHERE id = 1").fetchone()
            return dict(row) if row else None

    def get_active_company(self) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM company_info WHERE is_active = 1 ORDER BY id LIMIT 1").fetchone()
            return dict(row) if row else None

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            return dict(row) if row else None

    def get_user_by_uid(self, uid: int) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE uid = ?", (uid,)).fetchone()
            return dict(row) if row else None

    def get_user_crud(self, username: str) -> Dict[str, bool]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT can_add, can_edit, can_delete FROM user_crud_permissions WHERE username = ?",
                (username,),
            ).fetchone()
            if not row:
                return {"can_add": True, "can_edit": True, "can_delete": False}
            return {
                "can_add": bool(row["can_add"]),
                "can_edit": bool(row["can_edit"]),
                "can_delete": bool(row["can_delete"]),
            }

    def get_window_overrides(self, uid: int) -> Dict[str, str]:
        with self.connect() as conn:
            rows = conn.execute("SELECT windowid, flag FROM window_access WHERE uid = ?", (uid,)).fetchall()
            return {r["windowid"]: r["flag"] for r in rows}

    def get_effective_permissions(self, uid: int, role: str) -> Dict[str, str]:
        overrides = self.get_window_overrides(uid)
        return resolve_effective_permissions(role, overrides)

    def create_user(
        self,
        *,
        username: str,
        password_hash: str,
        role: str,
        dep_id: int = 0,
        drno: int = 0,
        can_add: bool = True,
        can_edit: bool = True,
        can_delete: bool = False,
    ) -> int:
        if role not in ROLES:
            raise ValueError(f"Unsupported role: {role}")
        now_local = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (username, password_hash, role, dep_id, drno, is_active, created_at_local, updated_at_local)
                VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (username, password_hash, role, dep_id, drno, now_local, now_local),
            )
            uid = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO user_crud_permissions (username, can_add, can_edit, can_delete) VALUES (?, ?, ?, ?)",
                (username, int(can_add), int(can_edit), int(can_delete)),
            )
            role_defaults = DEFAULT_ROLE_PERMISSIONS.get(role, {})
            for item in MENU_CATALOG:
                wid = item["windowid"]
                flag = "0" if role_defaults.get(wid, "X") == "X" else "1"
                conn.execute("INSERT INTO window_access (uid, windowid, flag) VALUES (?, ?, ?)", (uid, wid, flag))
            conn.commit()
            return uid

    def list_users(self) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT u.uid, u.username, u.role, u.dep_id, u.drno, u.is_active,
                       u.created_at_local, u.updated_at_local,
                       COALESCE(p.can_add, 1) AS can_add,
                       COALESCE(p.can_edit, 1) AS can_edit,
                       COALESCE(p.can_delete, 0) AS can_delete
                FROM users u
                LEFT JOIN user_crud_permissions p ON p.username = u.username
                ORDER BY u.uid
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def update_user(
        self,
        *,
        uid: int,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        password_hash: Optional[str] = None,
        can_add: Optional[bool] = None,
        can_edit: Optional[bool] = None,
        can_delete: Optional[bool] = None,
        window_overrides: Optional[Dict[str, str]] = None,
    ) -> None:
        now_local = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.connect() as conn:
            user = conn.execute("SELECT * FROM users WHERE uid = ?", (uid,)).fetchone()
            if not user:
                raise KeyError(f"User uid={uid} not found")
            new_role = role if role is not None else user["role"]
            if new_role not in ROLES:
                raise ValueError(f"Unsupported role: {new_role}")
            new_active = int(is_active) if is_active is not None else user["is_active"]
            new_hash = password_hash if password_hash is not None else user["password_hash"]
            conn.execute(
                "UPDATE users SET role = ?, is_active = ?, password_hash = ?, updated_at_local = ? WHERE uid = ?",
                (new_role, new_active, new_hash, now_local, uid),
            )
            if any(v is not None for v in (can_add, can_edit, can_delete)):
                cur_crud = self.get_user_crud(user["username"])
                conn.execute(
                    """
                    INSERT INTO user_crud_permissions (username, can_add, can_edit, can_delete)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(username) DO UPDATE SET
                        can_add = excluded.can_add,
                        can_edit = excluded.can_edit,
                        can_delete = excluded.can_delete
                    """,
                    (
                        user["username"],
                        int(can_add if can_add is not None else cur_crud["can_add"]),
                        int(can_edit if can_edit is not None else cur_crud["can_edit"]),
                        int(can_delete if can_delete is not None else cur_crud["can_delete"]),
                    ),
                )
            if window_overrides is not None:
                for wid, flag in window_overrides.items():
                    conn.execute(
                        """
                        INSERT INTO window_access (uid, windowid, flag) VALUES (?, ?, ?)
                        ON CONFLICT(uid, windowid) DO UPDATE SET flag = excluded.flag
                        """,
                        (uid, wid, "1" if flag == "1" else "0"),
                    )
            conn.commit()

    def create_session(self, *, session_id: str, uid: int, username: str, role: str, client_ip: str) -> None:
        now_local = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO active_sessions (session_id, uid, username, role, client_ip, created_at_local, last_seen_local, revoked)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (session_id, uid, username, role, client_ip, now_local, now_local),
            )
            conn.commit()

    def count_active_sessions(self) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM active_sessions WHERE revoked = 0").fetchone()
            return int(row["cnt"])

    def touch_and_validate_session(self, session_id: str, timeout_minutes: int) -> bool:
        now = datetime.now()
        with self.connect() as conn:
            row = conn.execute(
                "SELECT last_seen_local, revoked FROM active_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if not row or row["revoked"]:
                return False
            last_seen = datetime.strptime(row["last_seen_local"], "%Y-%m-%d %H:%M:%S")
            if (now - last_seen).total_seconds() > timeout_minutes * 60:
                conn.execute("UPDATE active_sessions SET revoked = 1 WHERE session_id = ?", (session_id,))
                conn.commit()
                return False
            conn.execute(
                "UPDATE active_sessions SET last_seen_local = ? WHERE session_id = ?",
                (now.strftime("%Y-%m-%d %H:%M:%S"), session_id),
            )
            conn.commit()
            return True

    def revoke_session(self, session_id: str) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE active_sessions SET revoked = 1 WHERE session_id = ?", (session_id,))
            conn.commit()

    def record_backup_result(
        self,
        *,
        timestamp_local: str,
        backup_folder: str,
        main_db_sha256: str,
        audit_db_sha256: str,
        main_row_counts_json: str,
        audit_row_count: int,
        verified: bool,
        status_message: str,
    ) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO backup_history (
                    timestamp_local, backup_folder, main_db_sha256, audit_db_sha256,
                    main_row_counts_json, audit_row_count, verified, status_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp_local,
                    backup_folder,
                    main_db_sha256,
                    audit_db_sha256,
                    main_row_counts_json,
                    audit_row_count,
                    int(verified),
                    status_message,
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_backups(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM backup_history ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]
