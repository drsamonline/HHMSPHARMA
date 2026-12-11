"""Server runtime configuration management with zero hardcoded secrets (R12)."""

import json
import os
import secrets
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class ServerConfig:
    """Server configuration persisted on local disk."""

    host: str = "0.0.0.0"
    port: int = 8765
    db_path: str = ""
    audit_db_path: str = ""
    backup_dir: str = ""
    audit_archive_dir: str = ""
    attachments_dir: str = ""
    jwt_secret: str = ""
    session_timeout_minutes: int = 30
    max_concurrent_users: int = 25
    audit_max_size_mb: int = 500
    min_password_length: int = 8
    initialized: bool = False

    def ensure_directories(self) -> None:
        """Create required local server directories without placing backups in live DB folder."""
        for p in [
            Path(self.db_path).parent,
            Path(self.audit_db_path).parent,
            Path(self.backup_dir),
            Path(self.audit_archive_dir),
            Path(self.attachments_dir),
        ]:
            p.mkdir(parents=True, exist_ok=True)


def default_base_dir() -> Path:
    """Return base runtime directory on local disk."""
    env_dir = os.environ.get("HMS_PHARMACY_DATA_DIR")
    if env_dir:
        return Path(env_dir).resolve()
    return (Path.cwd() / "server_data").resolve()


def load_or_create_config(base_dir: Path | None = None) -> tuple[ServerConfig, Path]:
    """Load config.json or initialize a fresh per-install configuration with a generated JWT secret."""
    root = base_dir or default_base_dir()
    root.mkdir(parents=True, exist_ok=True)
    cfg_path = root / "config.json"

    if cfg_path.exists():
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg = ServerConfig(**raw)
        if not cfg.jwt_secret:
            cfg.jwt_secret = secrets.token_hex(32)
            save_config(cfg, cfg_path)
        cfg.ensure_directories()
        return cfg, cfg_path

    live_db_dir = root / "live_db"
    backup_root = root / "backups"
    cfg = ServerConfig(
        host="0.0.0.0",
        port=8765,
        db_path=str(live_db_dir / "hms_pharmacy.db"),
        audit_db_path=str(live_db_dir / "audit.db"),
        backup_dir=str(backup_root / "db_backups"),
        audit_archive_dir=str(backup_root / "audit_archive"),
        attachments_dir=str(root / "attachments"),
        jwt_secret=secrets.token_hex(32),
        session_timeout_minutes=30,
        max_concurrent_users=25,
        audit_max_size_mb=500,
        min_password_length=8,
        initialized=False,
    )
    cfg.ensure_directories()
    save_config(cfg, cfg_path)
    return cfg, cfg_path


def save_config(cfg: ServerConfig, cfg_path: Path) -> None:
    """Persist server configuration safely."""
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
