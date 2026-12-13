"""
Shared pytest fixtures: every test gets its own empty database and model
directory, so tests never touch the real database.db or models/.

Owner: Member 6 — QA, Localization & System Integration Lead
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import config  # noqa: E402
from backend.ml import models as ml_models  # noqa: E402


ADMIN_USER = config.DEFAULT_ADMIN_USERNAME
ADMIN_PASSWORD = config.DEFAULT_ADMIN_PASSWORD


@pytest.fixture()
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "MODELS_DIR", tmp_path / "models")
    # Fast password hashing in tests (the real value is 600,000 iterations).
    monkeypatch.setattr(config, "PASSWORD_HASH_ITERATIONS", 1_000)
    from backend.services import auth_service
    auth_service.reset_rate_limits()
    # Fresh, untrained registry for each test.
    fresh = ml_models.ModelRegistry()
    monkeypatch.setattr(ml_models, "registry", fresh)
    import backend.ml as ml_pkg
    import backend.services.prediction_service as svc
    import backend.api.routes_prediction as routes
    monkeypatch.setattr(ml_pkg, "registry", fresh)
    monkeypatch.setattr(svc, "registry", fresh)
    monkeypatch.setattr(routes, "registry", fresh)
    return tmp_path


@pytest.fixture()
def anon_client(isolated):
    """A browser that has not signed in."""
    from fastapi.testclient import TestClient
    import main

    with TestClient(main.app) as c:  # runs the lifespan: init_db (+ admin seed) + bootstrap_models
        yield c


@pytest.fixture()
def client(anon_client):
    """A browser signed in as the seeded admin (the session cookie is kept)."""
    res = anon_client.post("/api/auth/login", json={"username": ADMIN_USER, "password": ADMIN_PASSWORD})
    assert res.status_code == 200, res.text
    return anon_client


@pytest.fixture()
def sample_csv() -> bytes:
    return (ROOT / "static" / "sample_equipment_data.csv").read_bytes()


HEALTHY = {"device_name": "Pump A", "temperature": 62, "vibration": 0.7, "pressure": 105,
           "humidity": 40, "hours": 80, "load": 50, "speed": 1480}
FAILING = {"device_name": "Turbine B", "temperature": 95, "vibration": 2.1, "pressure": 145,
           "humidity": 60, "hours": 480, "load": 90, "speed": 1800}
