"""
seed_logins.py

Posts 60 normal login events (6 per user, 10 users) to the ML model API
to establish behavioral baselines and trigger initial model training.

Run AFTER starting the server:
    uvicorn app.main:app --reload
    python seed_logins.py
"""

import sys
import random
from datetime import datetime, timedelta

import requests

random.seed(42)

BASE_URL = "http://localhost:8000"

USER_PROFILES = {
    "user_001": {"country": "Armenia", "city": "Yerevan",   "os": "Windows", "browser": "Chrome",  "usual_hours": (9, 18)},
    "user_002": {"country": "Armenia", "city": "Yerevan",   "os": "Mac",     "browser": "Safari",  "usual_hours": (8, 17)},
    "user_003": {"country": "Armenia", "city": "Gyumri",    "os": "Windows", "browser": "Edge",    "usual_hours": (10, 19)},
    "user_004": {"country": "Armenia", "city": "Yerevan",   "os": "Linux",   "browser": "Firefox", "usual_hours": (7, 16)},
    "user_005": {"country": "Armenia", "city": "Vanadzor",  "os": "Mac",     "browser": "Chrome",  "usual_hours": (9, 18)},
    "user_006": {"country": "Armenia", "city": "Yerevan",   "os": "iOS",     "browser": "Safari",  "usual_hours": (8, 20)},
    "user_007": {"country": "Armenia", "city": "Yerevan",   "os": "Android", "browser": "Chrome",  "usual_hours": (11, 21)},
    "user_008": {"country": "Armenia", "city": "Yerevan",   "os": "Windows", "browser": "Chrome",  "usual_hours": (9, 18)},
    "user_009": {"country": "Armenia", "city": "Yerevan",   "os": "Mac",     "browser": "Firefox", "usual_hours": (8, 17)},
    "user_010": {"country": "Armenia", "city": "Yerevan",   "os": "Windows", "browser": "Edge",    "usual_hours": (9, 18)},
}

DEVICE_MAP = {
    "Windows": "Desktop-PC",
    "Mac":     "MacBook",
    "Linux":   "Linux-Workstation",
    "iOS":     "iPhone",
    "Android": "Samsung-Galaxy",
}

def _random_local_ip():
    return f"10.{random.randint(0, 5)}.{random.randint(0, 254)}.{random.randint(1, 254)}"

# Stable 3-IP pool per user — seeded identically to generate_synthetic_data.py
USER_IP_POOLS = {uid: [_random_local_ip(), _random_local_ip(), _random_local_ip()] for uid in USER_PROFILES}


def build_events() -> list[dict]:
    """
    6 logins per user spread ~5 days apart over the past 30 days.
    All normal: familiar IP, correct country/device, daytime hours, successful auth.
    """
    events = []
    seed_start = datetime(2026, 4, 25)

    for user_id, profile in USER_PROFILES.items():
        for i in range(6):
            day = seed_start + timedelta(days=i * 5)
            hour = random.randint(*profile["usual_hours"])
            ts = day.replace(
                hour=hour,
                minute=random.randint(0, 59),
                second=random.randint(0, 59),
                microsecond=0,
            )
            events.append({
                "user_id":       user_id,
                "timestamp":     ts.isoformat(),
                "ip":            random.choice(USER_IP_POOLS[user_id]),
                "country":       profile["country"],
                "city":          profile["city"],
                "device":        DEVICE_MAP[profile["os"]],
                "os":            profile["os"],
                "browser":       profile["browser"],
                "login_success": True,
                "auth_method":   "password",
            })

    events.sort(key=lambda e: e["timestamp"])
    return events


def main():
    events = build_events()
    total = len(events)
    print(f"Seeding {total} login events -> {BASE_URL}/score-login\n")

    success = 0
    failed  = 0

    for idx, event in enumerate(events, start=1):
        try:
            resp = requests.post(f"{BASE_URL}/score-login", json=event, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            decision     = data.get("decision", "?")
            risk_score   = data.get("risk_score", "?")
            model_status = data.get("model_status", "?")
            print(
                f"[{idx:02}/{total}] {event['user_id']}  "
                f"{event['timestamp'][:16]}  "
                f"-> {decision:<6}  score={risk_score}  [{model_status}]"
            )
            success += 1
        except requests.exceptions.ConnectionError:
            print("ERROR: Cannot reach the ML model. Is 'uvicorn app.main:app --reload' running?")
            sys.exit(1)
        except Exception as exc:
            print(f"[{idx:02}/{total}] {event['user_id']} FAILED: {exc}")
            failed += 1

    print(f"\n{'─' * 55}")
    print(f"Done — {success} sent, {failed} failed")
    if success >= 60:
        print("60 events recorded. Model training will trigger automatically.")
        print("Check GET /health to confirm model_status = 'trained'.")


if __name__ == "__main__":
    main()
