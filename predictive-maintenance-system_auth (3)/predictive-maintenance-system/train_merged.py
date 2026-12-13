import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

try:
  df_old = pd.read_csv("sample_equipment_data.csv")
except FileNotFoundError:
  df_old = None

old_count = len(df_old) if df_old is not None else 0
n_samples = max(0, 100000 - old_count)

np.random.seed(42)
simulated_data = {
    "temperature": np.random.uniform(50, 140, n_samples),
    "vibration": np.random.uniform(0.3, 3.5, n_samples),
    "pressure": np.random.uniform(80, 160, n_samples),
    "humidity": np.random.uniform(30, 80, n_samples),
    "hours": np.random.uniform(10, 600, n_samples),
    "load": np.random.uniform(20, 98, n_samples),
    "speed": np.random.uniform(800, 2300, n_samples),
}

df_simulated = pd.DataFrame(simulated_data)
df_simulated["target"] = (
    (df_simulated["temperature"] > 118) | (df_simulated["vibration"] > 2.6)
).astype(int)

if df_old is not None:
  df_combined = pd.concat([df_old, df_simulated], ignore_index=True)
else:
  df_combined = df_simulated

df_combined.to_csv("sample_equipment_data.csv", index=False)

X = df_combined[
    ["temperature", "vibration", "pressure", "humidity", "hours", "load", "speed"]
]
y = df_combined["target"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

rf_model = RandomForestClassifier(n_estimators=100, random_state=42)
rf_model.fit(X_train, y_train)

dt_model = DecisionTreeClassifier(random_state=42)
dt_model.fit(X_train, y_train)

os.makedirs("models", exist_ok=True)
joblib.dump(
    {"random_forest": rf_model, "decision_tree": dt_model},
    "models/registry.joblib",
)

print("Done successfully!")