"""
app/main.py

FastAPI application. 
The C# wrapper calls POST /score-login on every login attempt.

Run with:
    uvicorn app.main:app --reload
"""

from fastapi import FastAPI
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
import sys
import os
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.policy import decide
from feature_pipeline import process_login_event
from model_manager import (
    increment_event_count,
    is_model_ready,
    should_retrain,
    train_model,
    events_until_ready,
)
from db.queries import (
    save_login_event,
    save_risk_decision,
)

app = FastAPI(title="SSO Anomaly Detection API")


class LoginEvent(BaseModel):
    user_id:       str
    timestamp:     Optional[datetime] = None
    ip:            Optional[str]      = None
    country:       Optional[str]      = None
    city:          Optional[str]      = None
    device:        Optional[str]      = None
    os:            Optional[str]      = None
    browser:       Optional[str]      = None
    login_success: bool               = True
    auth_method:   Optional[str]      = None


@app.post("/score-login")
def score_login(event: LoginEvent):
    """
    Main endpoint. Returns allow or block.

    COLLECT MODE (fewer than 60 events):
        Hard rules still apply.
        Everything else is allowed while data collects.

    SCORING MODE (60+ events, model trained):
        Full ML pipeline runs.

    AUTO-RETRAIN (every 50 new events):
        Runs in background — does not slow down the response.
    """

    event_dict = event.dict()
    event_dict["timestamp"] = datetime.utcnow()

    # ── Step 1: Save raw login event ──────────────────────────────────────────
    try:
        login_event_id = save_login_event(event_dict)
    except Exception as e:
        return {"error": f"DB error: {e}"}

    # ── Step 2: Increment event count ─────────────────────────────────────────
    state = increment_event_count()

    # ── Step 3: Feature pipeline ──────────────────────────────────────────────
    try:
        features = process_login_event(login_event_id, event_dict)
    except Exception as e:
        print(f"[main] Feature pipeline error: {e}")
        features = {}

    # ── Step 4: COLLECT MODE ──────────────────────────────────────────────────
    if not is_model_ready():
        # Trigger first training once 60 events are collected.
        # Must be here — the early return below means Step 8 is never reached.
        if should_retrain():
            threading.Thread(target=train_model, daemon=True).start()

        remaining = events_until_ready()

        hard_result = _check_hard_rules(features)
        if hard_result:
            _save_decision(login_event_id, event.user_id, 0.0, hard_result)
            return {
                "user_id":             event.user_id,
                "login_event_id":      login_event_id,
                "decision":            hard_result["decision"],
                "reason":              hard_result["reason"],
                "risk_score":          0.0,
                "hard_rule_triggered": True,
                "model_status":        "collecting",
                "events_remaining":    remaining,
            }

        _save_decision(login_event_id, event.user_id, 0.0,
                       {"decision": "allow", "reason": "Model collecting data"})
        return {
            "user_id":          event.user_id,
            "login_event_id":   login_event_id,
            "decision":         "allow",
            "reason":           f"Collecting data. {remaining} events remaining.",
            "risk_score":       0.0,
            "model_status":     "collecting",
            "events_remaining": remaining,
        }

    # ── Step 5: Score with model ──────────────────────────────────────────────
    try:
        from app.scorer import score_features
        risk_score = score_features(features)
    except FileNotFoundError:
        threading.Thread(target=train_model, daemon=True).start()
        return {
            "user_id":        event.user_id,
            "login_event_id": login_event_id,
            "decision":       "allow",
            "reason":         "Model reloading",
            "risk_score":     0.0,
            "model_status":   "reloading",
        }

    # ── Step 6: Policy decision ───────────────────────────────────────────────
    try:
        from db.queries import get_user_profile
        profile = get_user_profile(event.user_id)
    except Exception:
        profile = None

    result = decide(risk_score, features, profile)

    # ── Step 7: Save decision ─────────────────────────────────────────────────
    _save_decision(login_event_id, event.user_id, risk_score, result)

    # ── Step 8: Retrain if needed ─────────────────────────────────────────────
    if should_retrain():
        print(f"[main] {state['total_events']} events — triggering retrain...")
        threading.Thread(target=train_model, daemon=True).start()

    # ── Step 9: Return ────────────────────────────────────────────────────────
    return {
        "user_id":             event.user_id,
        "login_event_id":      login_event_id,
        "decision":            result["decision"],
        "reason":              result["reason"],
        "risk_score":          result["risk_score"],
        "hard_rule_triggered": result["hard_rule_triggered"],
        "model_status":        "active",
    }


@app.get("/health")
def health():
    from model_manager import load_state
    state = load_state()
    return {
        "status":           "ok",
        "model_ready":      state["model_ready"],
        "total_events":     state["total_events"],
        "events_remaining": max(0, 60 - state["total_events"]),
        "last_trained_at":  state["last_trained_at"],
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _check_hard_rules(features: dict) -> dict | None:
    """Hard rules that block even before model is trained."""
    if features.get("impossible_travel") == 1:
        return {"decision": "block", "reason": "Impossible travel detected"}
    if features.get("failed_logins_last_5min", 0) >= 5:
        return {"decision": "block", "reason": "Brute force: 5+ failures in 5 min"}
    if (features.get("is_new_country") == 1
            and features.get("is_new_device") == 1
            and features.get("is_new_ip") == 1):
        return {"decision": "block", "reason": "New country + device + IP simultaneously"}
    return None


def _save_decision(login_event_id, user_id, risk_score, result):
    try:
        save_risk_decision(
            login_event_id,
            user_id,
            risk_score,
            result["decision"],
            result.get("reason", ""),
        )
    except Exception as e:
        print(f"[main] Could not save decision: {e}")