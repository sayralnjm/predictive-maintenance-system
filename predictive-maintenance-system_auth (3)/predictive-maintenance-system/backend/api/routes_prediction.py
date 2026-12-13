"""
Prediction, dataset upload and model endpoints.

    POST /api/predict           run a trained model on sensor readings and save the result
    POST /api/upload-dataset    upload CSV/Excel, retrain both models
    GET  /api/models            current metrics + feature importances
    POST /api/models/reset      retrain on the synthetic baseline
    GET  /api/health            liveness / readiness probe

Owner: Member 3 — Backend API & Integration Developer
"""
from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from backend import config
from backend.api.schemas import ModelsResponse, PredictionRecord, PredictionRequest, UploadResponse
from backend.database import repository
from backend.ml import DatasetError, registry
from backend.services import prediction_service

router = APIRouter(prefix="/api", tags=["Prediction & ML (Member 3)"])


@router.get("/health")
def health():
    return {"status": "ok", "models_ready": registry.is_ready()}


@router.post("/predict", response_model=PredictionRecord)
def predict(payload: PredictionRequest):
    if not registry.is_ready():
        raise HTTPException(status_code=503, detail="Models are not trained yet. Try again in a moment.")
    return prediction_service.run_prediction(payload)


# Declared as a sync function on purpose: training is CPU-bound, so FastAPI
# runs it in a worker thread and the event loop stays responsive.
@router.post("/upload-dataset", response_model=UploadResponse)
def upload_dataset(file: UploadFile = File(...)):
    filename = file.filename or "dataset"
    content = file.file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 10 MB.")
    try:
        return prediction_service.train_from_upload(filename, content)
    except DatasetError as exc:
        repository.log_event("upload", f"Rejected '{filename}': {exc}", level="WARNING")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        repository.log_event("upload", f"Training failed for '{filename}': {exc}", level="ERROR")
        raise HTTPException(status_code=500, detail=f"Training failed: {exc}") from exc


@router.get("/models", response_model=ModelsResponse)
def get_models():
    return registry.summary()


@router.post("/models/reset", response_model=ModelsResponse)
def reset_models():
    prediction_service.train_baseline()
    return registry.summary()
@router.post("/external-ingest", response_model=PredictionRecord)
def external_sensor_ingest(payload: PredictionRequest):
    """
    Real-time endpoint for external hardware (e.g., industrial fans, machinery, or external sensors)
    to stream live telemetry data directly against the 100k-trained models.
    """
    if not registry.is_ready():
        raise HTTPException(status_code=503, detail="Models are not trained yet. Try again in a moment.")
    
    # Optional: Log the external data reception for audit/presentation purposes
    repository.log_event("external_stream", f"Received live telemetry from external hardware.", level="INFO")
    
    # Run prediction using the existing robust pipeline
    return prediction_service.run_prediction(payload)