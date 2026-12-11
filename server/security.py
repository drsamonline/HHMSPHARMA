"""Password policy, scrypt hashing, and JWT token management."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict

import jwt


def validate_password_policy(password: str, min_length: int = 8) -> None:
    """Enforce password complexity rules (R12 / Section 5)."""
    if len(password) < min_length:
        raise ValueError(f"Password must be at least {min_length} characters long.")
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_upper and has_lower and has_digit):
        raise ValueError("Password must include at least one uppercase letter, one lowercase letter, and one digit.")


def hash_password(password: str) -> str:
    """Hash a password using stdlib scrypt with a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored scrypt hash in constant time."""
    parts = stored_hash.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    _, n_str, r_str, p_str, salt_hex, expected_hex = parts
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(expected_hex)
    actual = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=int(n_str),
        r=int(r_str),
        p=int(p_str),
        dklen=len(expected),
    )
    return hmac.compare_digest(actual, expected)


def create_access_token(
    *,
    uid: int,
    username: str,
    role: str,
    session_id: str,
    jwt_secret: str,
    timeout_minutes: int,
) -> str:
    """Create a signed HS256 JWT token using local system time."""
    now = datetime.now()
    exp = now + timedelta(minutes=timeout_minutes)
    payload: Dict[str, Any] = {
        "sub": str(uid),
        "username": username,
        "role": role,
        "sid": session_id,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, jwt_secret, algorithm="HS256")


def decode_access_token(token: str, jwt_secret: str) -> Dict[str, Any]:
    """Decode and validate an HS256 JWT token."""
    return jwt.decode(token, jwt_secret, algorithms=["HS256"])
