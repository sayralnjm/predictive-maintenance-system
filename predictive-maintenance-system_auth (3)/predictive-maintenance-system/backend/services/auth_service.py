"""
Authentication, sessions and profile management.

    login()            verify username + password against SQLite, open a session
    session_user()     resolve the session cookie to the signed-in user
    logout()           close one session
    update_profile()   change full name, role, e-mail, department
    change_password()  verify the current password, enforce the policy, store
                       the new hash, and sign out the user's other sessions

Errors are raised as AuthError(status, code, message). The `code` is a stable
identifier that the frontend translates (static/js/i18n.js, keys "auth.err.*"),
so the English `message` is only a fallback.

Owner: Member 3 — Backend API & Integration Developer
"""
from __future__ import annotations

import datetime as _dt
import threading
import time
from typing import Any

from backend import config
from backend.database import repository
from backend.security import (dummy_verify, hash_password, new_session_token, password_problem,
                              token_digest, verify_password)


class AuthError(Exception):
    def __init__(self, status: int, code: str, message: str, **extra: Any):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra

    def detail(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, **self.extra}


_POLICY_MESSAGES = {
    "password_too_short": f"The new password must be at least {config.PASSWORD_MIN_LENGTH} characters long.",
    "password_too_long": f"The new password must be at most {config.PASSWORD_MAX_LENGTH} characters long.",
    "password_needs_letter_and_digit": "The new password must contain at least one letter and one digit.",
}

# ---------------------------------------------------------------- brute-force protection
# In-memory, per username (case-insensitive). Enough for a single-process
# local deployment; it resets when the server restarts.
_failures: dict[str, list[float]] = {}
_failures_lock = threading.Lock()


def reset_rate_limits() -> None:
    with _failures_lock:
        _failures.clear()


def _recent_failures(key: str, now: float) -> list[float]:
    window = config.LOGIN_LOCK_MINUTES * 60
    recent = [t for t in _failures.get(key, []) if now - t < window]
    _failures[key] = recent
    return recent


def _check_not_locked(key: str) -> None:
    now = time.monotonic()
    with _failures_lock:
        recent = _recent_failures(key, now)
        if len(recent) >= config.LOGIN_MAX_FAILURES:
            wait = config.LOGIN_LOCK_MINUTES * 60 - (now - recent[0])
            minutes = max(1, int(wait // 60) + (1 if wait % 60 else 0))
            raise AuthError(429, "too_many_attempts",
                            f"Too many failed sign-in attempts. Try again in {minutes} minute(s).",
                            minutes=minutes)


def _record_failure(key: str) -> None:
    with _failures_lock:
        _recent_failures(key, time.monotonic()).append(time.monotonic())


# ---------------------------------------------------------------- sessions
def _expiry() -> str:
    return (_dt.datetime.now() + _dt.timedelta(hours=config.SESSION_TTL_HOURS)).strftime("%Y-%m-%d %H:%M:%S")


def login(username: str, password: str) -> tuple[dict[str, Any], str, str]:
    """Return (user, session_token, expires_at) or raise AuthError(401/429)."""
    key = username.strip().lower()
    _check_not_locked(key)

    user = repository.get_user_by_username(username.strip())
    stored = repository.get_password_hash(user["id"]) if user else None
    if stored is None:
        dummy_verify(password)          # same cost as a real check: do not reveal valid usernames
        ok = False
    else:
        ok = verify_password(password, stored)

    if not ok:
        _record_failure(key)
        repository.log_event("auth", f"Failed sign-in attempt for username '{username.strip()[:64]}'.", "WARNING")
        raise AuthError(401, "invalid_credentials", "Invalid username or password.")

    with _failures_lock:
        _failures.pop(key, None)
    token, expires_at = new_session_token(), _expiry()
    repository.create_session(user["id"], token_digest(token), expires_at)
    repository.touch_last_login(user["id"])
    repository.log_event("auth", f"User '{user['username']}' signed in.")
    return repository.get_user(user["id"]), token, expires_at


def session_user(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    return repository.get_session_user(token_digest(token))


def logout(token: str | None) -> None:
    if not token:
        return
    user = session_user(token)
    repository.delete_session(token_digest(token))
    if user:
        repository.log_event("auth", f"User '{user['username']}' signed out.")


# ---------------------------------------------------------------- profile
def update_profile(user: dict[str, Any], fields: dict[str, str]) -> dict[str, Any]:
    updated = repository.update_user_profile(user["id"], fields)
    repository.log_event("profile", f"Profile of '{user['username']}' updated.")
    return updated


def change_password(user: dict[str, Any], token: str | None, current_password: str, new_password: str) -> None:
    stored = repository.get_password_hash(user["id"])
    if stored is None or not verify_password(current_password, stored):
        repository.log_event("auth", f"Password change for '{user['username']}' rejected: wrong current password.", "WARNING")
        raise AuthError(400, "current_password_incorrect", "The current password is incorrect.")
    problem = password_problem(new_password)
    if problem:
        raise AuthError(400, problem, _POLICY_MESSAGES[problem],
                        min_length=config.PASSWORD_MIN_LENGTH, max_length=config.PASSWORD_MAX_LENGTH)
    if verify_password(new_password, stored):
        raise AuthError(400, "password_same_as_current", "The new password must be different from the current one.")

    repository.update_user_password(user["id"], hash_password(new_password))
    # Any other browser signed in with the old password is signed out.
    repository.delete_user_sessions(user["id"], keep_token_hash=token_digest(token) if token else None)
    repository.log_event("auth", f"Password of '{user['username']}' changed.")
