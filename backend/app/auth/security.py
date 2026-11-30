"""Security utilities for user passwords and authentication tokens."""

import hashlib
import os
import secrets
from typing import Tuple


def hash_password(password: str) -> str:
    """Hash password using PBKDF2-HMAC-SHA256 with a unique random salt."""
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations=100_000,
    )
    return f"{salt.hex()}:{key.hex()}"


def verify_password(password: str, hashed: str) -> bool:
    """Verify password against stored salt:hash string."""
    try:
        salt_hex, key_hex = hashed.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        key = bytes.fromhex(key_hex)
        check = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations=100_000,
        )
        return secrets.compare_digest(key, check)
    except Exception:
        return False


def generate_token() -> str:
    """Generate a high-entropy URL-safe session token."""
    return f"agw_{secrets.token_urlsafe(32)}"
