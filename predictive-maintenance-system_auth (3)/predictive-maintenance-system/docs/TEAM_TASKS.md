# Team Task Distribution: 6 Developers
\\
Each member owns a fixed set of files (the owner is named in each file header). Owners review every change to their files. Changes to shared contracts, `backend/config.py`, `backend/api/schemas.py` and `static/js/api.js`, need approval from both sides of the contract.

## Shared contracts (agree these in week 1)

| Contract | Defined in | Producers → Consumers |
|---|---|---|
| Sensor feature list and order | `backend/config.py → FEATURES` | M2 → M1, M3, M4, M5 |
| Repository functions | `backend/database/repository.py` | M1 → M3 |
| `ModelRegistry` API (`train`, `predict`, `summary`, `save`, `load`) | `backend/ml/models.py` | M2 → M3 |
| HTTP request/response shapes | `backend/api/schemas.py` + `static/js/api.js` | M1, M3 → M4, M5 (owned by M6) |
| Frontend events `data:changed`, `models:changed`, `model:activate` | `static/js/app.js` header | M4 ↔ M5 |
| Translation keys | `static/js/i18n.js` | M4, M5 add keys → M6 translates |

Git workflow: `main` is protected. Each member works on `feature/m<N>-<topic>` branches and opens a pull request. Every PR needs one reviewer from a neighbouring layer (M1↔M3, M2↔M3, M4↔M5, M6 reviews anything touching contracts). CI runs `pytest`.

---

## Member 1: Database & Storage Engineer

**Files:** `backend/database/db.py`, `backend/database/repository.py`, `backend/database/__init__.py`, `backend/api/routes_history.py`

**Responsibilities**
- Design the schema for `database.db`: `predictions` (with all seven sensor inputs), `training_runs` and `system_logs`, plus indexes.
- `init_db()`: idempotent table creation and an in-place migration of the prototype's legacy table (missing columns added, text confidences such as `"92.5%"` normalised).
- `get_connection()` context manager: commit on success, roll back on error, always close.
- All SQL lives in `repository.py`: insert, list, get, single and bulk delete, stats, training runs and logs. Use parameterised queries only.
- Report IDs derived from the primary key (`REP-YYYY-00042`), so they stay unique after deletions.
- Endpoints: `GET /api/history`, `GET /api/history/{id}`, `GET /api/stats`, `DELETE /api/delete/{id}`, `POST /api/delete-selected`, `GET /api/logs`.

**Acceptance criteria**
- [ ] `tests/test_database.py` passes, including the legacy-migration test.
- [ ] Deleting an id that does not exist returns 404. Bulk delete returns the number of rows actually removed.
- [ ] No SQL string is built from user input except `?` placeholders.
- [ ] An ER diagram is included in `docs/ARCHITECTURE.md`.
1-#dhom
---

## Member 2: Machine Learning Engineer

**Files:** `backend/ml/dataset.py`, `backend/ml/models.py`, `backend/ml/__init__.py`

**Responsibilities**
- `generate_synthetic_dataset()`: a realistic baseline with noise and non-linear interactions, so the models learn patterns rather than a single threshold.
- `ModelRegistry.train()`: stratified `train_test_split`, `RandomForestClassifier` and `DecisionTreeClassifier`, and evaluation with `accuracy_score`, precision, recall and F1. New models replace the old ones only if training succeeds.
- `ModelRegistry.predict()`: `model.predict()` for the label and `model.predict_proba()` for the risk probability and confidence, plus "risk drivers" (z-scores against the healthy-machine profile).
- Persistence with `joblib` (`save` / `load`), ignoring files saved with a different feature list.
- Upload parsing: `parse_uploaded_file()` (CSV delimiter and encoding detection, Excel) and `prepare_training_data()` (column aliases, target encoding, cleaning, validation through `DatasetError`).
- `risk_level()` thresholds (ok / watch / high / critical).

**Acceptance criteria**
- [ ] `tests/test_ml.py` passes. Both models score above 75% test accuracy on the synthetic baseline.
- [ ] A healthy reading is classified Normal and a failing one At-Risk, with a higher risk probability.
- [ ] Every invalid dataset gives a specific, user-readable error message.
- [ ] Write a one-page note for the report explaining the simulator formula, the hyper-parameters and the metric results.
2-#sayr
---

## Member 3: Backend API & Integration Developer

**Files:** `main.py`, `backend/api/schemas.py`, `backend/api/routes_prediction.py`, `backend/services/prediction_service.py`

**Responsibilities**
- FastAPI app: lifespan start-up (`init_db()` and `bootstrap_models()`), router registration, `/static` mount, `/` serving `index.html`.
- Pydantic models with realistic range validation (for example humidity 0–100) and a fixed `model_type` choice.
- `POST /api/predict`: calls `registry.predict()` (real `predict` and `predict_proba`), builds the recommendation, saves through the repository, and logs the event.
- `POST /api/upload-dataset`: 10 MB limit, parse, validate and retrain, with 400 / 413 / 500 error mapping. CPU-bound training runs in a worker thread (sync route).
- `GET /api/models`, `POST /api/models/reset`, `GET /api/health`.
- Keep the OpenAPI docs at `/docs` accurate, since the frontend team works from them.

**Acceptance criteria**
- [ ] `tests/test_api.py` passes.
- [ ] Predictions keep working after a dataset upload (the feature contract is enforced).
- [ ] A bad upload leaves the previous models active.
- [ ] Every endpoint has a response model and appears correctly in `/docs`.
3-#khaild
---

## Member 4: Frontend UI/UX & Layout Developer

**Files:** `static/index.html`, `static/css/styles.css`, `static/js/app.js`, `static/js/predict.js`, `static/js/dataset.js`

**Responsibilities**
- SPA shell: login screen, sidebar, top bar, hash-based navigation (`#dashboard`, `#predict`, …) with the session kept across reloads.
- Dark Neon design system: colour tokens, panels, buttons, inputs, badges, toasts, modals, and responsive layouts at 1200 / 980 / 760 px. Use CSS logical properties so RTL works without duplicate rules.
- Prediction form: model selector showing live accuracy, rotating **Load sample** presets (ok → watch → high → critical), **Clear**, field-level validation, and an inline result card with a risk gauge, metrics, recommendation and drivers.
- Dataset page: drag-and-drop and keyboard-accessible file picker, client-side type and size checks, upload result summary, **Reset to baseline**.
- Profile page: user details (saved locally) and the recent system activity table.
- Add a `data-i18n` key to every visible string.

**Acceptance criteria**
- [ ] No native `alert()` / `confirm()` dialogs. Use the toasts and `confirmDialog()` from `utils.js`.
- [ ] Usable at 390 px wide, and keyboard navigation works (focus rings visible).
- [ ] Wrong credentials show an inline error. A reload keeps the session and the current page.
4-#saad
---

## Member 5: Data Visualization & Reports Specialist

**Files:** `static/js/charts.js`, `static/js/reports.js`

**Responsibilities**
- Dashboard stat cards: total predictions, unique devices, At-Risk and Normal with percentages, average confidence, and test accuracy for both models.
- Chart.js charts: the equipment-status doughnut, a risk-probability trend for the last 20 predictions with a 50% threshold line, and a feature-importance bar chart (RF and DT). Charts must re-label and mirror for Arabic.
- Recent predictions table on the dashboard. Models page metrics table with **Activate**.
- Reports table: per-row checkbox, header checkbox (with the indeterminate state), **Select All / Deselect All** label toggle, **Export Selected** and **Delete Selected** visible only when rows are selected, **Delete All**, per-row **CSV** and **Delete**.
- **View Details** modal: all sensor values, risk, confidence, model, a localised recommendation and the drivers. It closes with ✕, the backdrop or Esc.
- CSV export: UTF-8 BOM (opens correctly in Excel, including Arabic), all fields, and formula-injection protection.

**Acceptance criteria**
- [ ] The selection survives a data refresh. Deleted rows are removed from the selection.
- [ ] An exported CSV has one header row plus one line per selected report.
- [ ] Charts show an empty state with no data and update without a page reload.
5-#azoz yhya 
---

## Member 6: QA, Localization & System Integration Lead

**Files:** `static/js/i18n.js`, `static/js/api.js`, `static/js/utils.js`, `static/css/rtl.css`, `backend/config.py`, `tests/*`, `README.md`, `docs/*`

**Responsibilities**
- **Integration:** own `api.js` (the only frontend file that calls the backend) and `config.py`. Run weekly integration builds and keep the API contract table in `ARCHITECTURE.md` up to date.
- **Localisation:** complete English and Arabic dictionaries, `setLanguage()` switching `lang` and `dir` on `<html>`, an Arabic font, Unicode isolation of IDs and numbers inside Arabic sentences, and LTR numeric inputs inside the RTL layout. The choice is remembered across reloads.
- **Security helpers:** `escapeHtml()` for all user text, and normalised error messages.
- **QA:** the pytest suite (database, ML, API), a manual test checklist (below), and bug triage.
- **Documentation and presentation:** README, architecture, this file, and `PRESENTATION.md`.

**Manual end-to-end checklist (run before every release)**
- [ ] Login: wrong password shows an error, correct credentials open the dashboard, and a reload stays logged in.
- [ ] Predict all four samples with both models. The risk levels differ and the reports and dashboard update.
- [ ] A device name of `<img src=x onerror=alert(1)>` is shown as text and does not execute.
- [ ] Upload `static/sample_equipment_data.csv` and see the metrics change. Upload a malformed CSV and see a clear error. Reset to baseline.
- [ ] Reports: select all, export, deselect, delete selected, delete all (each with a confirmation).
- [ ] Switch to Arabic on every page. No English remains in static text, the layout mirrors, and the charts re-label.
- [ ] Stop the server: the UI shows "Server offline" or a network error instead of crashing.
6-#azoz hamd
---

## Suggested timeline (8 weeks)

| Week | M1 DB | M2 ML | M3 API | M4 UI | M5 Viz | M6 QA / i18n |
|---|---|---|---|---|---|---|
| 1 | Schema draft | Data simulator | Schemas + stub routes | Wireframes, design tokens | Chart mock-ups | Contracts, repo, CI, `api.js` |
| 2 | `init_db`, repository | Training + metrics | `/predict` on stub model | Shell, login, navigation | Stat cards, doughnut | i18n framework |
| 3 | History & delete APIs | Predict + drivers | Real model wiring | Prediction form + result | Reports table | Arabic dictionary |
| 4 | Training runs, logs | Upload parsing | Upload endpoint | Dataset page | Selection, export, modal | Unit tests |
| 5 | Legacy migration | Persistence | Models / reset endpoints | Profile, responsive | Trend + importance charts | API tests |
| 6 | Integration week: all members fix cross-module bugs; M6 runs the full checklist | | | | | |
| 7 | Performance check | Tune hyper-parameters | Error handling polish | Accessibility pass | RTL chart polish | Regression testing |
| 8 | Final report sections and presentation rehearsal | | | | | |
