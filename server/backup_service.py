"""Backup and automated restore verification service (Section 5 & Section 9)."""

import hashlib
import json
import sqlite3
import tempfile
import threading
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from server.audit_db import AuditDatabase
from server.main_db import MainDatabase


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _table_row_counts_conn(conn: sqlite3.Connection) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    tables = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    ]
    for t in tables:
        cnt = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        counts[t] = int(cnt)
    return counts


def _table_row_counts(db_file: Path) -> Dict[str, int]:
    with closing(sqlite3.connect(str(db_file), timeout=30.0)) as conn:
        return _table_row_counts_conn(conn)


def _verify_sqlite_restore(backup_file: Path, expected_counts: Dict[str, int], expected_sha256: str) -> None:
    actual_sha = _sha256_file(backup_file)
    if actual_sha != expected_sha256:
        raise RuntimeError(f"Checksum mismatch for {backup_file.name}: {actual_sha} != {expected_sha256}")

    with tempfile.TemporaryDirectory(prefix="hms_restore_verify_") as tmp_dir:
        restored_file = Path(tmp_dir) / backup_file.name
        with closing(sqlite3.connect(str(backup_file), timeout=30.0)) as src:
            with closing(sqlite3.connect(str(restored_file), timeout=30.0)) as dst:
                src.backup(dst)
        with closing(sqlite3.connect(str(restored_file), timeout=30.0)) as conn:
            check = conn.execute("PRAGMA integrity_check;").fetchone()[0]
            if check != "ok":
                raise RuntimeError(f"Integrity check failed on {backup_file.name}: {check}")
            restored_counts = _table_row_counts_conn(conn)
        if restored_counts != expected_counts:
            raise RuntimeError(f"Row-count mismatch after restore of {backup_file.name}: {restored_counts} != {expected_counts}")


def perform_backup_and_verify(
    *,
    main_db: MainDatabase,
    audit_db: AuditDatabase,
    backup_dir: str,
    actor_uid: int | None,
    actor_username: str,
    actor_role: str,
    client_ip: str,
) -> Dict[str, Any]:
    """Back up main & audit DBs to a separate folder, verify restore + row counts + SHA-256, and log."""
    backup_root = Path(backup_dir).resolve()
    live_root = main_db.db_path.parent.resolve()
    if backup_root == live_root:
        raise RuntimeError("Backup directory must be separate from live database directory.")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    target_dir = backup_root / f"backup_{stamp}"
    target_dir.mkdir(parents=True, exist_ok=True)

    main_bak = target_dir / "hms_pharmacy.db"
    audit_bak = target_dir / "audit.db"

    with closing(main_db.connect()) as src_main:
        expected_main_counts = _table_row_counts_conn(src_main)
        with closing(sqlite3.connect(str(main_bak))) as dst_main:
            src_main.backup(dst_main)

    with closing(audit_db._connect()) as src_audit:
        expected_audit_counts = _table_row_counts_conn(src_audit)
        with closing(sqlite3.connect(str(audit_bak))) as dst_audit:
            src_audit.backup(dst_audit)

    main_sha = _sha256_file(main_bak)
    audit_sha = _sha256_file(audit_bak)

    manifest = {
        "timestamp_local": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "main_db_sha256": main_sha,
        "audit_db_sha256": audit_sha,
        "main_row_counts": expected_main_counts,
        "audit_row_counts": expected_audit_counts,
    }
    (target_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    verified = False
    status_msg = ""
    try:
        _verify_sqlite_restore(main_bak, expected_main_counts, main_sha)
        _verify_sqlite_restore(audit_bak, expected_audit_counts, audit_sha)
        verified = True
        status_msg = "Backup & temp-DB restore verification passed (integrity_check=ok, row counts and SHA-256 matched)."
    except Exception as exc:
        status_msg = f"Backup verification FAILED: {exc}"

    ts_local = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rec_id = main_db.record_backup_result(
        timestamp_local=ts_local,
        backup_folder=str(target_dir),
        main_db_sha256=main_sha,
        audit_db_sha256=audit_sha,
        main_row_counts_json=json.dumps(expected_main_counts),
        audit_row_count=expected_audit_counts.get("audit_log", 0),
        verified=verified,
        status_message=status_msg,
    )

    audit_db.log(
        user_id=actor_uid,
        username=actor_username,
        role=actor_role,
        module="BackupService",
        action="BACKUP_VERIFY" if verified else "BACKUP_VERIFY_FAILED",
        record_id=str(rec_id),
        old_value=None,
        new_value=json.dumps({"folder": str(target_dir), "verified": verified, "main_sha256": main_sha}),
        client_ip=client_ip,
    )

    return {
        "backup_id": rec_id,
        "timestamp_local": ts_local,
        "backup_folder": str(target_dir),
        "main_db_sha256": main_sha,
        "audit_db_sha256": audit_sha,
        "main_row_counts": expected_main_counts,
        "audit_row_count": expected_audit_counts.get("audit_log", 0),
        "verified": verified,
        "status_message": status_msg,
    }


class DailyBackupScheduler:
    """Runs daily automated backup & restore verification on the Server PC."""

    def __init__(self, main_db: MainDatabase, audit_db: AuditDatabase, backup_dir: str, interval_seconds: int = 86400) -> None:
        self.main_db = main_db
        self.audit_db = audit_db
        self.backup_dir = backup_dir
        self.interval_seconds = interval_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="DailyBackupScheduler")
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def _run(self) -> None:
        while not self._stop_event.wait(self.interval_seconds):
            if self.main_db.is_initialized():
                perform_backup_and_verify(
                    main_db=self.main_db,
                    audit_db=self.audit_db,
                    backup_dir=self.backup_dir,
                    actor_uid=None,
                    actor_username="SYSTEM_SCHEDULER",
                    actor_role="System Administrator",
                    client_ip="127.0.0.1",
                )
