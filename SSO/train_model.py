"""
train_model.py

Trains the Isolation Forest model and saves all required files.

Run order:
    1. python generate_synthetic_data.py   (first time only — creates fake data)
    2. python train_model.py               (trains and saves the model)
    3. python evaluate_model.py            (checks if model works)

When you have real data (500+ real logins in the database):
    Change USE_REAL_DATA = True below
    Then run train_model.py again to retrain on real data.
"""

import json
import os
import shutil
from datetime import datetime

import numpy as np
import joblib
from sklearn.ensemble import IsolationForest

from features import build_features, FEATURE_COLUMNS
from profile_update import update_user_profile

# ── Set this to True when you have real login data in the database ────────────
USE_REAL_DATA = False


# ── Load events ───────────────────────────────────────────────────────────────
if USE_REAL_DATA:
    print("Loading real login events from database...")
    from db.queries import get_all_login_events
    events = get_all_login_events()
    print(f"Loaded {len(events)} real events")
else:
    print("Loading synthetic events from data/events.json...")
    with open("data/events.json", "r") as f:
        events = json.load(f)
    for e in events:
        e["timestamp"] = datetime.fromisoformat(e["timestamp"])
    print(f"Loaded {len(events)} synthetic events")


# ── Build feature table ───────────────────────────────────────────────────────
print("Building features...")

user_profiles = {}
feature_table = []
labels        = []

for i, event in enumerate(events):
    user_id     = event["user_id"]
    profile     = user_profiles.get(user_id)
    past_events = events[:i]  # Only past events — no data leakage

    features = build_features(event, profile, past_events)

    feature_vector = [features[col] for col in FEATURE_COLUMNS]
    feature_table.append(feature_vector)
    labels.append(1 if event.get("is_anomaly") else 0)

    updated_profile = update_user_profile(profile, event)
    user_profiles[user_id] = updated_profile

X      = np.array(feature_table, dtype=float)
labels = np.array(labels)
print(f"Feature matrix shape: {X.shape}")


# ── Train Isolation Forest ────────────────────────────────────────────────────
print("Training Isolation Forest...")

# These values come from tune_model.py (Optuna hyperparameter tuning)
model = IsolationForest(
    n_estimators  = 187,
    max_samples   = 0.31507135471554304,
    max_features  = 0.8165084371778777,
    contamination = "auto",
    random_state  = 42,
)

model.fit(X)
print("Model trained.")


# ── Calculate thresholds from training scores ─────────────────────────────────
raw_scores    = model.decision_function(X)
anomaly_scores = -raw_scores

p95 = float(np.percentile(anomaly_scores, 95))
p99 = float(np.percentile(anomaly_scores, 99))

print(f"\nScore distribution:")
print(f"  Mean:  {anomaly_scores.mean():.4f}")
print(f"  Std:   {anomaly_scores.std():.4f}")
print(f"  p95:   {p95:.4f}  ← MFA threshold (flags 5% of logins)")
print(f"  p99:   {p99:.4f}  ← Block threshold (flags 1% of logins)")

thresholds = {
    "mfa_threshold":   p95,
    "block_threshold": p99,
    "score_mean":      float(anomaly_scores.mean()),
    "score_std":       float(anomaly_scores.std()),
}


# ── Save everything ───────────────────────────────────────────────────────────
os.makedirs("model", exist_ok=True)

# Back up old model before overwriting
if os.path.exists("model/isolation.pkl"):
    shutil.copy("model/isolation.pkl", "model/isolation_backup.pkl")
    print("Old model backed up to model/isolation_backup.pkl")

joblib.dump(model,          "model/isolation.pkl")
joblib.dump(FEATURE_COLUMNS,"model/feature_columns.pkl")
joblib.dump(thresholds,     "model/thresholds.pkl")
np.save("model/train_labels.npy", labels)

print("\nModel saved to model/isolation.pkl")
print("Feature columns saved to model/feature_columns.pkl")
print("Thresholds saved to model/thresholds.pkl")
print("Labels saved to model/train_labels.npy")
print("\nDone. Run evaluate_model.py to check performance.")
