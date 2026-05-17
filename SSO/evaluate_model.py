"""
evaluate_model.py

Evaluates how well the trained Isolation Forest detects anomalies.

Since Isolation Forest is UNSUPERVISED (it was trained without labels),
we evaluate it by comparing its predictions against the "is_anomaly" labels
we embedded in the synthetic data. This tells us if the model's sense of
"unusual" matches our ground truth.

Run after train_model.py:
    python evaluate_model.py

What good results look like:
    - Precision > 0.5   (when it says anomaly, it's right more than half the time)
    - Recall > 0.4      (it catches at least 40% of real anomalies)
    - AUC-ROC > 0.7     (much better than random guessing)
"""

import numpy as np
import joblib
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    roc_auc_score,
    precision_recall_curve,
    average_precision_score,
)
import json
from datetime import datetime

from features import build_features, FEATURE_COLUMNS
from profile_update import update_user_profile
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Load model
print("Loading model...")
model = joblib.load("model/isolation.pkl")
feature_columns = joblib.load("model/feature_columns.pkl")


# Rebuild features from events (same pipeline as training)
print("Rebuilding feature matrix from events...")

with open("data/events.json", "r") as f:
    events = json.load(f)

for e in events:
    e["timestamp"] = datetime.fromisoformat(e["timestamp"])

user_profiles = {}
feature_table = []
labels = []

for i, event in enumerate(events):
    user_id = event["user_id"]
    profile = user_profiles.get(user_id)
    past_events = events[:i]

    features = build_features(event, profile, past_events)
    feature_vector = [features[col] for col in feature_columns]
    feature_table.append(feature_vector)
    labels.append(1 if event.get("is_anomaly") else 0)

    updated_profile = update_user_profile(profile, event)
    user_profiles[user_id] = updated_profile

X = np.array(feature_table, dtype=float)
y_true = np.array(labels)  # 1 = anomaly, 0 = normal


# ── Get model predictions ────────────────────────────────────────────────────
# Isolation Forest predict() returns: -1 for anomaly, +1 for normal
raw_predictions = model.predict(X)
y_pred = (raw_predictions == -1).astype(int)  # Convert to 1=anomaly, 0=normal

# decision_function() returns a score: lower = more anomalous
# We negate it so higher = more anomalous (standard for AUC-ROC)
anomaly_scores = -model.decision_function(X)


# ── Print evaluation results ─────────────────────────────────────────────────
print("\n" + "="*60)
print("ISOLATION FOREST EVALUATION RESULTS")
print("="*60)

print(f"\nTotal events:    {len(y_true)}")
print(f"Real anomalies:  {y_true.sum()} ({100*y_true.mean():.1f}%)")
print(f"Flagged by model:{y_pred.sum()} ({100*y_pred.mean():.1f}%)")

print("\n── Classification Report ")
print(classification_report(y_true, y_pred, target_names=["Normal", "Anomaly"]))

print("── Confusion Matrix ")
cm = confusion_matrix(y_true, y_pred)
tn, fp, fn, tp = cm.ravel()
print(f"  True Negatives  (correctly allowed):  {tn}")
print(f"  False Positives (wrongly flagged):     {fp}  ← false alarms")
print(f"  False Negatives (missed anomalies):    {fn}  ← dangerous misses")
print(f"  True Positives  (correctly caught):    {tp}")

print("\n── Key Metrics ")
try:
    auc_roc = roc_auc_score(y_true, anomaly_scores)
    print(f"  AUC-ROC score:        {auc_roc:.3f}  (1.0 = perfect, 0.5 = random guessing)")
except Exception as e:
    print(f"  AUC-ROC: could not compute ({e})")

avg_precision = average_precision_score(y_true, anomaly_scores)
print(f"  Average Precision:    {avg_precision:.3f}  (area under precision-recall curve)")

print("\n Anomaly Score Distribution ")
normal_scores = anomaly_scores[y_true == 0]
anomaly_only_scores = anomaly_scores[y_true == 1]
print(f"  Normal events   — mean score: {normal_scores.mean():.3f}, std: {normal_scores.std():.3f}")
print(f"  Anomaly events  — mean score: {anomaly_only_scores.mean():.3f}, std: {anomaly_only_scores.std():.3f}")
print("  (Anomaly scores should be higher than normal scores for a working model)")

print("\n Per-Anomaly-Type Breakdown ")
with open("data/events.json", "r") as f:
    raw_events = json.load(f)

from collections import defaultdict
type_results = defaultdict(lambda: {"total": 0, "caught": 0})

for i, event in enumerate(raw_events):
    if event.get("is_anomaly"):
        atype = event.get("anomaly_type", "unknown")
        type_results[atype]["total"] += 1
        if y_pred[i] == 1:
            type_results[atype]["caught"] += 1

for atype, counts in sorted(type_results.items()):
    rate = counts["caught"] / counts["total"] if counts["total"] > 0 else 0
    print(f"  {atype:<22} caught {counts['caught']}/{counts['total']} ({100*rate:.0f}%)")
print("\n=== Correlation Matrix ===")

# Convert feature table into DataFrame
df = pd.DataFrame(feature_table, columns=feature_columns)

# Compute correlations
corr_matrix = df.corr(numeric_only=True)

# Print matrix
print(corr_matrix)

# Plot heatmap
plt.figure(figsize=(14, 12))

sns.heatmap(
    corr_matrix,
    annot=True,
    fmt=".2f",
    cmap="coolwarm",
    square=True
)

plt.title("Feature Correlation Matrix")
plt.tight_layout()

# Save image
plt.savefig("correlation_heatmap.png")

# Show plot
plt.show()
print("\n── How to Interpret These Results ────────────────────────")
print("""
  AUC-ROC >= 0.75  → Model is working well
  AUC-ROC 0.6-0.75 → Model is learning something but needs improvement
  AUC-ROC < 0.6    → Model is barely better than random; check your features

  False Positives: Users flagged for MFA when they were actually normal.
                   Too many = annoying to users.
  False Negatives: Real attacks the model missed.
                   Too many = dangerous.

  For an SSO system, lower False Negatives matter more than lower False Positives.
""")

# Example:
# df = pd.DataFrame(all_feature_rows)

import joblib

model = joblib.load("model/isolation.pkl")

print(model)

import joblib

cols = joblib.load("model/feature_columns.pkl")

print(cols)
import numpy as np

labels = np.load("model/train_labels.npy")

print(labels[:20])
print(labels.shape)