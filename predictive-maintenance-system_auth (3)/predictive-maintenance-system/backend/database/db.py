"""
SQLite connection handling, schema creation and lightweight migrations.

Owner: Member 1 — Database & Storage Engineer
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from backend import config

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
# predictions     -> one row per prediction, including the sensor parameters
#                    that were fed to the model (full audit trail).
# training_runs   -> one row per model per training session (metrics history).
# system_logs     -> application events (training, uploads, deletions, errors).
# users           -> accounts and profile details; passwords only as PBKDF2 hashes.
# sessions        -> signed-in browser sessions; only the SHA-256 of each token.
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS predictions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    rep_id           TEXT UNIQUE,
    device_name      TEXT    NOT NULL,
    temperature      REAL    NOT NULL,
    vibration        REAL    NOT NULL,
    pressure         REAL    NOT NULL,
    humidity         REAL    NOT NULL,
    hours            REAL    NOT NULL,
    load             REAL    NOT NULL,
    speed            REAL    NOT NULL,
    status           TEXT    NOT NULL CHECK (status IN ('Normal', 'At-Risk')),
    risk_probability REAL    NOT NULL,
    confidence       REAL    NOT NULL,
    risk_level       TEXT    NOT NULL DEFAULT 'ok',   -- ok | watch | high | critical
    drivers          TEXT    NOT NULL DEFAULT '[]',   -- JSON list of flagged sensors
    model_used       TEXT    NOT NULL,
    recommendation   TEXT,
    created_at       TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS training_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name  TEXT    NOT NULL,
    source      TEXT    NOT NULL,          -- 'synthetic' or uploaded file name
    accuracy    REAL    NOT NULL,
    precision   REAL    NOT NULL,
    recall      REAL    NOT NULL,
    f1_score    REAL    NOT NULL,
    train_rows  INTEGER NOT NULL,
    test_rows   INTEGER NOT NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS system_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    level       TEXT    NOT NULL CHECK (level IN ('INFO', 'WARNING', 'ERROR')),
    event       TEXT    NOT NULL,
    message     TEXT    NOT NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS users (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    username            TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    full_name           TEXT    NOT NULL DEFAULT '',
    role                TEXT    NOT NULL DEFAULT '',
    email               TEXT    NOT NULL DEFAULT '',
    department          TEXT    NOT NULL DEFAULT '',
    password_hash       TEXT    NOT NULL,          -- pbkdf2_sha256$iterations$salt$hash
    password_changed_at TEXT,
    last_login_at       TEXT,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at          TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash  TEXT    PRIMARY KEY,               -- SHA-256 of the cookie token
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at  TEXT    NOT NULL,
    expires_at  TEXT    NOT NULL
);
"""

# Indexes are created after migrations so they never reference a column that
# a legacy database does not have yet.
INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_predictions_created ON predictions (created_at);
CREATE INDEX IF NOT EXISTS idx_predictions_status  ON predictions (status);
CREATE INDEX IF NOT EXISTS idx_logs_created        ON system_logs (created_at);
CREATE INDEX IF NOT EXISTS idx_sessions_user       ON sessions (user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expires    ON sessions (expires_at);
"""

# Columns that older versions of database.db may be missing. They are added
# with permissive defaults so legacy rows survive the upgrade.
_PREDICTION_MIGRATIONS: dict[str, str] = {
    "rep_id": "TEXT",
    "device_name": "TEXT DEFAULT 'Unknown Device'",
    "temperature": "REAL DEFAULT 0",
    "vibration": "REAL DEFAULT 0",
    "pressure": "REAL DEFAULT 0",
    "humidity": "REAL DEFAULT 0",
    "hours": "REAL DEFAULT 0",
    "load": "REAL DEFAULT 0",
    "speed": "REAL DEFAULT 0",
    "status": "TEXT DEFAULT 'Normal'",
    "risk_probability": "REAL DEFAULT 0",
    "confidence": "REAL DEFAULT 0",
    "risk_level": "TEXT DEFAULT 'ok'",
    "drivers": "TEXT DEFAULT '[]'",
    "model_used": "TEXT DEFAULT 'Random Forest'",
    "recommendation": "TEXT",
    "created_at": "TEXT",
}


def _db_path() -> Path:
    # Read at call time so tests can monkeypatch config.DB_PATH.
    return Path(config.DB_PATH)


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success, roll back on error, always close."""
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")   # sessions -> users cascade
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _migrate(conn: sqlite3.Connection) -> None:
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(predictions)")}
    for column, ddl in _PREDICTION_MIGRATIONS.items():
        if column not in existing:
            conn.execute(f"ALTER TABLE predictions ADD COLUMN {column} {ddl}")


def _seed_admin(conn: sqlite3.Connection) -> None:
    """Create the default admin account the first time (users table empty).

    The initial credentials are documented in backend/config.py. Only the
    password hash is stored; later password changes are never overwritten.
    """
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        return
    from backend.security import hash_password   # local import: no cycle at module load

    profile = config.DEFAULT_ADMIN_PROFILE
    conn.execute(
        "INSERT INTO users (username, full_name, role, email, department, password_hash) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (config.DEFAULT_ADMIN_USERNAME, profile["full_name"], profile["role"],
         profile["email"], profile["department"], hash_password(config.DEFAULT_ADMIN_PASSWORD)),
    )
    conn.execute(
        "INSERT INTO system_logs (level, event, message) VALUES ('INFO', 'auth', ?)",
        (f"Default administrator account '{config.DEFAULT_ADMIN_USERNAME}' created.",),
    )


def init_db() -> None:
    """Create all tables (idempotent), upgrade older schemas, seed the admin."""
    _db_path().parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)
        _migrate(conn)
        conn.executescript(INDEX_SQL)
        _seed_admin(conn)
