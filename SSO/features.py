from datetime import timedelta

# The order here must exactly match the order features are built in build_features().
FEATURE_COLUMNS = [
    "is_night",
    "is_weekend",
    "day_of_week",
    "login_hour_zscore",
    "time_since_last_login",
    "is_new_ip",
    "ip_risk_score",
    "is_new_country",
    "is_new_city",
    "is_new_device",
    "os_encoded",
    "os_is_new",
    "browser_encoded",
    "browser_is_new",
    "failed_logins_last_5min",
    "auth_method_encoded",
    "impossible_travel",
]


def extract_hour(timestamp):
    return timestamp.hour


def is_night(hour):
    return 1 if hour < 7 else 0


def is_weekend(timestamp):
    return 1 if timestamp.weekday() in (5, 6) else 0


def day_of_week(timestamp):
    return timestamp.weekday()


def login_hour_zscore(hour, avg_hour, std_hour):
    if not std_hour or std_hour == 0:
        return 0.0

    return (hour - avg_hour) / std_hour


def time_since_last_login(current_ts, last_ts):
    if last_ts is None:
        return 99999.0

    diff = current_ts - last_ts
    return diff.total_seconds() / 60.0


def is_new_ip(ip, last_ips):
    return 1 if ip not in last_ips else 0


def ip_risk_score(ip, ip_history, country):
    if not ip:
        return 1.0

    if ip not in ip_history:
        risk = 0.9
    else:
        count = ip_history.count(ip)
        risk = 1.0 / (count + 1)

    if country and country != "Armenia":
        risk += 0.1

    return min(risk, 1.0)


def mismatch(a, b):
    return 1 if a != b else 0


def encode_os(os_name):
    os_map = {
        "Windows": 0,
        "Mac": 1,
        "Linux": 2,
        "Android": 3,
        "iOS": 4,
    }

    return os_map.get(os_name, 99)


def encode_browser(browser):
    browser_map = {
        "Chrome": 0,
        "Safari": 1,
        "Firefox": 2,
        "Edge": 3,
    }

    return browser_map.get(browser, 99)


def failed_logins_last_5min(user_id, past_events, current_ts):

    cutoff = current_ts - timedelta(minutes=5)

    return sum(
        1 for e in past_events
        if e.get("user_id") == user_id
        and not e.get("login_success", False)
        and cutoff < e["timestamp"] < current_ts
    )


def encode_auth(method):

    if not method:
        return 99

    auth_map = {
        "password": 0,
    }

    return auth_map.get(method.lower(), 99)


def impossible_travel(new_country, current_ts, profile):

    last_country = profile.get("country")
    last_ts = profile.get("last_login_ts")

    if not new_country or not last_country or not last_ts:
        return 0

    if new_country != last_country:

        minutes_diff = (
            current_ts - last_ts
        ).total_seconds() / 60

        # Less than 4 hours between countries
        if minutes_diff < 240:
            return 1

    return 0


def build_features(event, profile, past_events=None):
    """
    Builds a feature vector for one login event.

    Args:
        event: current login event dict
        profile: user's current profile dict
        past_events: ONLY events before this one
    """

    if past_events is None:
        past_events = []

    # First-time login handling
    if profile is None:

        profile = {
            "avg_login_hour": event["timestamp"].hour,
            "std_login_hour": 1.0,
            "last_login_ts": None,
            "last_5_ips": [],
            "ip_history": [],
            "country": event.get("country"),
            "city": event.get("city"),
            "device": event.get("device"),
            "os": event.get("os"),
            "browser": event.get("browser"),
            "failed_login_count": 0,
        }

    ts = event["timestamp"]

    hour = extract_hour(ts)

    features = {

        # Time behavior
        "is_night": is_night(hour),

        "is_weekend": is_weekend(ts),

        "day_of_week": day_of_week(ts),

        # KEEP ONLY Z-SCORE (remove raw login_hour)
        "login_hour_zscore": login_hour_zscore(
            hour,
            profile.get("avg_login_hour", hour),
            profile.get("std_login_hour", 1.0),
        ),

        # Session timing
        "time_since_last_login": time_since_last_login(
            ts,
            profile.get("last_login_ts"),
        ),

        # IP behavior
        "is_new_ip": is_new_ip(
            event.get("ip"),
            profile.get("last_5_ips", []),
        ),

        "ip_risk_score": ip_risk_score(
            event.get("ip"),
            profile.get("ip_history", []),
            event.get("country", "Unknown"),
        ),

        # Location behavior — 0 when country/city is unknown (private IP, no geodata)
        "is_new_country": mismatch(
            event.get("country"),
            profile.get("country"),
        ) if event.get("country") else 0,

        "is_new_city": mismatch(
            event.get("city"),
            profile.get("city"),
        ) if event.get("city") else 0,

        # Device / software behavior
        "is_new_device": mismatch(
            event.get("device"),
            profile.get("device"),
        ),

        "os_encoded": encode_os(
            event.get("os"),
        ),

        "os_is_new": mismatch(
            event.get("os"),
            profile.get("os"),
        ),

        "browser_encoded": encode_browser(
            event.get("browser"),
        ),

        "browser_is_new": mismatch(
            event.get("browser"),
            profile.get("browser"),
        ),

        # Attack indicators
        "failed_logins_last_5min": failed_logins_last_5min(
            event.get("user_id"),
            past_events,
            ts,
        ),

        # KEEP ONLY AUTH TYPE ENCODING
        # REMOVE mfa_used
        "auth_method_encoded": encode_auth(
            event.get("auth_method", ""),
        ),

        # Impossible travel detection
        "impossible_travel": impossible_travel(
            event.get("country"),
            ts,
            profile,
        ),
    }

    return features