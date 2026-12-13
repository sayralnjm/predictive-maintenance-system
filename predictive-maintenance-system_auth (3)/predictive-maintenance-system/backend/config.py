"""
Shared configuration — the single source of truth every member imports from.

Owner: Member 6 (Integration Lead) — changes here affect all teams, so any
edit must be reviewed by the owner of the module that consumes the value.
"""
from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR: Path = Path(__file__).resolve().parent.parent
STATIC_DIR: Path = BASE_DIR / "static"
MODELS_DIR: Path = Path(os.getenv("PM_MODELS_DIR", BASE_DIR / "models"))

# The SQLite file. Overridable so tests can run against a throw-away database.
DB_PATH: Path = Path(os.getenv("PM_DB_PATH", BASE_DIR / "database.db"))

# ---------------------------------------------------------------------------
# ML contract (Member 2 <-> Member 3 <-> Member 4)
# The order of FEATURES is the column order the models are trained on and the
# order /api/predict feeds them in. Never reorder without retraining.
# ---------------------------------------------------------------------------
FEATURES: list[str] = [
    "temperature",  # °C
    "vibration",    # mm/s RMS
    "pressure",     # PSI
    "humidity",     # %
    "hours",        # operating hours since last service
    "load",         # % of rated load
    "speed",        # RPM
]

TARGET: str = "target"  # 0 = Normal, 1 = At-Risk

LABELS: dict[int, str] = {0: "Normal", 1: "At-Risk"}

MODEL_NAMES: list[str] = ["Random Forest", "Decision Tree"]
DEFAULT_MODEL: str = "Random Forest"

RANDOM_STATE: int = 42
TEST_SIZE: float = 0.2
MIN_TRAINING_ROWS: int = 30
MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB

# ---------------------------------------------------------------------------
# Authentication (used by backend/security.py and the /api/auth endpoints)
# ---------------------------------------------------------------------------
# The administrator account created automatically the first time database.db
# is initialised (only when the users table is empty).
#
#   Initial login:  username  admin
#                   password  Admin@2026
#
# Only the PBKDF2 hash of this password is stored in the database. Change it
# from the Profile page after the first sign-in. To seed a different initial
# password, set the PM_ADMIN_PASSWORD environment variable BEFORE the first run.
DEFAULT_ADMIN_USERNAME: str = "admin"
DEFAULT_ADMIN_PASSWORD: str = os.getenv("PM_ADMIN_PASSWORD", "Admin@2026")
DEFAULT_ADMIN_PROFILE: dict[str, str] = {
    "full_name": "Admin Engineer",
    "role": "Maintenance Systems Lead",
    "email": "admin@maintenance-ai.com",
    "department": "Equipment Reliability",
}

# Password policy: 8-128 characters, at least one letter and one digit.
PASSWORD_MIN_LENGTH: int = 8
PASSWORD_MAX_LENGTH: int = 128
PASSWORD_HASH_ITERATIONS: int = 600_000   # PBKDF2-HMAC-SHA256 (OWASP recommendation)

# Sessions: an HttpOnly cookie holds a random token; SQLite stores its SHA-256.
SESSION_COOKIE: str = "pm_session"
SESSION_TTL_HOURS: int = 12
COOKIE_SECURE: bool = os.getenv("PM_COOKIE_SECURE", "0") == "1"   # set to 1 behind HTTPS

# Brute-force protection: after 5 wrong passwords in 5 minutes, the username
# is locked for 5 minutes.
LOGIN_MAX_FAILURES: int = 5
LOGIN_LOCK_MINUTES: int = 5

# Every /api endpoint requires a signed-in user, except these. /api/external-ingest
# stays open because it is called by external sensor hardware, not by a browser
# session (protect it with a device API key before any real deployment).
AUTH_PUBLIC_PATHS: set[str] = {"/api/health", "/api/auth/login", "/api/auth/logout", "/api/external-ingest"}
