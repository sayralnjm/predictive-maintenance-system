"""
Password hashing, password policy and session tokens.

Only the standard library is used (hashlib, hmac, secrets), so no extra
dependency is needed.

    * Passwords are stored as PBKDF2-HMAC-SHA256 hashes with a random 16-byte
      salt:  "pbkdf2_sha256$<iterations>$<salt_b64>$<hash_b64>".
      The plain-text password is never written to the database or to a log.
    * Session tokens are 256-bit random values. The browser keeps the token in
      an HttpOnly cookie; the database keeps only its SHA-256 digest, so a copy
      of database.db cannot be used to hijack a session.

Owner: Member 6 — QA, Localization & System Integration Lead (security helpers)
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets

from backend import config

_ALGORITHM = "pbkdf2_sha256"


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def hash_password(password: str, *, iterations: int | None = None) -> str:
    """Return a salted PBKDF2 hash string for storage in users.password_hash."""
    iterations = int(iterations or config.PASSWORD_HASH_ITERATIONS)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{_ALGORITHM}${iterations}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time check of a password against a stored hash string."""
    try:
        algorithm, iterations, salt_b64, hash_b64 = stored.split("$")
        if algorithm != _ALGORITHM:
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# A hash of a random password, used to spend the same time on unknown
# usernames as on wrong passwords (so response time does not reveal which
# usernames exist).
def dummy_verify(password: str) -> None:
    verify_password(password, hash_password(secrets.token_hex(8), iterations=config.PASSWORD_HASH_ITERATIONS))


def password_problem(password: str) -> str | None:
    """Return an error code if the password breaks the policy, else None."""
    if len(password) < config.PASSWORD_MIN_LENGTH:
        return "password_too_short"
    if len(password) > config.PASSWORD_MAX_LENGTH:
        return "password_too_long"
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        return "password_needs_letter_and_digit"
    return None


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
