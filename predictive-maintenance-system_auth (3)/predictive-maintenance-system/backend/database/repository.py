"""
Data-access functions. Every SQL statement in the project lives in this file,
so the other members never write SQL themselves.

Owner: Member 1 — Database & Storage Engineer
"""
from __future__ import annotations

import datetime as _dt
import json
import sqlite3
from typing import Any, Iterable

from backend import config
from backend.database.db import get_connection


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _now() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _to_float(value: Any, default: float = 0.0) -> float:
    """Legacy rows stored confidence as text like '92.3%'. Normalise to float."""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip().rstrip("%"))
    except ValueError:
        return default


def _parse_drivers(raw: Any) -> list[dict[str, Any]]:
    if not raw:
        return []
    try:
        value = json.loads(raw)
        return value if isinstance(value, list) else []
    except (TypeError, ValueError):
        return []


def _row_to_prediction(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    record = {
        "id": data["id"],
        "rep_id": data.get("rep_id") or f"REP-{data['id']:05d}",
        "device_name": data.get("device_name") or "Unknown Device",
        "status": data.get("status") or "Normal",
        "risk_probability": _to_float(data.get("risk_probability")),
        "confidence": _to_float(data.get("confidence")),
        "risk_level": data.get("risk_level") or "ok",
        "drivers": _parse_drivers(data.get("drivers")),
        "model_used": data.get("model_used") or config.DEFAULT_MODEL,
        "recommendation": data.get("recommendation") or "",
        "created_at": data.get("created_at") or "",
    }
    for feature in config.FEATURES:
        record[feature] = _to_float(data.get(feature))
    return record


# ---------------------------------------------------------------------------
# Predictions
# ---------------------------------------------------------------------------
def insert_prediction(
    *,
    device_name: str,
    features: dict[str, float],
    status: str,
    risk_probability: float,
    confidence: float,
    risk_level: str,
    drivers: list[dict[str, Any]],
    model_used: str,
    recommendation: str,
) -> dict[str, Any]:
    """Persist a prediction with its sensor inputs and return the stored row."""
    created_at = _now()
    columns = ["device_name", *config.FEATURES, "status", "risk_probability", "confidence",
               "risk_level", "drivers", "model_used", "recommendation", "created_at"]
    values = [device_name, *(float(features[f]) for f in config.FEATURES), status,
              risk_probability, confidence, risk_level, json.dumps(drivers),
              model_used, recommendation, created_at]
    placeholders = ", ".join("?" for _ in columns)

    with get_connection() as conn:
        cur = conn.execute(
            f"INSERT INTO predictions ({', '.join(columns)}) VALUES ({placeholders})",
            values,
        )
        new_id = cur.lastrowid
        # Report IDs derive from the primary key, so they stay unique even
        # after rows are deleted (COUNT(*) based IDs would collide).
        rep_id = f"REP-{created_at[:4]}-{new_id:05d}"
        conn.execute("UPDATE predictions SET rep_id = ? WHERE id = ?", (rep_id, new_id))
        row = conn.execute("SELECT * FROM predictions WHERE id = ?", (new_id,)).fetchone()
    return _row_to_prediction(row)


def list_predictions(limit: int | None = None) -> list[dict[str, Any]]:
    """Newest first."""
    sql = "SELECT * FROM predictions ORDER BY id DESC"
    params: tuple = ()
    if limit is not None:
        sql += " LIMIT ?"
        params = (int(limit),)
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_prediction(r) for r in rows]


def get_prediction(prediction_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM predictions WHERE id = ?", (prediction_id,)).fetchone()
    return _row_to_prediction(row) if row else None


def delete_prediction(prediction_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM predictions WHERE id = ?", (prediction_id,))
    return cur.rowcount > 0


def delete_predictions(ids: Iterable[int]) -> int:
    unique_ids = sorted({int(i) for i in ids})
    if not unique_ids:
        return 0
    placeholders = ", ".join("?" for _ in unique_ids)
    with get_connection() as conn:
        cur = conn.execute(f"DELETE FROM predictions WHERE id IN ({placeholders})", unique_ids)
    return cur.rowcount


def prediction_stats() -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*)                                        AS total,
                   SUM(CASE WHEN status = 'At-Risk' THEN 1 ELSE 0 END) AS at_risk,
                   SUM(CASE WHEN status = 'Normal'  THEN 1 ELSE 0 END) AS normal,
                   AVG(confidence)                                 AS avg_confidence,
                   COUNT(DISTINCT device_name)                     AS devices
            FROM predictions
            """
        ).fetchone()
    return {
        "total": row["total"] or 0,
        "at_risk": row["at_risk"] or 0,
        "normal": row["normal"] or 0,
        "avg_confidence": round(row["avg_confidence"], 1) if row["avg_confidence"] is not None else None,
        "devices": row["devices"] or 0,
    }


# ---------------------------------------------------------------------------
# Training runs
# ---------------------------------------------------------------------------
def insert_training_run(
    *, model_name: str, source: str, metrics: dict[str, float], train_rows: int, test_rows: int
) -> None:
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO training_runs
               (model_name, source, accuracy, precision, recall, f1_score, train_rows, test_rows, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (model_name, source, metrics["accuracy"], metrics["precision"], metrics["recall"],
             metrics["f1_score"], train_rows, test_rows, _now()),
        )


def list_training_runs(limit: int = 50) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM training_runs ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# System logs
# ---------------------------------------------------------------------------
def log_event(event: str, message: str, level: str = "INFO") -> None:
    """Never raises: a logging failure must not break the request that triggered it."""
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO system_logs (level, event, message, created_at) VALUES (?, ?, ?, ?)",
                (level, event, message[:1000], _now()),
            )
    except sqlite3.Error as exc:  # pragma: no cover - defensive
        print(f"[log_event] could not write log: {exc}")


def list_logs(limit: int = 100) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM system_logs ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Users and sessions (authentication + profile)
# ---------------------------------------------------------------------------
# Columns returned to the API. password_hash is deliberately excluded: it
# only leaves the database through get_password_hash().
_USER_COLUMNS = "id, username, full_name, role, email, department, last_login_at, password_changed_at, created_at, updated_at"
PROFILE_FIELDS = ("full_name", "role", "email", "department")


def get_user_by_username(username: str) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(f"SELECT {_USER_COLUMNS} FROM users WHERE username = ?", (username,)).fetchone()
    return dict(row) if row else None


def get_user(user_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(f"SELECT {_USER_COLUMNS} FROM users WHERE id = ?", (int(user_id),)).fetchone()
    return dict(row) if row else None


def get_password_hash(user_id: int) -> str | None:
    with get_connection() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (int(user_id),)).fetchone()
    return row["password_hash"] if row else None


def update_user_profile(user_id: int, fields: dict[str, str]) -> dict[str, Any] | None:
    """Update only the whitelisted profile columns, then return the fresh row."""
    updates = {k: v for k, v in fields.items() if k in PROFILE_FIELDS}
    if updates:
        assignments = ", ".join(f"{column} = ?" for column in updates)   # column names come from the whitelist
        with get_connection() as conn:
            conn.execute(
                f"UPDATE users SET {assignments}, updated_at = ? WHERE id = ?",
                (*updates.values(), _now(), int(user_id)),
            )
    return get_user(user_id)


def update_user_password(user_id: int, password_hash: str) -> None:
    now = _now()
    with get_connection() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, password_changed_at = ?, updated_at = ? WHERE id = ?",
            (password_hash, now, now, int(user_id)),
        )


def touch_last_login(user_id: int) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (_now(), int(user_id)))


def create_session(user_id: int, token_hash: str, expires_at: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (_now(),))   # housekeeping
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token_hash, int(user_id), _now(), expires_at),
        )


def get_session_user(token_hash: str) -> dict[str, Any] | None:
    """Return the user of a valid, unexpired session, else None."""
    columns = ", ".join(f"u.{c.strip()}" for c in _USER_COLUMNS.split(","))
    with get_connection() as conn:
        row = conn.execute(
            f"SELECT {columns} FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (token_hash, _now()),
        ).fetchone()
    return dict(row) if row else None


def delete_session(token_hash: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def delete_user_sessions(user_id: int, keep_token_hash: str | None = None) -> int:
    """Sign the user out everywhere, optionally keeping one (the current) session."""
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
            (int(user_id), keep_token_hash or ""),
        )
    return cur.rowcount
