"""
feature_pipeline.py

Takes a login event, loads the user profile, builds the feature vector,
saves it to the database, and returns the features.

This is called by main.py on every login request.
It is the bridge between raw login data and the ML model.
"""

from features import build_features
from profile_update import update_user_profile
from db.queries import (
    get_user_profile,
    save_user_profile,
    get_user_login_history,
    save_feature_vector,
)


def process_login_event(login_event_id: int, event: dict) -> dict:
    """
    Full feature pipeline for one login event.

    Steps:
    1. Load user profile from database
    2. Load recent login history for failed_logins_last_5min
    3. Build 17 feature numbers from event + profile
    4. Save feature vector to feature_vectors table
    5. Update user profile with new login data
    6. Save updated profile to database
    7. Return features for scoring

    Args:
        login_event_id: the DB row ID of the already-saved login event
        event: the login event dict with keys:
               user_id, timestamp, ip, country, city,
               device, os, browser, login_success, auth_method

    Returns:
        features dict with 17 keys matching FEATURE_COLUMNS
    """
    user_id = event.get("user_id")

    # Step 1: Load user profile
    try:
        profile = get_user_profile(user_id)
    except Exception as e:
        print(f"[Pipeline] Could not load profile for {user_id}: {e}")
        profile = None

    # Step 2: Load past events for failed_logins_last_5min feature
    try:
        past_events = get_user_login_history(user_id, limit=50)
    except Exception as e:
        print(f"[Pipeline] Could not load history for {user_id}: {e}")
        past_events = []

    # Step 3: Build features
    features = build_features(event, profile, past_events)

    # Step 4: Save feature vector to DB
    try:
        save_feature_vector(login_event_id, user_id, features)
    except Exception as e:
        print(f"[Pipeline] Could not save feature vector: {e}")

    # Step 5 + 6: Update and save user profile
    try:
        updated_profile = update_user_profile(profile, event)
        save_user_profile(user_id, updated_profile)
    except Exception as e:
        print(f"[Pipeline] Could not update profile: {e}")

    return features