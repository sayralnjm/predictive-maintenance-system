"""End-to-end API tests across all backend modules. Owner: Member 6."""
from conftest import FAILING, HEALTHY


def test_health_and_index(client):
    assert client.get("/api/health").json() == {"status": "ok", "models_ready": True}
    assert "<html" in client.get("/").text.lower()


def test_predict_saves_and_returns_full_record(client):
    res = client.post("/api/predict", json={**FAILING, "model_type": "Decision Tree"})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "At-Risk" and body["model_used"] == "Decision Tree"
    assert body["risk_level"] in {"high", "critical"} and body["drivers"]
    history = client.get("/api/history").json()
    assert len(history) == 1 and history[0]["rep_id"] == body["rep_id"]


def test_predict_validation(client):
    assert client.post("/api/predict", json={**HEALTHY, "device_name": "   "}).status_code == 422
    assert client.post("/api/predict", json={**HEALTHY, "humidity": 150}).status_code == 422
    assert client.post("/api/predict", json={**HEALTHY, "model_type": "SVM"}).status_code == 422
    assert client.post("/api/predict", json={"device_name": "x"}).status_code == 422


def test_stats_and_deletes(client):
    ids = [client.post("/api/predict", json=p).json()["id"] for p in (HEALTHY, FAILING, HEALTHY)]
    assert client.get("/api/stats").json()["total"] == 3
    assert client.delete(f"/api/delete/{ids[0]}").json() == {"status": "success", "deleted": 1}
    assert client.delete(f"/api/delete/{ids[0]}").status_code == 404
    assert client.post("/api/delete-selected", json={"ids": ids[1:]}).json()["deleted"] == 2
    assert client.get("/api/history").json() == []
    assert client.post("/api/delete-selected", json={"ids": []}).status_code == 422


def test_upload_retrains_and_predict_still_works(client, sample_csv):
    res = client.post("/api/upload-dataset", files={"file": ("equipment.csv", sample_csv, "text/csv")})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["used_rows"] == 200 and body["class_balance"] == {"Normal": 100, "At-Risk": 100}
    assert client.get("/api/models").json()["source"] == "equipment.csv"
    # The feature contract is enforced, so prediction keeps working after a retrain.
    assert client.post("/api/predict", json=FAILING).json()["status"] == "At-Risk"


def test_bad_upload_keeps_previous_models(client):
    before = client.get("/api/models").json()
    res = client.post("/api/upload-dataset", files={"file": ("bad.csv", b"a,b\n1,2\n", "text/csv")})
    assert res.status_code == 400 and "Missing required column" in res.json()["detail"]
    assert client.get("/api/models").json()["trained_at"] == before["trained_at"]


def test_reset_and_logs(client, sample_csv):
    client.post("/api/upload-dataset", files={"file": ("equipment.csv", sample_csv, "text/csv")})
    assert client.post("/api/models/reset").json()["source"] == "synthetic"
    events = {log["event"] for log in client.get("/api/logs").json()}
    assert {"training"} <= events
