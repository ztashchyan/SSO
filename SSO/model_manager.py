"""
model_manager.py

Manages the model lifecycle:
- Tracks how many login events have been collected
- Trains the model once 60 events are collected
- Retrains every 50 new events to keep learning
- Reloads the model in scorer.py after every retrain

This file is the brain that decides:
    "Do we have enough data to score yet?"
    "Is it time to retrain?"
"""

import os
import json
import shutil
import numpy as np
import joblib
from datetime import datetime
from sklearn.ensemble import IsolationForest

from features import build_features, FEATURE_COLUMNS
from profile_update import update_user_profile

# ── Constants ─────────────────────────────────────────────────────────────────
MIN_EVENTS_TO_TRAIN = 60   # Minimum events before model starts scoring
RETRAIN_EVERY       = 50   # Retrain every N new events after initial training
STATE_FILE          = "model/training_state.json"  # Tracks event count


# ── State management ──────────────────────────────────────────────────────────
def load_state() -> dict:
    """
    Loads the training state from disk.
    State tracks:
        total_events    — how many events have been collected total
        last_trained_at — how many events were in DB when we last trained
        model_ready     — whether the model has been trained at least once
    """
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {
        "total_events":    0,
        "last_trained_at": 0,
        "model_ready":     False,
    }


def save_state(state: dict):
    os.makedirs("model", exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def increment_event_count() -> dict:
    """Call this every time a new login event is saved. Returns updated state."""
    state = load_state()
    state["total_events"] += 1
    save_state(state)
    return state


def is_model_ready() -> bool:
    """Returns True if the model has been trained and is ready to score."""
    state = load_state()
    return state.get("model_ready", False)


def should_retrain() -> bool:
    """
    Returns True if enough new events have arrived since last training.
    First training: when total_events >= MIN_EVENTS_TO_TRAIN (60)
    Subsequent:     every RETRAIN_EVERY (50) new events
    """
    state = load_state()
    total       = state["total_events"]
    last_trained = state["last_trained_at"]

    # First time training
    if not state["model_ready"] and total >= MIN_EVENTS_TO_TRAIN:
        return True

    # Ongoing retraining every 50 events
    if state["model_ready"] and (total - last_trained) >= RETRAIN_EVERY:
        return True

    return False


def events_until_ready() -> int:
    """How many more events needed before first training."""
    state = load_state()
    remaining = MIN_EVENTS_TO_TRAIN - state["total_events"]
    return max(0, remaining)


# ── Training ──────────────────────────────────────────────────────────────────
def train_model():
    """
    Loads all login events from the database, builds features,
    trains the Isolation Forest, saves all model files,
    and reloads the scorer so new requests use the new model immediately.
    """
    print(f"[ModelManager] Starting training...")

    from db.queries import get_all_login_events
    events = get_all_login_events()

    if len(events) < MIN_EVENTS_TO_TRAIN:
        print(f"[ModelManager] Not enough events ({len(events)}/{MIN_EVENTS_TO_TRAIN}). Skipping.")
        return False

    # Convert timestamps if they are strings
    for e in events:
        if isinstance(e["timestamp"], str):
            e["timestamp"] = datetime.fromisoformat(e["timestamp"])

    # Build feature table
    user_profiles = {}
    feature_table = []

    for i, event in enumerate(events):
        user_id     = event["user_id"]
        profile     = user_profiles.get(user_id)
        past_events = events[:i]

        features       = build_features(event, profile, past_events)
        feature_vector = [features[col] for col in FEATURE_COLUMNS]
        feature_table.append(feature_vector)

        updated_profile = update_user_profile(profile, event)
        user_profiles[user_id] = updated_profile

    X = np.array(feature_table, dtype=float)
    print(f"[ModelManager] Feature matrix: {X.shape}")

    # Train
    model = IsolationForest(
        n_estimators  = 187,
        max_samples   = 0.31507135471554304,
        max_features  = 0.8165084371778777,
        contamination = "auto",
        random_state  = 42,
    )
    model.fit(X)

    # Calculate thresholds
    anomaly_scores = -model.decision_function(X)
    thresholds = {
        "mfa_threshold":   float(np.percentile(anomaly_scores, 95)),
        "block_threshold": float(np.percentile(anomaly_scores, 99)),
        "score_mean":      float(anomaly_scores.mean()),
        "score_std":       float(anomaly_scores.std()),
    }

    # Back up old model
    os.makedirs("model", exist_ok=True)
    if os.path.exists("model/isolation.pkl"):
        shutil.copy("model/isolation.pkl", "model/isolation_backup.pkl")

    # Save new model
    joblib.dump(model,           "model/isolation.pkl")
    joblib.dump(FEATURE_COLUMNS, "model/feature_columns.pkl")
    joblib.dump(thresholds,      "model/thresholds.pkl")

    # Update state
    state = load_state()
    state["total_events"]    = len(events)
    state["last_trained_at"] = len(events)
    state["model_ready"]     = True
    save_state(state)

    # Force scorer.py to reload the new model on next request
    _reload_scorer()

    print(f"[ModelManager] Training complete. "
          f"Events: {len(events)}, "
          f"MFA threshold: {thresholds['mfa_threshold']:.4f}, "
          f"Block threshold: {thresholds['block_threshold']:.4f}")
    return True


def _reload_scorer():
    """Forces scorer.py to drop its cached model so it reloads on next call."""
    try:
        import app.scorer as scorer
        scorer._model           = None
        scorer._feature_columns = None
        scorer._thresholds      = None
        print("[ModelManager] Scorer cache cleared — will reload on next request.")
    except Exception as e:
        print(f"[ModelManager] Could not reload scorer: {e}")
