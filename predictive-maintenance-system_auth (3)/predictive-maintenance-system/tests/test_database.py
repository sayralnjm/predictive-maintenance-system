"""Database layer tests (Member 1's module). Owner: Member 6."""
import sqlite3

from backend import config
from backend.database import init_db, repository

FEATURES = dict(temperature=70, vibration=1.0, pressure=120, humidity=45, hours=100, load=60, speed=1500)


def _insert(name="Pump", status="Normal", conf=90.0):
    return repository.insert_prediction(
        device_name=name, features=FEATURES, status=status, risk_probability=10.0 if status == "Normal" else 90.0,
        confidence=conf, risk_level="ok" if status == "Normal" else "critical", drivers=[],
        model_used="Random Forest", recommendation="x",
    )


def test_init_creates_tables(isolated):
    init_db()
    init_db()  # idempotent
    with sqlite3.connect(config.DB_PATH) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"predictions", "training_runs", "system_logs"} <= tables


def test_insert_and_read_back(isolated):
    init_db()
    rec = _insert()
    assert rec["rep_id"].startswith("REP-") and rec["rep_id"].endswith(f"{rec['id']:05d}")
    assert repository.get_prediction(rec["id"])["temperature"] == 70


def test_rep_ids_stay_unique_after_deletes(isolated):
    init_db()
    a, b = _insert(), _insert()
    repository.delete_prediction(a["id"])
    c = _insert()
    assert len({b["rep_id"], c["rep_id"]}) == 2


def test_bulk_delete_and_stats(isolated):
    init_db()
    ids = [_insert(status="At-Risk")["id"], _insert()["id"], _insert(name="Fan")["id"]]
    stats = repository.prediction_stats()
    assert stats == {"total": 3, "at_risk": 1, "normal": 2, "avg_confidence": 90.0, "devices": 2}
    assert repository.delete_predictions([ids[0], ids[1], 9999]) == 2
    assert len(repository.list_predictions()) == 1


def test_legacy_schema_is_migrated(isolated):
    """The original project's database.db had TEXT confidence and no model_used column."""
    with sqlite3.connect(config.DB_PATH) as conn:
        conn.execute("CREATE TABLE predictions (id INTEGER PRIMARY KEY AUTOINCREMENT, case_id INTEGER, rep_id TEXT,"
                     " status TEXT, confidence TEXT, recommendation TEXT, summary TEXT, created_at TEXT)")
        conn.execute("INSERT INTO predictions (rep_id, status, confidence, created_at) VALUES ('#REP-1', 'At-Risk', '92.5%', '2026-10-01')")
    init_db()
    row = repository.list_predictions()[0]
    assert row["confidence"] == 92.5 and row["model_used"] == "Random Forest"
