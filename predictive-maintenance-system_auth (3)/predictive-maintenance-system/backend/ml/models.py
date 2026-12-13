"""
Model training, evaluation, persistence and inference.

The ModelRegistry keeps the two trained classifiers in memory, saves them to
models/registry.joblib so restarts do not retrain, and exposes a small API
that the prediction service (Member 3) calls:

    registry.predict(model_name, features)  -> label, probabilities, drivers
    registry.train(X, y, source)            -> metrics per model
    registry.summary()                      -> metrics + importances for the UI

Owner: Member 2 — Machine Learning Engineer
"""
from __future__ import annotations

import datetime as _dt
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from backend import config

REGISTRY_FILE = "registry.joblib"
DRIVER_Z_THRESHOLD = 1.5  # how many std-devs from "normal" before a sensor is flagged


def build_models() -> dict[str, Any]:
    """Fresh, un-fitted estimators. Hyper-parameters are tuned for ~2k rows."""
    return {
        "Random Forest": RandomForestClassifier(
            n_estimators=200,
            max_depth=12,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=config.RANDOM_STATE,
            n_jobs=-1,
        ),
        "Decision Tree": DecisionTreeClassifier(
            max_depth=8,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=config.RANDOM_STATE,
        ),
    }


def evaluate(model: Any, X_test: pd.DataFrame, y_test: pd.Series) -> dict[str, float]:
    y_pred = model.predict(X_test)
    return {
        "accuracy": round(accuracy_score(y_test, y_pred) * 100, 1),
        "precision": round(precision_score(y_test, y_pred, zero_division=0) * 100, 1),
        "recall": round(recall_score(y_test, y_pred, zero_division=0) * 100, 1),
        "f1_score": round(f1_score(y_test, y_pred, zero_division=0) * 100, 1),
    }


@dataclass
class ModelRegistry:
    models: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, dict[str, float]] = field(default_factory=dict)
    normal_profile: dict[str, dict[str, float]] = field(default_factory=dict)
    source: str = ""
    trained_at: str = ""
    train_rows: int = 0
    test_rows: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    # ------------------------------------------------------------------ train
    def train(self, X: pd.DataFrame, y: pd.Series, source: str) -> dict[str, dict[str, float]]:
        """
        Train every model on an 80/20 stratified split and swap them in
        atomically: if anything fails, the previously active models stay live.
        """
        X = X[config.FEATURES]
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=config.TEST_SIZE, random_state=config.RANDOM_STATE, stratify=y
        )

        new_models = build_models()
        new_metrics: dict[str, dict[str, float]] = {}
        for name, model in new_models.items():
            model.fit(X_train, y_train)
            new_metrics[name] = evaluate(model, X_test, y_test)

        # Statistics of healthy machines, used to explain *why* a reading is risky.
        normal = X_train[y_train == 0]
        reference = normal if len(normal) >= 5 else X_train
        profile = {
            f: {"mean": float(reference[f].mean()), "std": float(reference[f].std() or 1.0)}
            for f in config.FEATURES
        }

        with self._lock:
            self.models = new_models
            self.metrics = new_metrics
            self.normal_profile = profile
            self.source = source
            self.trained_at = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.train_rows = len(X_train)
            self.test_rows = len(X_test)
        return new_metrics

    # ---------------------------------------------------------------- predict
    def is_ready(self) -> bool:
        return all(name in self.models for name in config.MODEL_NAMES)

    def predict(self, model_name: str, features: dict[str, float]) -> dict[str, Any]:
        if model_name not in self.models:
            raise KeyError(f"Unknown model '{model_name}'. Choose one of {list(self.models)}.")
        with self._lock:
            model = self.models[model_name]
            profile = self.normal_profile

        frame = pd.DataFrame([[float(features[f]) for f in config.FEATURES]], columns=config.FEATURES)
        label = int(model.predict(frame)[0])
        proba = model.predict_proba(frame)[0]
        classes = list(model.classes_)
        risk_probability = float(proba[classes.index(1)]) if 1 in classes else 0.0
        confidence = float(proba[classes.index(label)])

        return {
            "label": label,
            "status": config.LABELS[label],
            "risk_probability": round(risk_probability * 100, 1),
            "confidence": round(confidence * 100, 1),
            "drivers": self._risk_drivers(features, profile),
        }

    @staticmethod
    def _risk_drivers(features: dict[str, float], profile: dict[str, dict[str, float]]) -> list[dict[str, Any]]:
        """Sensors that deviate strongly from the healthy-machine profile (top 3)."""
        drivers = []
        for f in config.FEATURES:
            stats = profile.get(f)
            if not stats:
                continue
            z = (float(features[f]) - stats["mean"]) / (stats["std"] or 1.0)
            if abs(z) >= DRIVER_Z_THRESHOLD:
                drivers.append({
                    "feature": f,
                    "value": float(features[f]),
                    "normal_mean": round(stats["mean"], 2),
                    "z_score": round(z, 2),
                    "direction": "high" if z > 0 else "low",
                })
        drivers.sort(key=lambda d: abs(d["z_score"]), reverse=True)
        return drivers[:3]

    # ---------------------------------------------------------------- summary
    def feature_importances(self, model_name: str) -> dict[str, float]:
        model = self.models.get(model_name)
        if model is None or not hasattr(model, "feature_importances_"):
            return {}
        return {f: round(float(v) * 100, 1) for f, v in zip(config.FEATURES, model.feature_importances_)}

    def summary(self) -> dict[str, Any]:
        return {
            "ready": self.is_ready(),
            "source": self.source,
            "trained_at": self.trained_at,
            "train_rows": self.train_rows,
            "test_rows": self.test_rows,
            "features": config.FEATURES,
            "models": [
                {
                    "name": name,
                    **self.metrics.get(name, {}),
                    "feature_importances": self.feature_importances(name),
                }
                for name in config.MODEL_NAMES
            ],
        }

    # ------------------------------------------------------------ persistence
    def save(self, directory: Path | None = None) -> Path:
        directory = Path(directory or config.MODELS_DIR)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / REGISTRY_FILE
        payload = {
            "models": self.models, "metrics": self.metrics, "normal_profile": self.normal_profile,
            "source": self.source, "trained_at": self.trained_at,
            "train_rows": self.train_rows, "test_rows": self.test_rows,
            "features": config.FEATURES,
        }
        joblib.dump(payload, path)
        return path

    def load(self, directory: Path | None = None) -> bool:
        """Load saved models; returns False if missing, stale or unreadable."""
        path = Path(directory or config.MODELS_DIR) / REGISTRY_FILE
        if not path.exists():
            return False
        try:
            payload = joblib.load(path)
        except Exception as exc:
            print(f"[ml] could not load {path}: {exc}")
            return False
        if payload.get("features") != config.FEATURES:
            return False  # feature contract changed -> retrain
        with self._lock:
            self.models = payload["models"]
            self.metrics = payload["metrics"]
            self.normal_profile = payload["normal_profile"]
            self.source = payload["source"]
            self.trained_at = payload["trained_at"]
            self.train_rows = payload["train_rows"]
            self.test_rows = payload["test_rows"]
        return self.is_ready()


# A single shared registry for the running process.
registry = ModelRegistry()


def risk_level(risk_probability: float) -> str:
    """Bucket a 0-100 risk probability into a level the UI can colour/translate."""
    if risk_probability >= 80:
        return "critical"
    if risk_probability >= 50:
        return "high"
    if risk_probability >= 30:
        return "watch"
    return "ok"
