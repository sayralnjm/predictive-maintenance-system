# Final Presentation Outline (≈20 minutes + Q&A)

| # | Slide | Presenter | Time | Content |
|---|---|---|---|---|
| 1 | Title | M6 | 0:30 | Project name, team, supervisor |
| 2 | Problem | M6 | 1:30 | Unplanned downtime costs; reactive vs preventive vs **predictive** maintenance |
| 3 | Objectives | M6 | 1:00 | Classify Normal vs At-Risk from 7 sensors, explain why, bilingual dashboard |
| 4 | Architecture | M3 | 2:00 | Diagram from `ARCHITECTURE.md` §1: three tiers, one owner per module |
| 5 | Database design | M1 | 2:00 | ER diagram, why sensor inputs are stored with each prediction, migration of the legacy DB |
| 6 | Data and models | M2 | 3:00 | Simulator formula, RF vs DT, stratified split, metrics table, feature importance chart |
| 7 | API and validation | M3 | 1:30 | Endpoint table, Pydantic ranges, error codes, atomic retraining |
| 8 | **Live demo** | M4 + M5 | 5:00 | See the script below |
| 9 | Localisation | M6 | 1:00 | Live switch to Arabic: RTL layout, translated charts, isolated IDs |
| 10 | Testing | M6 | 1:00 | 23 automated tests, manual checklist, XSS test |
| 11 | Limitations and future work | M2 | 1:00 | Demo auth, simulated data; next: real sensor streams (MQTT), time-series features, remaining-useful-life regression, alerts |
| 12 | Q&A | All | | |

## Live demo script

1. **Login** (M4). Show a wrong password, then sign in as admin / 123456.
2. **Dashboard** (M5). Explain the stat cards and charts.
3. **Prediction** (M4). Click **Load sample** four times and predict each one: ok → watch → high → critical. Point out the gauge, the confidence and the drivers ("vibration above normal").
4. Switch the model to **Decision Tree** and predict the same reading. Compare its hard 0% / 100% probabilities with the Random Forest's graded ones.
5. **Models** (M5). Show the metrics table and the feature importance chart. Vibration and temperature dominate, matching the simulator.
6. **Dataset** (M4 / M3). Upload `sample_equipment_data.csv` and watch the metrics change. Upload a broken file and show the clear error. Click **Reset to baseline**.
7. **Reports** (M5). Select all → export CSV and open it in Excel → view details → delete selected.
8. **Arabic** (M6). Toggle the language on the reports page and dashboard.

## Expected examiner questions (prepare answers)

- Why Random Forest over Decision Tree? Ensembles reduce variance and give calibrated probabilities. Compare F1 on the test split.
- How do you avoid overfitting? Stratified held-out test set, depth limits, `min_samples_leaf`.
- What if the uploaded data is imbalanced? `class_weight="balanced"`, stratified split, and report precision and recall, not just accuracy.
- How would this work with real sensors? Swap the form for a streaming ingestion endpoint. The prediction service and database stay the same.
- Is the login secure? No, it is a demo. Explain the planned token-based authentication.
