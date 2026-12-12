"""FastAPI application for the Combined HMS + Pharmacy Server (Slice 0)."""

import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from server.accounts_db import AccountsDatabase
from server.accounts_routes import build_accounts_router
from server.audit_db import AuditDatabase
from server.backup_service import DailyBackupScheduler, perform_backup_and_verify
from server.billing_db import BillingDatabase
from server.billing_routes import build_billing_router
from server.clinical_db import ClinicalDatabase
from server.clinical_routes import build_clinical_router
from server.config import ServerConfig, load_or_create_config, save_config
from server.frontdesk_db import FrontDeskDatabase
from server.frontdesk_routes import build_frontdesk_router
from server.inventory_db import InventoryDatabase
from server.inventory_routes import build_inventory_router
from server.licence_routes import ActivateRequest, build_licence_router
from server.licence_store import LicenceStore
from server.main_db import MainDatabase
from server.masters_db import MastersDatabase
from server.masters_routes import build_masters_router
from server.payroll_db import PayrollDatabase
from server.payroll_routes import build_payroll_router
from server.purchase_db import PurchaseDatabase
from server.purchase_routes import build_purchase_router
from server.report_db import ReportDatabase
from server.report_routes import build_reports_router
from server.sales_db import SalesDatabase
from server.sales_routes import build_sales_router
from server.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    validate_password_policy,
    verify_password,
)
from shared.roles import MENU_CATALOG, ROLES
from shared.version import APP_VERSION, MIN_SUPPORTED_CLIENT_VERSION, is_client_compatible


class HandshakeRequest(BaseModel):
    client_version: str


class FirstRunSetupRequest(BaseModel):
    admin_username: str = Field(..., min_length=3, max_length=32)
    admin_password: str = Field(..., min_length=1, max_length=1024)
    hospital_name: str = Field(..., min_length=2, max_length=100)
    pharmacy_name: str = Field(..., min_length=2, max_length=100)
    fromdate: str = Field(..., min_length=8, max_length=20)
    todate: str = Field(..., min_length=8, max_length=20)
    max_concurrent_users: int = Field(default=25, ge=1, le=50)
    session_timeout_minutes: int = Field(default=30, ge=5, le=480)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=32)
    password: str = Field(..., min_length=1, max_length=128)


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=1, max_length=1024)
    role: str
    dep_id: int = 0
    drno: int = 0
    can_add: bool = True
    can_edit: bool = True
    can_delete: bool = False


class UpdateUserRequest(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None
    can_add: Optional[bool] = None
    can_edit: Optional[bool] = None
    can_delete: Optional[bool] = None
    window_overrides: Optional[Dict[str, str]] = None


def _setup_password_detail(min_length: int) -> str:
    return (
        f"Admin password must be at least {min_length} characters. "
        "Use at least one uppercase letter, one lowercase letter and one digit."
    )


def _admin_password_detail(min_length: int) -> str:
    return (
        f"Password must be at least {min_length} characters. "
        "Use at least one uppercase letter, one lowercase letter and one digit."
    )


class ServerState:
    """Holds server runtime instances for dependency injection & testing."""

    def __init__(self, cfg: ServerConfig, cfg_path: Path) -> None:
        self.cfg = cfg
        self.cfg_path = cfg_path
        self.main_db = MainDatabase(cfg.db_path)
        self.masters_db = MastersDatabase(self.main_db)
        self.frontdesk_db = FrontDeskDatabase(self.main_db)
        self.clinical_db = ClinicalDatabase(self.main_db)
        self.sales_db = SalesDatabase(self.main_db)
        self.purchase_db = PurchaseDatabase(self.main_db)
        self.billing_db = BillingDatabase(self.main_db)
        self.payroll_db = PayrollDatabase(self.main_db)
        self.inventory_db = InventoryDatabase(self.main_db)
        self.accounts_db = AccountsDatabase(self.main_db)
        self.report_db = ReportDatabase(self.main_db)
        self.audit_db = AuditDatabase(cfg.audit_db_path, cfg.audit_archive_dir, cfg.audit_max_size_mb)
        self.scheduler = DailyBackupScheduler(self.main_db, self.audit_db, cfg.backup_dir)


def create_app(base_dir: Path | None = None, enable_scheduler: bool = True) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg, cfg_path = load_or_create_config(base_dir)
    state = ServerState(cfg, cfg_path)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if enable_scheduler:
            state.scheduler.start()
        try:
            yield
        finally:
            if enable_scheduler:
                state.scheduler.stop()

    app = FastAPI(title="HMS + Pharmacy Combined Server", version=APP_VERSION, lifespan=lifespan)
    app.state.server_state = state
    app.state.licence_store = LicenceStore(Path(cfg_path).parent)

    # Paths that must keep working on an expired evaluation, or the clinic could
    # never enter the key that un-expires it.
    LICENCE_EXEMPT_PREFIXES = (
        "/api/v1/licence/",
        "/api/v1/auth/login",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/handshake",
        "/api/v1/setup/",
        "/docs",
        "/openapi.json",
    )
    SECURITY_HEADERS = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
    }

    @app.middleware("http")
    async def licence_gate_and_headers(request: Request, call_next):
        """Stop writes on an expired evaluation and add the usual hardening headers."""
        path = request.url.path
        if request.method not in ("GET", "HEAD", "OPTIONS") and not path.startswith(LICENCE_EXEMPT_PREFIXES):
            if app.state.licence_store.is_read_only():
                return JSONResponse(
                    status_code=status.HTTP_402_PAYMENT_REQUIRED,
                    content={
                        "detail": (
                            "This copy is in read-only mode because the 30-day evaluation has ended. "
                            "Ask your System Administrator to enter a licence key under Admin > Licence."
                        )
                    },
                )
        response = await call_next(request)
        for header, value in SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)
        return response

    def get_state() -> ServerState:
        return app.state.server_state

    def get_client_ip(request: Request) -> str:
        return request.client.host if request.client else "unknown"

    # Wrong-password throttle: five misses for one user from one computer in
    # fifteen minutes and that pair waits. In memory on purpose: one server
    # process, and a restart should not lock a clinic out.
    LOGIN_WINDOW = timedelta(minutes=15)
    LOGIN_MAX_FAILURES = 5
    login_failures: Dict[tuple, List[datetime]] = {}

    def _recent_failures(throttle_key: tuple) -> List[datetime]:
        now = datetime.now()
        recent = [t for t in login_failures.get(throttle_key, []) if now - t < LOGIN_WINDOW]
        if recent:
            login_failures[throttle_key] = recent
        else:
            login_failures.pop(throttle_key, None)
        return recent

    def require_auth(
        request: Request,
        authorization: str | None = Header(default=None),
        st: ServerState = Depends(get_state),
    ) -> Dict[str, Any]:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
        token = authorization.split(" ", 1)[1].strip()
        try:
            payload = decode_access_token(token, st.cfg.jwt_secret)
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        sid = payload.get("sid", "")
        sys_cfg = st.main_db.get_system_config()
        timeout_mins = sys_cfg["session_timeout_minutes"] if sys_cfg else st.cfg.session_timeout_minutes
        if not st.main_db.touch_and_validate_session(sid, timeout_mins):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session timed out or revoked")

        uid = int(payload["sub"])
        user = st.main_db.get_user_by_uid(uid)
        if not user or not user["is_active"]:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or missing")
        return {
            "uid": uid,
            "username": user["username"],
            "role": user["role"],
            "session_id": sid,
            "client_ip": get_client_ip(request),
        }

    def require_admin(current_user: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
        if current_user["role"] != "System Administrator":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="System Administrator role required")
        return current_user

    @app.post("/api/v1/handshake")
    def handshake(req: HandshakeRequest) -> Dict[str, Any]:
        try:
            compatible = is_client_compatible(req.client_version, MIN_SUPPORTED_CLIENT_VERSION)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        return {
            "min_supported": MIN_SUPPORTED_CLIENT_VERSION,
            "server_version": APP_VERSION,
            "compatible": compatible,
            "server_time_local": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    @app.get("/api/v1/setup/status")
    def setup_status(st: ServerState = Depends(get_state)) -> Dict[str, Any]:
        return {
            "initialized": st.main_db.is_initialized(),
            "server_version": APP_VERSION,
            "min_password_length": st.cfg.min_password_length,
        }

    @app.post("/api/v1/setup/initialize")
    def setup_initialize(req: FirstRunSetupRequest, request: Request, st: ServerState = Depends(get_state)) -> Dict[str, Any]:
        if st.main_db.is_initialized():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Server is already initialized")
        try:
            validate_password_policy(req.admin_password, st.cfg.min_password_length)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=_setup_password_detail(st.cfg.min_password_length))

        pw_hash = hash_password(req.admin_password)
        uid = st.main_db.initialize_first_run(
            admin_username=req.admin_username.strip(),
            admin_password_hash=pw_hash,
            hospital_name=req.hospital_name.strip(),
            pharmacy_name=req.pharmacy_name.strip(),
            fromdate=req.fromdate.strip(),
            todate=req.todate.strip(),
            max_concurrent_users=req.max_concurrent_users,
            session_timeout_minutes=req.session_timeout_minutes,
        )
        st.cfg.initialized = True
        st.cfg.max_concurrent_users = req.max_concurrent_users
        st.cfg.session_timeout_minutes = req.session_timeout_minutes
        save_config(st.cfg, st.cfg_path)
        st.masters_db.sync_company_defaults()

        st.audit_db.log(
            user_id=uid,
            username=req.admin_username.strip(),
            role="System Administrator",
            module="SetupWizard",
            action="FIRST_RUN_INITIALIZE",
            record_id=str(uid),
            old_value=None,
            new_value=f"hospital={req.hospital_name.strip()}; pharmacy={req.pharmacy_name.strip()}",
            client_ip=get_client_ip(request),
        )
        return {"status": "initialized", "admin_uid": uid}

    @app.post("/api/v1/auth/login")
    def login(req: LoginRequest, request: Request, st: ServerState = Depends(get_state)) -> Dict[str, Any]:
        if not st.main_db.is_initialized():
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Server requires first-run setup")
        client_ip = get_client_ip(request)
        throttle_key = (client_ip, req.username.strip().lower())
        if len(_recent_failures(throttle_key)) >= LOGIN_MAX_FAILURES:
            st.audit_db.log(
                user_id=None,
                username=req.username.strip(),
                role="Unknown",
                module="Auth",
                action="LOGIN_THROTTLED",
                record_id=req.username.strip(),
                old_value=None,
                new_value=f"{LOGIN_MAX_FAILURES} wrong passwords in {int(LOGIN_WINDOW.total_seconds() // 60)} minutes",
                client_ip=client_ip,
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "Too many wrong passwords for this user from this computer. "
                    f"Wait {int(LOGIN_WINDOW.total_seconds() // 60)} minutes and try again."
                ),
            )
        user = st.main_db.get_user_by_username(req.username.strip())
        if not user or not user["is_active"] or not verify_password(req.password, user["password_hash"]):
            login_failures.setdefault(throttle_key, []).append(datetime.now())
            st.audit_db.log(
                user_id=user["uid"] if user else None,
                username=req.username.strip(),
                role=user["role"] if user else "Unknown",
                module="Auth",
                action="FAILED_LOGIN",
                record_id=req.username.strip(),
                old_value=None,
                new_value="Invalid username or password",
                client_ip=client_ip,
            )
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Wrong Username or Password")

        login_failures.pop(throttle_key, None)

        sys_cfg = st.main_db.get_system_config()
        max_users = sys_cfg["max_concurrent_users"] if sys_cfg else st.cfg.max_concurrent_users
        if st.main_db.count_active_sessions() >= max_users:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Concurrent user limit reached")

        session_id = secrets.token_hex(16)
        st.main_db.create_session(
            session_id=session_id,
            uid=user["uid"],
            username=user["username"],
            role=user["role"],
            client_ip=client_ip,
        )
        timeout_mins = sys_cfg["session_timeout_minutes"] if sys_cfg else st.cfg.session_timeout_minutes
        token = create_access_token(
            uid=user["uid"],
            username=user["username"],
            role=user["role"],
            session_id=session_id,
            jwt_secret=st.cfg.jwt_secret,
            timeout_minutes=timeout_mins,
        )
        permissions = st.main_db.get_effective_permissions(user["uid"], user["role"])
        crud = st.main_db.get_user_crud(user["username"])
        company = st.main_db.get_active_company()

        st.audit_db.log(
            user_id=user["uid"],
            username=user["username"],
            role=user["role"],
            module="Auth",
            action="LOGIN",
            record_id=session_id,
            old_value=None,
            new_value=f"role={user['role']}",
            client_ip=client_ip,
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "uid": user["uid"],
                "username": user["username"],
                "role": user["role"],
                "dep_id": user["dep_id"],
                "drno": user["drno"],
                "crud": crud,
                "permissions": permissions,
            },
            "company": company,
            "menu_catalog": MENU_CATALOG,
            "roles": ROLES,
        }

    @app.post("/api/v1/auth/logout")
    def logout(current_user: Dict[str, Any] = Depends(require_auth), st: ServerState = Depends(get_state)) -> Dict[str, str]:
        st.main_db.revoke_session(current_user["session_id"])
        st.audit_db.log(
            user_id=current_user["uid"],
            username=current_user["username"],
            role=current_user["role"],
            module="Auth",
            action="LOGOUT",
            record_id=current_user["session_id"],
            old_value="active",
            new_value="revoked",
            client_ip=current_user["client_ip"],
        )
        return {"status": "logged_out"}

    @app.get("/api/v1/auth/me")
    def auth_me(current_user: Dict[str, Any] = Depends(require_auth), st: ServerState = Depends(get_state)) -> Dict[str, Any]:
        user = st.main_db.get_user_by_uid(current_user["uid"])
        assert user is not None
        return {
            "uid": user["uid"],
            "username": user["username"],
            "role": user["role"],
            "crud": st.main_db.get_user_crud(user["username"]),
            "permissions": st.main_db.get_effective_permissions(user["uid"], user["role"]),
            "company": st.main_db.get_active_company(),
        }

    @app.get("/api/v1/users")
    def list_users(current_user: Dict[str, Any] = Depends(require_admin), st: ServerState = Depends(get_state)) -> List[Dict[str, Any]]:
        users = st.main_db.list_users()
        for u in users:
            u["window_overrides"] = st.main_db.get_window_overrides(u["uid"])
        return users

    @app.post("/api/v1/users")
    def create_user(req: CreateUserRequest, current_user: Dict[str, Any] = Depends(require_admin), st: ServerState = Depends(get_state)) -> Dict[str, Any]:
        if req.role not in ROLES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid role: {req.role}")
        try:
            validate_password_policy(req.password, st.cfg.min_password_length)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=_admin_password_detail(st.cfg.min_password_length))
        if st.main_db.get_user_by_username(req.username.strip()):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")

        uid = st.main_db.create_user(
            username=req.username.strip(),
            password_hash=hash_password(req.password),
            role=req.role,
            dep_id=req.dep_id,
            drno=req.drno,
            can_add=req.can_add,
            can_edit=req.can_edit,
            can_delete=req.can_delete,
        )
        st.audit_db.log(
            user_id=current_user["uid"],
            username=current_user["username"],
            role=current_user["role"],
            module="UserManagement",
            action="CREATE",
            record_id=str(uid),
            old_value=None,
            new_value=f"username={req.username.strip()}; role={req.role}",
            client_ip=current_user["client_ip"],
        )
        return {"uid": uid, "username": req.username.strip(), "role": req.role}

    @app.put("/api/v1/users/{uid}")
    def update_user(uid: int, req: UpdateUserRequest, current_user: Dict[str, Any] = Depends(require_admin), st: ServerState = Depends(get_state)) -> Dict[str, Any]:
        existing = st.main_db.get_user_by_uid(uid)
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        pw_hash = None
        if req.password is not None:
            try:
                validate_password_policy(req.password, st.cfg.min_password_length)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
            pw_hash = hash_password(req.password)
        try:
            st.main_db.update_user(
                uid=uid,
                role=req.role,
                is_active=req.is_active,
                password_hash=pw_hash,
                can_add=req.can_add,
                can_edit=req.can_edit,
                can_delete=req.can_delete,
                window_overrides=req.window_overrides,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        st.audit_db.log(
            user_id=current_user["uid"],
            username=current_user["username"],
            role=current_user["role"],
            module="UserManagement",
            action="UPDATE",
            record_id=str(uid),
            old_value=f"role={existing['role']}; active={existing['is_active']}",
            new_value=f"role={req.role or existing['role']}; active={req.is_active if req.is_active is not None else existing['is_active']}",
            client_ip=current_user["client_ip"],
        )
        return {"status": "updated", "uid": uid}

    @app.get("/api/v1/audit")
    def read_audit(limit: int = 200, offset: int = 0, current_user: Dict[str, Any] = Depends(require_admin), st: ServerState = Depends(get_state)) -> Dict[str, Any]:
        return {
            "total": st.audit_db.count_rows(),
            "rows": st.audit_db.query(limit=min(limit, 1000), offset=max(offset, 0)),
        }

    @app.post("/api/v1/admin/backup")
    def trigger_backup(current_user: Dict[str, Any] = Depends(require_admin), st: ServerState = Depends(get_state)) -> Dict[str, Any]:
        return perform_backup_and_verify(
            main_db=st.main_db,
            audit_db=st.audit_db,
            backup_dir=st.cfg.backup_dir,
            actor_uid=current_user["uid"],
            actor_username=current_user["username"],
            actor_role=current_user["role"],
            client_ip=current_user["client_ip"],
        )

    @app.get("/api/v1/admin/backups")
    def list_backups(current_user: Dict[str, Any] = Depends(require_admin), st: ServerState = Depends(get_state)) -> List[Dict[str, Any]]:
        return st.main_db.list_backups()

    app.include_router(build_masters_router(require_auth))
    app.include_router(build_frontdesk_router(require_auth))
    app.include_router(build_clinical_router(require_auth))
    app.include_router(build_sales_router(require_auth))
    app.include_router(build_purchase_router(require_auth))
    app.include_router(build_billing_router(require_auth))
    app.include_router(build_payroll_router(require_auth))
    app.include_router(build_inventory_router(require_auth))
    app.include_router(build_accounts_router(require_auth))
    app.include_router(build_reports_router(require_auth))
    app.include_router(build_licence_router(require_auth, require_admin))
    return app
