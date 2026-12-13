# Intelligent Predictive Maintenance System

A graduation project that predicts whether industrial equipment is **Normal** or **At-Risk** from seven sensor readings, using scikit-learn models served by FastAPI and a bilingual (English / Arabic) single-page dashboard.

| Layer | Technology |
|---|---|
| Backend | Python 3.10+, FastAPI, Pydantic v2 |
| Database | SQLite (`database.db`) via the standard `sqlite3` module |
| Machine learning | scikit-learn `RandomForestClassifier`, `DecisionTreeClassifier`, `train_test_split`, `accuracy_score` (+ precision / recall / F1) |
| Frontend | HTML5, CSS3 (Dark Neon theme), vanilla JavaScript ES modules, Chart.js 4 |
| Localisation | English (LTR) and Arabic (RTL), switchable at runtime |

---

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

uvicorn main:app --reload          # or: python main.py
```

Open http://127.0.0.1:8000 and sign in. On the first start the server creates a
default administrator account in `database.db`:

| Username | Initial password |
|---|---|
| `admin` | `Admin@2026` |

Only a PBKDF2-SHA256 hash of the password is stored. Change it from the **Profile**
page after the first sign-in. To seed a different initial password, set the
`PM_ADMIN_PASSWORD` environment variable before the first start (the value is
defined in `backend/config.py`). An existing `database.db` keeps its users: the
admin account is created only when the `users` table is empty.
Interactive API docs are at http://127.0.0.1:8000/docs.

On first start the server creates `database.db`, trains both models on 2,000 synthetic sensor readings and saves them to `models/registry.joblib`. Later starts load the saved models instead of retraining.

Run the test suite:

```bash
pytest
```

---

## Project structure

```
predictive-maintenance-system/
├── main.py                          M3  FastAPI app: lifespan, routers, static mount
├── requirements.txt
├── pytest.ini
├── backend/
│   ├── config.py                    M6  shared constants (feature list, paths, limits)
│   ├── database/                    ── Member 1: Database & Storage ──
│   │   ├── db.py                        schema, init_db(), legacy-schema migration
│   │   └── repository.py                every SQL query (predictions, training runs, logs)
│   ├── ml/                          ── Member 2: Machine Learning ──
│   │   ├── dataset.py                   synthetic data, CSV/Excel parsing, validation
│   │   └── models.py                    ModelRegistry: train, evaluate, predict, save/load
│   ├── security.py              M6  password hashing (PBKDF2), password policy, session tokens
│   ├── services/                    ── Member 3: Backend API & Integration ──
│   │   ├── prediction_service.py        glues ML + DB: predict, upload, bootstrap
│   │   └── auth_service.py              login, lockout, sessions, profile, password change
│   └── api/
│       ├── schemas.py               M3  Pydantic request/response models
│       ├── routes_auth.py           M3  /api/auth/login, me, profile, change-password, logout
│       ├── routes_prediction.py     M3  /api/predict, /api/upload-dataset, /api/models
│       └── routes_history.py        M1  /api/history, /api/delete/{id}, /api/delete-selected
├── static/
│   ├── index.html                   M4  SPA markup (every string has a data-i18n key)
│   ├── sample_equipment_data.csv        200-row example dataset for the upload page
│   ├── css/
│   │   ├── styles.css               M4  Dark Neon theme, layout, responsive rules
│   │   └── rtl.css                  M6  Arabic font + RTL-only tweaks
│   └── js/
│       ├── app.js                   M4  boot, login, navigation, profile, event wiring
│       ├── predict.js               M4  prediction form, samples, clear, result card
│       ├── dataset.js               M4  drag-and-drop upload page
│       ├── charts.js                M5  stat cards, doughnut, trend line, model metrics
│       ├── reports.js               M5  reports table, selection, export, delete, modal
│       ├── i18n.js                  M6  EN/AR dictionaries, RTL switching
│       ├── api.js                   M6  the only file that calls fetch()
│       └── utils.js                 M6  escaping, toasts, confirm dialog
├── tests/                           M6  pytest: database, ML and API tests
└── docs/
    ├── ARCHITECTURE.md                  diagrams, data flow, API contract, DB schema
    ├── TEAM_TASKS.md                    per-member scope, deliverables, acceptance criteria
    └── PRESENTATION.md                  final-presentation outline and demo script
```

---

## Features

- **Real ML predictions**: `/api/predict` runs `model.predict()` and `model.predict_proba()`; confidence and risk probability come straight from the model.
- **Explainable results**: each prediction lists the sensors that deviate most from healthy machines (z-score vs the Normal-class training profile), and the risk is bucketed into *ok / watch / high / critical* with a matching recommendation.
- **Honest metrics**: accuracy, precision, recall and F1 are measured on a held-out 20% stratified test split and shown in the UI, never hard-coded.
- **Custom datasets**: upload CSV (any delimiter, UTF-8/Windows-1256/Latin-1) or Excel. Columns are matched by name with common aliases. Invalid files are rejected with a clear message, and the previous models stay active.
- **Full audit trail**: every prediction stores its sensor inputs, model, probabilities and recommendation, and training runs and system events are logged.
- **Reports**: select / deselect all, conditional *Export Selected* / *Delete Selected*, *Delete All*, per-row CSV download, and a details modal.
- **Bilingual UI**: complete English and Arabic translations with live LTR/RTL switching, including charts.

## Dataset format

| Column | Meaning | Accepted aliases (examples) |
|---|---|---|
| `temperature` | °C | temp, temperature_c |
| `vibration` | mm/s RMS | vib, vibration_mm_s |
| `pressure` | PSI | press, pressure_psi |
| `humidity` | % | hum, relative_humidity |
| `hours` | operating hours since service | operating_hours, runtime_hours |
| `load` | % of rated load | load_percent |
| `speed` | RPM | rpm, speed_rpm |
| `target` | 0 = Normal, 1 = At-Risk | label, failure, status (Normal / At-Risk) |

At least 30 clean rows with both classes present are required.

## Known limitations

- **Sign-in is local and single-server.** Users are stored in SQLite with PBKDF2 password hashes, and sessions use an HttpOnly cookie. Brute-force lockout is kept in memory and resets when the server restarts. Run behind HTTPS and set `PM_COOKIE_SECURE=1` before any deployment outside a classroom.
- **`/api/external-ingest` is public.** It is called by external sensor hardware, which has no browser session. Protect it with a device API key before a real deployment.
- **The synthetic data is simulated.** Its baseline accuracy (~87% Random Forest) reflects the noise built into the simulator. Real accuracy depends on the dataset you upload.
- **Chart.js and the web fonts load from a CDN.** Offline, the app still works, but without charts and with system fonts. To run fully offline, download `chart.umd.min.js` into `static/js/vendor/` and update the `<script>` tag.
