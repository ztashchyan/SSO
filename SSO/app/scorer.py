"""
app/scorer.py

Loads the trained Isolation Forest model and scores a feature vector.
Model is loaded ONCE at startup, not on every request.
"""

import numpy as np
import joblib
from pathlib import Path

MODEL_PATH      = Path("model/isolation.pkl")
COLUMNS_PATH    = Path("model/feature_columns.pkl")
THRESHOLDS_PATH = Path("model/thresholds.pkl")

_model           = None
_feature_columns = None
_thresholds      = None


def _load():
    global _model, _feature_columns, _thresholds
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Model not found at {MODEL_PATH}. Run train_model.py first."
            )
        _model           = joblib.load(MODEL_PATH)
        _feature_columns = joblib.load(COLUMNS_PATH)
        _thresholds      = joblib.load(THRESHOLDS_PATH)


def score_features(features: dict) -> float:
    """
    Takes a feature dict, returns a risk score between 0.0 and 1.0.
    0.0 = completely normal
    1.0 = highly anomalous

    Uses decision_function() not predict().
    decision_function() gives the raw score independent of contamination.
    We normalise using the training distribution saved in thresholds.pkl.
    """
    _load()

    feature_vector = np.array(
        [[features[col] for col in _feature_columns]],
        dtype=float
    )

    # More negative = more anomalous
    raw_score = _model.decision_function(feature_vector)[0]
    # Flip so higher = more anomalous
    anomaly_score = -raw_score

    # Normalise to [0, 1] using percentile bounds from the training set.
    # mean          → 0.0  (perfectly average = no risk)
    # block_threshold (99th pct) → 1.0  (worst of training = maximum risk)
    # BLOCK_THRESHOLD = 0.50 in policy.py therefore fires only on events that
    # are halfway between the training mean and the 99th percentile — well into
    # genuinely anomalous territory.
    mean        = _thresholds["score_mean"]
    block_ceil  = _thresholds["block_threshold"]
    span        = block_ceil - mean
    if span > 0:
        normalised = float(np.clip((anomaly_score - mean) / span, 0.0, 1.0))
    else:
        normalised = 0.0

    return normalised


def get_thresholds() -> dict:
    _load()
    return _thresholds
