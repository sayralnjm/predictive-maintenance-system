# System Architecture

## 1. Overview

```mermaid
flowchart LR
    subgraph Browser["Browser: Single Page Application"]
        UI["index.html + styles.css / rtl.css<br/>(M4, M6)"]
        APP["app.js · predict.js · dataset.js<br/>(M4)"]
        VIZ["charts.js · reports.js<br/>(M5)"]
        I18N["i18n.js (M6)"]
        API_JS["api.js (M6)<br/>single fetch() gateway"]
        UI --- APP & VIZ
        APP & VIZ --> API_JS
        I18N -.translates.-> UI
    end

    subgraph Server["FastAPI server (main.py)"]
        R1["routes_history.py (M1)"]
        R2["routes_prediction.py (M3)"]
        SCH["schemas.py (M3)<br/>Pydantic validation"]
        SVC["prediction_service.py (M3)"]
        REPO["repository.py (M1)"]
        ML["ml/models.py · ml/dataset.py (M2)<br/>ModelRegistry"]
        R1 --> REPO
        R2 --> SCH --> SVC
        SVC --> ML
        SVC --> REPO
    end

    DB[("database.db<br/>SQLite")]
    PKL[["models/registry.joblib"]]

    API_JS -- JSON over HTTP --> R1 & R2
    REPO --> DB
    ML --> PKL
```

The design rules:

1. **Single owner per file.** Every file header names its owner. Cross-module calls go through a small public surface: `repository.*`, `registry.*` and `api.*`.
2. **Thin routes, logic in services.** Route functions validate input and translate errors to HTTP codes. Orchestration lives in `prediction_service.py`.
3. **One feature contract.** `config.FEATURES` defines the seven sensor columns and their order. Training, prediction, the database schema, the form and the CSV export all follow it.
4. **One HTTP gateway.** Only `static/js/api.js` calls `fetch()`, so an API change touches one backend file and one frontend file.

## 2. Request flows

### Prediction

```mermaid
sequenceDiagram
    participant U as User
    participant P as predict.js (M4)
    participant A as api.js (M6)
    participant R as routes_prediction (M3)
    participant S as prediction_service (M3)
    participant M as ModelRegistry (M2)
    participant D as repository (M1)

    U->>P: fill form, click "Predict & save"
    P->>P: client-side validation
    P->>A: api.predict(payload)
    A->>R: POST /api/predict
    R->>R: Pydantic validation (422 on bad input)
    R->>S: run_prediction(request)
    S->>M: predict(model, features)
    M-->>S: label, risk_probability, confidence, drivers
    S->>S: risk_level() + build_recommendation()
    S->>D: insert_prediction(...) and log_event(...)
    D-->>S: stored record (id, rep_id, created_at)
    S-->>A: PredictionRecord JSON
    A-->>P: record
    P->>P: render result card
    P-)P: emit("data:changed") → dashboard + reports refresh
```

### Dataset upload and retraining

1. `dataset.js` checks the extension and the 10 MB limit, then calls `api.uploadDataset(file)`.
2. `POST /api/upload-dataset` reads at most 10 MB plus 1 byte and returns 413 if the file is larger.
3. `parse_uploaded_file()` detects the delimiter and encoding, or reads Excel.
4. `prepare_training_data()` maps column aliases onto `FEATURES`, encodes the target, drops invalid rows, and checks the minimum row count and that both classes are present. Any failure raises `DatasetError`, which the route returns as a 400.
5. `registry.train()` runs a stratified 80/20 split, fits both models and evaluates them. The new models are swapped in under a lock only if every step succeeds.
6. The models are saved to `models/registry.joblib`, a training run is recorded for each model, and the event is logged.
7. The frontend fires `models:changed`, and the metrics, the accuracy card and the model selector all refresh.

## 3. API contract

| Method | Path | Owner | Request | Success response | Errors |
|---|---|---|---|---|---|
| GET | `/api/health` | M3 | none | `{status, models_ready}` | none |
| POST | `/api/predict` | M3 | `PredictionRequest` | `PredictionRecord` | 422 invalid input, 503 models not ready |
| POST | `/api/upload-dataset` | M3 | multipart `file` (.csv/.xlsx/.xls) | `UploadResponse` | 400 bad dataset, 413 too large, 500 training error |
| GET | `/api/models` | M3 | none | `ModelsResponse` (metrics + feature importances) | none |
| POST | `/api/models/reset` | M3 | none | `ModelsResponse` | none |
| GET | `/api/history` | M1 | `?limit=` (optional) | `PredictionRecord[]`, newest first | none |
| GET | `/api/history/{id}` | M1 | none | `PredictionRecord` | 404 |
| GET | `/api/stats` | M1 | none | `{total, at_risk, normal, avg_confidence, devices}` | none |
| DELETE | `/api/delete/{id}` | M1 | none | `{status, deleted: 1}` | 404 |
| POST | `/api/delete-selected` | M1 | `{ids: int[]}` (1 to 10,000) | `{status, deleted: n}` | 422 empty list |
| GET | `/api/logs` | M1 | `?limit=` (default 100) | log rows, newest first | none |
| POST | `/api/auth/login` | M3 | `{username, password}` | `{status, user, expires_at}` + HttpOnly `pm_session` cookie | 401 `invalid_credentials`, 429 `too_many_attempts` |
| GET | `/api/auth/me` | M3 | none | `UserProfile` | 401 `not_authenticated` |
| PUT | `/api/auth/profile` | M3 | `{full_name, role, email, department}` | `UserProfile` | 401, 422 invalid input |
| POST | `/api/auth/change-password` | M3 | `{current_password, new_password}` | `{status, message}` | 400 `current_password_incorrect`, `password_too_short`, `password_needs_letter_and_digit`, `password_same_as_current`; 401 |
| POST | `/api/auth/logout` | M3 | none | `{status, message}`, cookie cleared | none |

**Authentication.** Every endpoint above requires a signed-in session except `/api/health`,
`/api/auth/login`, `/api/auth/logout` and `/api/external-ingest` (sensor hardware). Without
a valid `pm_session` cookie they return `401 {"detail": {"code": "not_authenticated", ...}}`;
`api.js` then fires `auth:expired` and the app returns to the login screen. Auth errors carry a
stable `code` that `i18n.js` translates (`auth.err.<code>`). `UserProfile` never contains the
password hash.

`PredictionRequest`:

```json
{ "device_name": "Main Pump A1", "temperature": 78.5, "vibration": 1.4, "pressure": 125,
  "humidity": 48, "hours": 320, "load": 72, "speed": 1550, "model_type": "Random Forest" }
```

`PredictionRecord` (abridged):

```json
{ "id": 7, "rep_id": "REP-2026-00007", "device_name": "Main Pump A1", "temperature": 78.5, "...": "...",
  "status": "At-Risk", "risk_probability": 91.3, "confidence": 91.3, "risk_level": "critical",
  "drivers": [{"feature": "vibration", "value": 1.4, "normal_mean": 0.85, "z_score": 1.9, "direction": "high"}],
  "model_used": "Random Forest", "recommendation": "Critical failure risk. ...", "created_at": "2026-11-04 15:52:20" }
```

## 4. Database schema (`database.db`)

```mermaid
erDiagram
    predictions {
        INTEGER id PK
        TEXT rep_id UK "REP-YYYY-00001, derived from id"
        TEXT device_name
        REAL temperature
        REAL vibration
        REAL pressure
        REAL humidity
        REAL hours
        REAL load
        REAL speed
        TEXT status "Normal | At-Risk"
        REAL risk_probability "0-100"
        REAL confidence "0-100"
        TEXT risk_level "ok | watch | high | critical"
        TEXT drivers "JSON list"
        TEXT model_used
        TEXT recommendation
        TEXT created_at
    }
    training_runs {
        INTEGER id PK
        TEXT model_name
        TEXT source "synthetic or file name"
        REAL accuracy
        REAL precision
        REAL recall
        REAL f1_score
        INTEGER train_rows
        INTEGER test_rows
        TEXT created_at
    }
    system_logs {
        INTEGER id PK
        TEXT level "INFO | WARNING | ERROR"
        TEXT event
        TEXT message
        TEXT created_at
    }
    users {
        INTEGER id PK
        TEXT username UK "case-insensitive"
        TEXT full_name
        TEXT role
        TEXT email
        TEXT department
        TEXT password_hash "pbkdf2_sha256$iterations$salt$hash"
        TEXT password_changed_at
        TEXT last_login_at
        TEXT created_at
        TEXT updated_at
    }
    sessions {
        TEXT token_hash PK "SHA-256 of the cookie token"
        INTEGER user_id FK
        TEXT created_at
        TEXT expires_at "12 hours after sign-in"
    }
    users ||--o{ sessions : "has"
```

`init_db()` is idempotent. When the `users` table is empty it seeds the default `admin`
account (see `backend/config.py`); it never overwrites a password that was changed later.
It also upgrades the original prototype's `database.db`: missing columns are added with defaults, and legacy text confidences such as `"92.5%"` are converted to numbers when read.

## 5. Machine-learning pipeline

| Step | Detail |
|---|---|
| Baseline data | 2,000 simulated readings. Risk is a noisy non-linear function: heat and vibration dominate, wear grows with hours, overload and off-nominal speed add stress, and humidity matters only above 80 °C. |
| Split | `train_test_split(test_size=0.2, stratify=y, random_state=42)` |
| Random Forest | 200 trees, `max_depth=12`, `min_samples_leaf=2`, `class_weight="balanced"` |
| Decision Tree | `max_depth=8`, `min_samples_leaf=5`, `class_weight="balanced"` |
| Metrics | accuracy, precision, recall, F1 on the test split |
| Inference | `predict()` gives the label; `predict_proba()` gives the risk probability (P(At-Risk)) and the confidence (P(predicted class)) |
| Risk level | `≥80 critical`, `≥50 high`, `≥30 watch`, otherwise `ok`. An At-Risk label is never shown as ok or watch. |
| Drivers | Sensors with \|z\| ≥ 1.5 against the Normal-class training mean and std. Top 3 are returned. |
| Persistence | `joblib` file with the models, metrics, normal profile and feature list. A file saved with a different feature list is ignored, which triggers a retrain. |

## 6. Frontend module map

| Module | Responsibility | Listens to | Emits |
|---|---|---|---|
| `app.js` | boot (session check via `/api/auth/me`), login/logout, navigation (hash routes), refresh orchestration, profile + password change, logs | `data:changed`, `models:changed`, `model:activate`, language change | none |
| `predict.js` | form validation, samples, clear, result card | none | `data:changed` |
| `dataset.js` | drag-and-drop, upload, reset baseline | none | `models:changed` |
| `charts.js` | stat cards, doughnut, trend line, recent table, model metrics, importance chart | none | `model:activate` |
| `reports.js` | table, selection, export, delete, details modal | none | `data:changed` |
| `i18n.js` | dictionaries, `t()`, `setLanguage()`, RTL | none | `onLanguageChange` callbacks |
| `api.js` | every HTTP call, error normalisation | none | none |
| `utils.js` | `escapeHtml`, toasts, `confirmDialog`, number formatting | none | none |

All user-provided text goes through `escapeHtml()` before it is inserted as HTML. CSV exports neutralise spreadsheet formula injection.
