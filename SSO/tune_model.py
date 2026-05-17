"""
tune_model.py

Hyperparameter tuning for the Isolation Forest model using Optuna.
Uses walk-forward validation to respect the chronological order of login events
(same no-leakage guarantee as train_model.py).

Run order:
    1. python generate_synthetic_data.py   (creates data/events.json)
    2. python tune_model.py                (finds best hyperparameters)
    3. python train_model.py               (trains final model — update params manually)
    4. python evaluate_model.py            (verifies performance)

Output:
    - Prints best hyperparameters and AUC to stdout
    - Saves best params to model/best_params.json
    - Saves the best model directly to model/isolation.pkl (ready to use)
    - Saves a study summary plot to model/optuna_study.png (if matplotlib available)
"""

import json
import os
import warnings
from datetime import datetime

import joblib
import numpy as np
import optuna
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score

from features import build_features, FEATURE_COLUMNS
from profile_update import update_user_profile

warnings.filterwarnings("ignore")
optuna.logging.set_verbosity(optuna.logging.WARNING)  # Suppress per-trial noise


# ─────────────────────────────────────────────────────────────────────────────
# 1. Load & prepare data  (identical to train_model.py — no leakage)
# ─────────────────────────────────────────────────────────────────────────────

print("Loading events...")
with open("data/events.json", "r") as f:
    events = json.load(f)

for e in events:
    e["timestamp"] = datetime.fromisoformat(e["timestamp"])

print(f"Loaded {len(events)} events")

print("Building features (chronological, no leakage)...")

user_profiles = {}
feature_table = []
labels = []

for i, event in enumerate(events):
    user_id = event["user_id"]
    profile = user_profiles.get(user_id)
    past_events = events[:i]  # Only past events — same as train_model.py

    features = build_features(event, profile, past_events)
    feature_vector = [features[col] for col in FEATURE_COLUMNS]
    feature_table.append(feature_vector)
    labels.append(1 if event.get("is_anomaly") else 0)

    updated_profile = update_user_profile(profile, event)
    user_profiles[user_id] = updated_profile

X = np.array(feature_table, dtype=float)
y = np.array(labels)

print(f"Feature matrix: {X.shape}  |  Anomalies: {y.sum()} / {len(y)}")


# ─────────────────────────────────────────────────────────────────────────────
# 2. Walk-forward cross-validation scorer
#
#    Why walk-forward instead of random split?
#    Your events are chronological — a user's profile at event #300 was built
#    from events #1-299. Shuffling would let the model "see" future profiles,
#    giving inflated scores that won't hold in production.
#
#    Structure (n_folds=3, ~500 events):
#
#    Fold 1:  [========TRAIN========] [==TEST==]
#    Fold 2:  [============TRAIN============] [==TEST==]
#    Fold 3:  [=================TRAIN=================] [==TEST==]
#
# ─────────────────────────────────────────────────────────────────────────────

def walk_forward_auc(params: dict, n_folds: int = 3) -> float:
    """
    Train on the first k folds, evaluate on fold k+1.
    Returns mean ROC-AUC across all folds (skips folds with no anomalies).
    """
    n = len(X)
    fold_size = n // (n_folds + 1)
    aucs = []

    for fold in range(1, n_folds + 1):
        train_end = fold * fold_size
        test_end  = min(train_end + fold_size, n)

        X_train = X[:train_end]
        X_test  = X[train_end:test_end]
        y_test  = y[train_end:test_end]

        # Skip fold if it has no anomalies — AUC is undefined
        if y_test.sum() == 0:
            continue

        clf = IsolationForest(**params, random_state=42)
        clf.fit(X_train)

        # score_samples returns higher = more normal, so we negate:
        # higher score → more anomalous → matches y=1 for anomalies
        scores = -clf.score_samples(X_test)
        aucs.append(roc_auc_score(y_test, scores))

    return float(np.mean(aucs)) if aucs else 0.0


# ─────────────────────────────────────────────────────────────────────────────
# 3. Optuna objective
# ─────────────────────────────────────────────────────────────────────────────

def objective(trial: optuna.Trial) -> float:
    params = {
        # Number of trees — more = more stable but slower
        "n_estimators": trial.suggest_int("n_estimators", 50, 300),

        # Fraction of data expected to be anomalous
        # Your generator uses 5%, so we search around that
        "contamination": trial.suggest_float("contamination", 0.01, 0.15),

        # Subsample size per tree — smaller = faster, more diversity
        "max_samples": trial.suggest_float("max_samples", 0.1, 1.0),

        # Feature fraction per tree — helps when features are correlated
        "max_features": trial.suggest_float("max_features", 0.5, 1.0),
    }
    return walk_forward_auc(params)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Run the study
# ─────────────────────────────────────────────────────────────────────────────

N_TRIALS = 60  # Increase for more thorough search (each trial is fast here)

print(f"\nRunning Optuna study ({N_TRIALS} trials, walk-forward AUC)...")
print("Progress: ", end="", flush=True)

completed = [0]

def progress_callback(study, trial):
    completed[0] += 1
    if completed[0] % 10 == 0:
        print(f"{completed[0]}..", end="", flush=True)

study = optuna.create_study(
    direction="maximize",
    sampler=optuna.samplers.TPESampler(seed=42),  # Bayesian, reproducible
    pruner=optuna.pruners.MedianPruner(),         # Kill bad trials early
)
study.optimize(objective, n_trials=N_TRIALS, callbacks=[progress_callback])
print(" done.\n")


# ─────────────────────────────────────────────────────────────────────────────
# 5. Results
# ─────────────────────────────────────────────────────────────────────────────

best_params = study.best_params
best_auc    = study.best_value

print("=" * 55)
print(f"  Best walk-forward AUC : {best_auc:.4f}")
print(f"  Best hyperparameters  :")
for k, v in best_params.items():
    print(f"    {k:<20} = {v}")
print("=" * 55)

# Show top 5 trials for comparison
print("\nTop 5 trials:")
trials_df = study.trials_dataframe().sort_values("value", ascending=False).head(5)
cols = ["number", "value"] + [c for c in trials_df.columns if c.startswith("params_")]
print(trials_df[cols].to_string(index=False))


# ─────────────────────────────────────────────────────────────────────────────
# 6. Re-train final model on ALL data with best params
# ─────────────────────────────────────────────────────────────────────────────

print("\nRe-training final model on full dataset with best params...")
final_model = IsolationForest(**best_params, random_state=42)
final_model.fit(X)

# Full-data AUC (optimistic — for reference only, not the real score)
full_scores = -final_model.score_samples(X)
full_auc = roc_auc_score(y, full_scores)
print(f"Full-data AUC (train set, optimistic): {full_auc:.4f}")
print(f"Walk-forward AUC (honest estimate)   : {best_auc:.4f}")


# ─────────────────────────────────────────────────────────────────────────────
# 7. Save everything
# ─────────────────────────────────────────────────────────────────────────────

os.makedirs("model", exist_ok=True)

joblib.dump(final_model, "model/isolation.pkl")
print("\nSaved: model/isolation.pkl")

joblib.dump(FEATURE_COLUMNS, "model/feature_columns.pkl")
print("Saved: model/feature_columns.pkl")

np.save("model/train_labels.npy", y)
print("Saved: model/train_labels.npy")

with open("model/best_params.json", "w") as f:
    json.dump({"best_params": best_params, "walk_forward_auc": best_auc}, f, indent=2)
print("Saved: model/best_params.json")

# Optional: save Optuna visualisation (requires matplotlib)
try:
    import matplotlib
    matplotlib.use("Agg")
    fig = optuna.visualization.matplotlib.plot_param_importances(study)
    fig.figure.savefig("model/optuna_param_importance.png", bbox_inches="tight")
    print("Saved: model/optuna_param_importance.png")
except Exception:
    pass  # matplotlib not available — skip silently

print("\nDone. Run evaluate_model.py to validate performance.")
print(f"\nTo use these params in train_model.py, replace the IsolationForest call with:")
print(f"  IsolationForest(**{best_params}, random_state=42)")
