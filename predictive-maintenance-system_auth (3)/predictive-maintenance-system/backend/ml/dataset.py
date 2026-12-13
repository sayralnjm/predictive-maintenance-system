"""
Dataset generation and parsing.

  * generate_synthetic_dataset()  -> baseline training data for first start-up
  * parse_uploaded_file()         -> CSV / Excel bytes -> DataFrame
  * prepare_training_data()       -> validated (X, y) ready for scikit-learn

Owner: Member 2 — Machine Learning Engineer
"""
from __future__ import annotations

import csv
import io
import re

import numpy as np
import pandas as pd

from backend import config


class DatasetError(ValueError):
    """Raised with a user-readable message when an uploaded dataset is unusable."""


# ---------------------------------------------------------------------------
# Synthetic baseline data
# ---------------------------------------------------------------------------
def generate_synthetic_dataset(n_samples: int = 2000, seed: int = config.RANDOM_STATE) -> pd.DataFrame:
    """
    Simulate sensor readings for rotating equipment (pumps, motors, turbines).

    Failure risk is a noisy, non-linear combination of the sensors, so the
    classifier has to learn real interactions rather than a single threshold:
      - heat and vibration dominate,
      - wear accumulates with operating hours,
      - over-load and running far from nominal speed add stress,
      - high humidity only matters when the machine is already hot.
    """
    rng = np.random.default_rng(seed)

    temperature = rng.normal(70, 10, n_samples)
    vibration = np.clip(rng.normal(1.1, 0.35, n_samples), 0.05, None)
    pressure = rng.normal(120, 15, n_samples)
    humidity = np.clip(rng.normal(45, 10, n_samples), 5, 100)
    hours = rng.uniform(10, 500, n_samples)
    load = np.clip(rng.normal(60, 12, n_samples), 5, 120)
    speed = rng.normal(1500, 150, n_samples)

    risk_score = (
        (temperature - 65) * 0.04
        + (vibration - 1.0) * 1.8
        + (pressure - 110) * 0.01
        + (hours / 400) * 0.5
        + (load - 50) * 0.02
        + np.abs(speed - 1500) / 1000
        + np.where(temperature > 80, (humidity - 45) * 0.015, 0.0)
    )
    noise = rng.normal(0, 0.2, n_samples)
    target = ((risk_score + noise) > 0.85).astype(int)

    return pd.DataFrame(
        {
            "temperature": temperature.round(1),
            "vibration": vibration.round(2),
            "pressure": pressure.round(1),
            "humidity": humidity.round(1),
            "hours": hours.round(1),
            "load": load.round(1),
            "speed": speed.round(0),
            config.TARGET: target,
        }
    )


# ---------------------------------------------------------------------------
# Upload parsing
# ---------------------------------------------------------------------------
def parse_uploaded_file(filename: str, content: bytes) -> pd.DataFrame:
    """Read CSV (any common delimiter / encoding) or Excel bytes into a DataFrame."""
    if not content:
        raise DatasetError("The uploaded file is empty.")

    name = (filename or "").lower()
    try:
        if name.endswith(".csv"):
            text = None
            for encoding in ("utf-8-sig", "cp1256", "latin-1"):
                try:
                    text = content.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            try:
                delimiter = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|").delimiter
            except csv.Error:
                delimiter = ","
            df = pd.read_csv(io.StringIO(text), sep=delimiter)
        elif name.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(content))
        else:
            raise DatasetError("Unsupported file type. Please upload a .csv, .xlsx or .xls file.")
    except DatasetError:
        raise
    except Exception as exc:  # pandas raises many different exception types
        raise DatasetError(f"Could not read the file: {exc}") from exc

    if df.empty:
        raise DatasetError("The file contains no data rows.")
    return df


# Accepted alternative column names (after normalisation) for each feature.
COLUMN_ALIASES: dict[str, list[str]] = {
    "temperature": ["temperature", "temp", "temperature_c", "air_temperature", "process_temperature"],
    "vibration": ["vibration", "vib", "vibration_mm_s", "vibration_level"],
    "pressure": ["pressure", "press", "pressure_psi", "pressure_bar"],
    "humidity": ["humidity", "hum", "humidity_percent", "relative_humidity"],
    "hours": ["hours", "operating_hours", "op_hours", "runtime_hours", "tool_wear"],
    "load": ["load", "load_percent", "load_pct", "torque"],
    "speed": ["speed", "rpm", "speed_rpm", "rotational_speed"],
}
TARGET_ALIASES = ["target", "label", "failure", "machine_failure", "at_risk", "status", "class", "fault"]

_POSITIVE = {"1", "1.0", "true", "yes", "y", "at-risk", "at_risk", "at risk", "risk", "failure", "fail", "faulty", "fault", "abnormal"}
_NEGATIVE = {"0", "0.0", "false", "no", "n", "normal", "ok", "healthy", "good"}


def _normalise(col: str) -> str:
    col = re.sub(r"\[.*?\]|\(.*?\)", "", str(col))  # drop units like "[K]" or "(rpm)"
    return re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_")


def _encode_target(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        values = set(series.dropna().unique())
        if values <= {0, 1}:
            return series.astype("Int64")
        raise DatasetError(
            f"Target column must be binary (0 = Normal, 1 = At-Risk); found values {sorted(values)[:6]}."
        )
    as_text = series.astype(str).str.strip().str.lower()
    unknown = sorted(set(as_text.dropna()) - _POSITIVE - _NEGATIVE - {"nan"})
    if unknown:
        raise DatasetError(f"Unrecognised target labels: {unknown[:6]}. Use 0/1 or Normal/At-Risk.")
    return as_text.map(lambda v: 1 if v in _POSITIVE else (0 if v in _NEGATIVE else pd.NA)).astype("Int64")


def prepare_training_data(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Map columns onto config.FEATURES + target, clean, and validate."""
    normalised = {_normalise(c): c for c in df.columns}

    mapping: dict[str, str] = {}
    missing: list[str] = []
    for feature in config.FEATURES:
        source = next((normalised[a] for a in COLUMN_ALIASES[feature] if a in normalised), None)
        if source is None:
            missing.append(feature)
        else:
            mapping[feature] = source
    if missing:
        raise DatasetError(
            f"Missing required column(s): {', '.join(missing)}. "
            f"Expected columns: {', '.join(config.FEATURES)}, {config.TARGET}."
        )

    target_source = next((normalised[a] for a in TARGET_ALIASES if a in normalised), None)
    if target_source is None:
        raise DatasetError(
            f"No label column found. Add a '{config.TARGET}' column (0 = Normal, 1 = At-Risk)."
        )

    X = df[[mapping[f] for f in config.FEATURES]].copy()
    X.columns = config.FEATURES
    X = X.apply(pd.to_numeric, errors="coerce")
    y = _encode_target(df[target_source])

    valid = X.notna().all(axis=1) & y.notna()
    X, y = X[valid].reset_index(drop=True), y[valid].astype(int).reset_index(drop=True)

    if len(X) < config.MIN_TRAINING_ROWS:
        raise DatasetError(
            f"Only {len(X)} usable rows after cleaning; at least {config.MIN_TRAINING_ROWS} are required."
        )
    counts = y.value_counts()
    if len(counts) < 2 or counts.min() < 2:
        raise DatasetError("The dataset needs at least 2 examples of both classes (Normal and At-Risk).")
    return X, y
