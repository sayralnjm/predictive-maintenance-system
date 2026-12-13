"""
Business logic that glues the ML layer (Member 2) to the database layer
(Member 1). Routes stay thin and call only these functions.

Owner: Member 3 — Backend API & Integration Developer
"""
from __future__ import annotations

from typing import Any

from backend import config
from backend.api.schemas import PredictionRequest
from backend.database import repository
from backend.ml import (
    generate_synthetic_dataset,
    parse_uploaded_file,
    prepare_training_data,
    registry,
    risk_level,
)

# English recommendation stored in the database / CSV exports. The UI shows a
# translated version built from `risk_level` + `drivers` (see static/js/i18n.js).
_RECOMMENDATIONS = {
    "critical": "Critical failure risk. Stop the equipment and perform an inspection within 24 hours.",
    "high": "High failure risk. Schedule preventive maintenance within 72 hours.",
    "watch": "Operating normally but trending toward risk. Increase monitoring frequency.",
    "ok": "All parameters within normal operating range. No action required.",
}


def build_recommendation(level: str, drivers: list[dict[str, Any]]) -> str:
    text = _RECOMMENDATIONS[level]
    if drivers:
        parts = [f"{d['feature']} {d['direction']} ({d['value']:g} vs normal ~{d['normal_mean']:g})" for d in drivers]
        text += " Key drivers: " + "; ".join(parts) + "."
    return text


# ------------------------------------------------------------------ startup
def _record_training(source: str) -> None:
    for name in config.MODEL_NAMES:
        repository.insert_training_run(
            model_name=name, source=source, metrics=registry.metrics[name],
            train_rows=registry.train_rows, test_rows=registry.test_rows,
        )
    summary = ", ".join(f"{n}: {registry.metrics[n]['accuracy']}%" for n in config.MODEL_NAMES)
    repository.log_event("training", f"Models trained on '{source}' ({registry.train_rows} train rows). {summary}")


def train_baseline() -> None:
    data = generate_synthetic_dataset()
    registry.train(data[config.FEATURES], data[config.TARGET], source="synthetic")
    registry.save()
    _record_training("synthetic")


def bootstrap_models() -> None:
    """Load persisted models if available, otherwise train on synthetic data."""
    if registry.load():
        repository.log_event("startup", f"Loaded saved models (trained on '{registry.source}' at {registry.trained_at}).")
        return
    train_baseline()


# --------------------------------------------------------------- prediction
def run_prediction(request: PredictionRequest) -> dict[str, Any]:
    features = {f: getattr(request, f) for f in config.FEATURES}
    result = registry.predict(request.model_type, features)
    level = risk_level(result["risk_probability"])
    if result["status"] == "At-Risk" and level in ("ok", "watch"):
        level = "high"  # keep level consistent with the model's decision
    record = repository.insert_prediction(
        device_name=request.device_name,
        features=features,
        status=result["status"],
        risk_probability=result["risk_probability"],
        confidence=result["confidence"],
        risk_level=level,
        drivers=result["drivers"],
        model_used=request.model_type,
        recommendation=build_recommendation(level, result["drivers"]),
    )
    repository.log_event(
        "prediction",
        f"{record['rep_id']} {request.device_name}: {record['status']} "
        f"(risk {record['risk_probability']}%, {request.model_type})",
    )
    return record


# ----------------------------------------------------------- dataset upload
def train_from_upload(filename: str, content: bytes) -> dict[str, Any]:
    """Parse, validate and retrain. Raises DatasetError with a readable message."""
    df = parse_uploaded_file(filename, content)
    X, y = prepare_training_data(df)
    registry.train(X, y, source=filename)
    registry.save()
    _record_training(filename)
    counts = y.value_counts()
    return {
        "message": f"Dataset '{filename}' processed and both models retrained.",
        "filename": filename,
        "total_rows": int(len(df)),
        "used_rows": int(len(X)),
        "class_balance": {"Normal": int(counts.get(0, 0)), "At-Risk": int(counts.get(1, 0))},
        "models": registry.summary()["models"],
    }
