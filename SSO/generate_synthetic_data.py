"""
generate_synthetic_data.py

Generates realistic synthetic login data for training/testing
your Isolation Forest SSO anomaly detection system.

Improvements:
- Users reuse familiar IPs most of the time
- Some new IPs appear naturally
- Behavioral patterns stay consistent
- Anomalies are injected realistically

Run:
    python generate_synthetic_data.py
"""

import json
import random
from datetime import datetime, timedelta
import os

random.seed(42)

# ─────────────────────────────────────────────────────────────────────────────
# Normal user behavioral profiles
# ─────────────────────────────────────────────────────────────────────────────

USER_PROFILES = {
    "user_001": {
        "country": "Armenia",
        "city": "Yerevan",
        "os": "Windows",
        "browser": "Chrome",
        "usual_hours": (9, 18),
    },
    "user_002": {
        "country": "Armenia",
        "city": "Yerevan",
        "os": "Mac",
        "browser": "Safari",
        "usual_hours": (8, 17),
    },
    "user_003": {
        "country": "Armenia",
        "city": "Gyumri",
        "os": "Windows",
        "browser": "Edge",
        "usual_hours": (10, 19),
    },
    "user_004": {
        "country": "Armenia",
        "city": "Yerevan",
        "os": "Linux",
        "browser": "Firefox",
        "usual_hours": (7, 16),
    },
    "user_005": {
        "country": "Armenia",
        "city": "Vanadzor",
        "os": "Mac",
        "browser": "Chrome",
        "usual_hours": (9, 18),
    },
    "user_006": {
        "country": "Armenia",
        "city": "Yerevan",
        "os": "iOS",
        "browser": "Safari",
        "usual_hours": (8, 20),
    },
    "user_007": {
        "country": "Armenia",
        "city": "Yerevan",
        "os": "Android",
        "browser": "Chrome",
        "usual_hours": (11, 21),
    },
    "user_008": {
        "country": "Armenia",
        "city": "Yerevan",
        "os": "Windows",
        "browser": "Chrome",
        "usual_hours": (9, 18),
    },
    "user_009": {
        "country": "Armenia",
        "city": "Yerevan",
        "os": "Mac",
        "browser": "Firefox",
        "usual_hours": (8, 17),
    },
    "user_010": {
        "country": "Armenia",
        "city": "Yerevan",
        "os": "Windows",
        "browser": "Edge",
        "usual_hours": (9, 18),
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# Anomaly types
# ─────────────────────────────────────────────────────────────────────────────

ANOMALY_TYPES = [
    "new_country",
    "night_login",
    "new_device_os",
    "impossible_travel",
    "brute_force",
    "new_ip_foreign",
]

# ─────────────────────────────────────────────────────────────────────────────
# Helper functions
# ─────────────────────────────────────────────────────────────────────────────

def random_ip(foreign=False):
    """
    Generates fake IPs.
    Local Armenian-style IPs use 10.x.x.x
    Foreign IPs use 185.x.x.x
    """
    if foreign:
        return f"185.{random.randint(1,254)}.{random.randint(1,254)}.{random.randint(1,254)}"

    return f"10.{random.randint(0,5)}.{random.randint(0,254)}.{random.randint(1,254)}"


def random_device(os_name):
    device_map = {
        "Windows": "Desktop-PC",
        "Mac": "MacBook",
        "Linux": "Linux-Workstation",
        "iOS": "iPhone",
        "Android": "Samsung-Galaxy",
    }

    return device_map.get(os_name, "Unknown-Device")


# ─────────────────────────────────────────────────────────────────────────────
# Stable user IP pools
# Each user starts with 3 familiar IPs
# ─────────────────────────────────────────────────────────────────────────────

USER_IP_POOLS = {}

for user_id in USER_PROFILES:
    USER_IP_POOLS[user_id] = [
        random_ip(foreign=False),
        random_ip(foreign=False),
        random_ip(foreign=False),
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Normal event generator
# ─────────────────────────────────────────────────────────────────────────────

def make_normal_event(user_id, profile, base_time):

    hour = random.randint(*profile["usual_hours"])

    ts = base_time.replace(
        hour=hour,
        minute=random.randint(0, 59),
        second=random.randint(0, 59),
    )

    # ── Realistic IP behavior ─────────────────────────────
    # 80% → reuse familiar IP
    # 20% → new IP appears
    # Some new IPs become trusted over time
    # ──────────────────────────────────────────────────────

    if random.random() < 0.8:
        ip = random.choice(USER_IP_POOLS[user_id])

    else:
        ip = random_ip(foreign=False)

        # Sometimes new IP becomes trusted
        if random.random() < 0.5:
            USER_IP_POOLS[user_id].append(ip)

            # Keep only recent trusted IPs
            USER_IP_POOLS[user_id] = USER_IP_POOLS[user_id][-5:]

    return {
        "user_id": user_id,
        "timestamp": ts.isoformat(),
        "ip": ip,
        "country": profile["country"],
        "city": profile["city"],
        "device": random_device(profile["os"]),
        "os": profile["os"],
        "browser": profile["browser"],
        "login_success": True,
        "auth_method": "password",
    }


# ─────────────────────────────────────────────────────────────────────────────
# Anomaly event generator
# ─────────────────────────────────────────────────────────────────────────────

def make_anomaly_event(user_id, profile, base_time, anomaly_type):

    event = make_normal_event(user_id, profile, base_time)

    if anomaly_type == "new_country":

        event["country"] = random.choice(
            ["Germany", "China", "Russia", "USA", "Brazil"]
        )

        event["city"] = "Unknown"
        event["ip"] = random_ip(foreign=True)

    elif anomaly_type == "night_login":

        ts = base_time.replace(
            hour=random.randint(1, 4),
            minute=random.randint(0, 59),
        )

        event["timestamp"] = ts.isoformat()

    elif anomaly_type == "new_device_os":

        new_os = random.choice([
            o for o in ["Windows", "Mac", "Linux", "iOS", "Android"]
            if o != profile["os"]
        ])

        event["os"] = new_os
        event["browser"] = random.choice(
            ["Chrome", "Safari", "Firefox", "Edge"]
        )

        event["device"] = random_device(new_os)

    elif anomaly_type == "impossible_travel":

        event["country"] = "Germany"
        event["city"] = "Berlin"
        event["ip"] = random_ip(foreign=True)

    elif anomaly_type == "brute_force":

        event["login_success"] = False
        event["auth_method"] = "password"

    elif anomaly_type == "new_ip_foreign":

        event["ip"] = random_ip(foreign=True)

        event["country"] = random.choice([
            "Germany",
            "China",
            "Russia",
        ])

    event["is_anomaly"] = True
    event["anomaly_type"] = anomaly_type

    return event


# ─────────────────────────────────────────────────────────────────────────────
# Dataset generator
# ─────────────────────────────────────────────────────────────────────────────

def generate_dataset(num_normal=5000, anomaly_rate=0.05):

    events = []

    start_date = datetime(2024, 1, 1)

    for user_id, profile in USER_PROFILES.items():

        user_event_count = num_normal // len(USER_PROFILES)

        for _ in range(user_event_count):

            day_offset = random.randint(0, 180)

            base_time = start_date + timedelta(days=day_offset)

            # Decide whether event is anomaly
            if random.random() < anomaly_rate:

                anomaly_type = random.choice(ANOMALY_TYPES)

                event = make_anomaly_event(
                    user_id,
                    profile,
                    base_time,
                    anomaly_type,
                )

            else:

                event = make_normal_event(
                    user_id,
                    profile,
                    base_time,
                )

                event["is_anomaly"] = False
                event["anomaly_type"] = None

            events.append(event)

    # Chronological ordering
    events.sort(key=lambda e: e["timestamp"])

    return events


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":

    os.makedirs("data", exist_ok=True)

    events = generate_dataset(
        num_normal=5000,
        anomaly_rate=0.05,
    )

    with open("data/events.json", "w") as f:
        json.dump(events, f, indent=2)

    total = len(events)

    anomalies = sum(1 for e in events if e["is_anomaly"])

    print(
        f"Generated {total} events "
        f"({anomalies} anomalies, "
        f"{total - anomalies} normal)"
    )

    print("Saved to data/events.json")