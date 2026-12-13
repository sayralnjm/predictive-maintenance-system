"""Authentication, session and profile tests. Owner: Member 6."""
import sqlite3

from conftest import ADMIN_PASSWORD, ADMIN_USER, HEALTHY

from backend import config

NEW_PASSWORD = "NewPass#2027"


def _login(c, username=ADMIN_USER, password=ADMIN_PASSWORD):
    return c.post("/api/auth/login", json={"username": username, "password": password})


def _db():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def test_admin_is_seeded_with_hashed_password_only(anon_client):
    row = _db().execute("SELECT * FROM users WHERE username = ?", (ADMIN_USER,)).fetchone()
    assert row is not None
    assert row["full_name"] == "Admin Engineer"
    assert row["role"] == "Maintenance Systems Lead"
    assert row["email"] == "admin@maintenance-ai.com"
    assert row["department"] == "Equipment Reliability"
    assert row["password_hash"].startswith("pbkdf2_sha256$")
    assert ADMIN_PASSWORD not in row["password_hash"]


def test_seed_runs_once_and_never_resets_a_changed_password(client):
    assert client.post("/api/auth/change-password",
                       json={"current_password": ADMIN_PASSWORD, "new_password": NEW_PASSWORD}).status_code == 200
    from backend.database import init_db
    init_db()   # e.g. the server restarts
    conn = _db()
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    client.post("/api/auth/logout")
    assert _login(client).status_code == 401
    assert _login(client, password=NEW_PASSWORD).status_code == 200


def test_login_success_sets_httponly_cookie_and_returns_profile(anon_client):
    res = _login(anon_client)
    assert res.status_code == 200
    body = res.json()
    assert body["user"]["username"] == ADMIN_USER and "password_hash" not in body["user"]
    cookie = res.headers["set-cookie"].lower()
    assert config.SESSION_COOKIE in cookie and "httponly" in cookie and "samesite=strict" in cookie
    # Only the SHA-256 of the token is stored, never the token itself.
    token = anon_client.cookies.get(config.SESSION_COOKIE)
    stored = [r[0] for r in _db().execute("SELECT token_hash FROM sessions")]
    assert token not in stored and len(stored) == 1 and len(stored[0]) == 64


def test_login_failures_are_generic(anon_client):
    wrong_pw = _login(anon_client, password="wrong-password1")
    unknown = _login(anon_client, username="nobody", password="whatever1")
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.json()["detail"] == unknown.json()["detail"]
    assert wrong_pw.json()["detail"]["code"] == "invalid_credentials"
    assert ADMIN_PASSWORD not in wrong_pw.text
    assert _login(anon_client, username="  ", password="x").status_code == 422


def test_username_is_case_insensitive(anon_client):
    assert _login(anon_client, username="ADMIN").status_code == 200


def test_lockout_after_repeated_failures(anon_client):
    for _ in range(config.LOGIN_MAX_FAILURES):
        assert _login(anon_client, password="bad-pass1").status_code == 401
    res = _login(anon_client)   # even the right password is refused while locked
    assert res.status_code == 429 and res.json()["detail"]["code"] == "too_many_attempts"


def test_protected_endpoints_require_a_session(anon_client):
    for method, path in [("get", "/api/history"), ("get", "/api/stats"), ("get", "/api/models"),
                         ("get", "/api/logs"), ("get", "/api/auth/me")]:
        res = getattr(anon_client, method)(path)
        assert res.status_code == 401, path
        assert res.json()["detail"]["code"] == "not_authenticated"
    assert anon_client.post("/api/predict", json=HEALTHY).status_code == 401
    assert anon_client.put("/api/auth/profile", json={"full_name": "X", "email": "a@b.co"}).status_code == 401
    # Public endpoints stay open.
    assert anon_client.get("/api/health").status_code == 200
    assert anon_client.post("/api/external-ingest", json=HEALTHY).status_code == 200


def test_me_returns_the_signed_in_profile(client):
    me = client.get("/api/auth/me").json()
    assert me["username"] == ADMIN_USER and me["email"] == "admin@maintenance-ai.com"
    assert me["last_login_at"] and "password_hash" not in me


def test_profile_update_is_saved_in_sqlite(client):
    payload = {"full_name": "  Sara Al-Harbi ", "role": "Reliability Engineer",
               "email": "Sara@Maintenance-AI.com", "department": "Plant Maintenance"}
    res = client.put("/api/auth/profile", json=payload)
    assert res.status_code == 200
    assert res.json()["full_name"] == "Sara Al-Harbi" and res.json()["email"] == "sara@maintenance-ai.com"
    row = _db().execute("SELECT full_name, role, email, department FROM users").fetchone()
    assert tuple(row) == ("Sara Al-Harbi", "Reliability Engineer", "sara@maintenance-ai.com", "Plant Maintenance")
    assert client.get("/api/auth/me").json()["role"] == "Reliability Engineer"
    # Validation
    assert client.put("/api/auth/profile", json={**payload, "email": "not-an-email"}).status_code == 422
    assert client.put("/api/auth/profile", json={**payload, "full_name": "   "}).status_code == 422


def test_change_password_end_to_end(client):
    def change(current, new):
        return client.post("/api/auth/change-password", json={"current_password": current, "new_password": new})

    bad = change("wrong-current1", NEW_PASSWORD)
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "current_password_incorrect"
    assert change(ADMIN_PASSWORD, "short1").json()["detail"]["code"] == "password_too_short"
    assert change(ADMIN_PASSWORD, "onlyletters").json()["detail"]["code"] == "password_needs_letter_and_digit"
    assert change(ADMIN_PASSWORD, ADMIN_PASSWORD).json()["detail"]["code"] == "password_same_as_current"

    old_hash = _db().execute("SELECT password_hash FROM users").fetchone()[0]
    assert change(ADMIN_PASSWORD, NEW_PASSWORD).status_code == 200
    row = _db().execute("SELECT password_hash, password_changed_at FROM users").fetchone()
    assert row["password_hash"] != old_hash and NEW_PASSWORD not in row["password_hash"] and row["password_changed_at"]

    assert client.get("/api/auth/me").status_code == 200          # current session stays signed in
    client.post("/api/auth/logout")
    assert _login(client).status_code == 401                       # old password rejected
    assert _login(client, password=NEW_PASSWORD).status_code == 200  # new password works


def test_password_change_signs_out_other_sessions(client, isolated):
    from fastapi.testclient import TestClient
    import main

    other = TestClient(main.app)
    assert _login(other).status_code == 200 and other.get("/api/auth/me").status_code == 200
    client.post("/api/auth/change-password", json={"current_password": ADMIN_PASSWORD, "new_password": NEW_PASSWORD})
    assert other.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me").status_code == 200


def test_logout_ends_the_session(client):
    token = client.cookies.get(config.SESSION_COOKIE)
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert _db().execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    # A stolen copy of the old cookie no longer works.
    client.cookies.set(config.SESSION_COOKIE, token)
    assert client.get("/api/history").status_code == 401


def test_expired_session_is_rejected(client):
    conn = _db()
    conn.execute("UPDATE sessions SET expires_at = '2000-01-01 00:00:00'")
    conn.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_auth_events_are_logged_without_secrets(client):
    _login(client, password="bad-pass1")
    client.post("/api/auth/change-password", json={"current_password": ADMIN_PASSWORD, "new_password": NEW_PASSWORD})
    logs = client.get("/api/logs").json()
    text = " ".join(l["message"] for l in logs)
    assert "signed in" in text and "Failed sign-in" in text and "Password of 'admin' changed" in text
    assert ADMIN_PASSWORD not in text and NEW_PASSWORD not in text and "bad-pass1" not in text
