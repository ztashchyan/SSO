"""
test_pipeline.py

Tests every part of your pipeline WITHOUT needing a database,
WITHOUT needing the trained model files, and WITHOUT FastAPI.

Run with:
    python test_pipeline.py

Each test prints PASS or FAIL with a clear reason.
At the end you get a summary of what works and what doesn't.
"""

import sys
import json
from datetime import datetime, timedelta

# ─────────────────────────────────────────────────────────────────────────────
# Test runner helpers
# ─────────────────────────────────────────────────────────────────────────────

passed = []
failed = []

def test(name, fn):
    try:
        fn()
        print(f"  PASS  {name}")
        passed.append(name)
    except AssertionError as e:
        print(f"  FAIL  {name}")
        print(f"        → {e}")
        failed.append(name)
    except Exception as e:
        print(f"  FAIL  {name}")
        print(f"        → CRASHED: {type(e).__name__}: {e}")
        failed.append(name)

def assert_eq(actual, expected, msg=""):
    assert actual == expected, f"{msg} | got {actual!r}, expected {expected!r}"

def assert_between(val, lo, hi, msg=""):
    assert lo <= val <= hi, f"{msg} | {val} not in [{lo}, {hi}]"

def assert_in(val, collection, msg=""):
    assert val in collection, f"{msg} | {val!r} not in {collection}"


# ─────────────────────────────────────────────────────────────────────────────
# 1. FEATURES.PY TESTS
# ─────────────────────────────────────────────────────────────────────────────
print("\n── features.py ─────────────────────────────────────────────────────────")

from features import (
    extract_hour, is_night, is_weekend, day_of_week,
    login_hour_zscore, time_since_last_login,
    is_new_ip, ip_risk_score, mismatch,
    encode_os, encode_browser, encode_auth,
    failed_logins_last_5min, impossible_travel,
    build_features, FEATURE_COLUMNS
)

def test_extract_hour():
    ts = datetime(2024, 6, 15, 14, 30)
    assert_eq(extract_hour(ts), 14, "extract_hour")

def test_is_night_true():
    assert_eq(is_night(3), 1, "3am should be night")

def test_is_night_false():
    assert_eq(is_night(10), 0, "10am should not be night")

def test_is_night_boundary():
    # 7am is NOT night (hour < 7 is night, so 7 itself is day)
    assert_eq(is_night(7), 0, "7am boundary")

def test_is_weekend_saturday():
    saturday = datetime(2024, 6, 15)  # This is a Saturday
    assert_eq(is_weekend(saturday), 1, "Saturday should be weekend")

def test_is_weekend_monday():
    monday = datetime(2024, 6, 17)
    assert_eq(is_weekend(monday), 0, "Monday should not be weekend")

def test_day_of_week():
    monday = datetime(2024, 6, 17)
    assert_eq(day_of_week(monday), 0, "Monday = 0")

def test_zscore_normal():
    result = login_hour_zscore(9, 9, 1)
    assert_eq(result, 0.0, "Same hour as avg = zscore 0")

def test_zscore_std_zero():
    # Should not crash, should return 0
    result = login_hour_zscore(9, 9, 0)
    assert_eq(result, 0.0, "std=0 should not crash")

def test_zscore_std_none():
    result = login_hour_zscore(9, 9, None)
    assert_eq(result, 0.0, "std=None should not crash")

def test_time_since_last_login_none():
    ts = datetime(2024, 6, 15, 10, 0)
    result = time_since_last_login(ts, None)
    assert_eq(result, 99999.0, "No history = 99999")

def test_time_since_last_login_60min():
    now = datetime(2024, 6, 15, 10, 0)
    last = datetime(2024, 6, 15, 9, 0)
    result = time_since_last_login(now, last)
    assert_eq(result, 60.0, "60 minutes difference")

def test_is_new_ip_true():
    assert_eq(is_new_ip("1.2.3.4", ["5.6.7.8", "9.10.11.12"]), 1, "New IP")

def test_is_new_ip_false():
    assert_eq(is_new_ip("1.2.3.4", ["1.2.3.4", "5.6.7.8"]), 0, "Known IP")

def test_ip_risk_score_no_ip():
    # No IP = max risk
    result = ip_risk_score(None, [], "Armenia")
    assert_eq(result, 1.0, "No IP = max risk")

def test_ip_risk_score_new_ip():
    result = ip_risk_score("1.2.3.4", [], "Armenia")
    assert_between(result, 0.8, 1.0, "New IP Armenia = high risk")

def test_ip_risk_score_known_ip():
    result = ip_risk_score("1.2.3.4", ["1.2.3.4", "1.2.3.4", "1.2.3.4"], "Armenia")
    assert result < 0.5, f"Frequently seen IP should be low risk, got {result}"

def test_ip_risk_capped_at_1():
    result = ip_risk_score("9.9.9.9", [], "Germany")
    assert result <= 1.0, f"Risk score must never exceed 1.0, got {result}"

def test_mismatch_different():
    assert_eq(mismatch("Armenia", "Germany"), 1, "Different = mismatch")

def test_mismatch_same():
    assert_eq(mismatch("Chrome", "Chrome"), 0, "Same = no mismatch")

def test_mismatch_none():
    # None vs None = same (no mismatch)
    assert_eq(mismatch(None, None), 0, "None vs None = 0")

def test_encode_os_known():
    assert_eq(encode_os("Windows"), 0)
    assert_eq(encode_os("Mac"), 1)
    assert_eq(encode_os("iOS"), 4)

def test_encode_os_unknown():
    assert_eq(encode_os("ChromeOS"), 99, "Unknown OS = 99")

def test_encode_browser_known():
    assert_eq(encode_browser("Chrome"), 0)
    assert_eq(encode_browser("Safari"), 1)

def test_encode_browser_unknown():
    assert_eq(encode_browser("Brave"), 99)

def test_encode_auth_known():
    assert_eq(encode_auth("password"), 0)
    assert_eq(encode_auth("mfa"), 2)
    assert_eq(encode_auth("MFA"), 2, "Case insensitive")

def test_encode_auth_none():
    assert_eq(encode_auth(None), 99)

def test_encode_auth_unknown():
    assert_eq(encode_auth("biometric"), 99)

def test_failed_logins_last_5min_none():
    result = failed_logins_last_5min("user1", [], datetime.now())
    assert_eq(result, 0, "No past events = 0 failures")

def test_failed_logins_last_5min_counts_correctly():
    now = datetime(2024, 6, 15, 10, 0)
    past = [
        {"user_id": "user1", "timestamp": now - timedelta(minutes=2), "login_success": False},
        {"user_id": "user1", "timestamp": now - timedelta(minutes=3), "login_success": False},
        {"user_id": "user1", "timestamp": now - timedelta(minutes=10), "login_success": False},  # outside window
        {"user_id": "user1", "timestamp": now - timedelta(minutes=1), "login_success": True},   # success, not counted
        {"user_id": "user2", "timestamp": now - timedelta(minutes=1), "login_success": False},  # different user
    ]
    result = failed_logins_last_5min("user1", past, now)
    assert_eq(result, 2, "Only 2 failures in window for user1")

def test_impossible_travel_no_profile():
    profile = {"country": None, "last_login_ts": None}
    result = impossible_travel("Germany", datetime.now(), profile)
    assert_eq(result, 0, "No profile history = no impossible travel")

def test_impossible_travel_same_country():
    profile = {
        "country": "Armenia",
        "last_login_ts": datetime.now() - timedelta(hours=1)
    }
    result = impossible_travel("Armenia", datetime.now(), profile)
    assert_eq(result, 0, "Same country = not impossible travel")

def test_impossible_travel_triggered():
    profile = {
        "country": "Armenia",
        "last_login_ts": datetime.now() - timedelta(hours=1)  # 1 hour ago
    }
    result = impossible_travel("Germany", datetime.now(), profile)
    assert_eq(result, 1, "Armenia→Germany in 1 hour = impossible travel")

def test_impossible_travel_ok_time():
    profile = {
        "country": "Armenia",
        "last_login_ts": datetime.now() - timedelta(hours=10)  # 10 hours ago, fine
    }
    result = impossible_travel("Germany", datetime.now(), profile)
    assert_eq(result, 0, "10 hours between countries = OK")

def test_build_features_returns_all_columns():
    event = {
        "user_id": "user1",
        "timestamp": datetime(2024, 6, 15, 10, 0),
        "ip": "1.2.3.4",
        "country": "Armenia",
        "city": "Yerevan",
        "device": "Desktop-PC",
        "os": "Windows",
        "browser": "Chrome",
        "login_success": True,
        "auth_method": "password",
    }
    features = build_features(event, None, [])
    for col in FEATURE_COLUMNS:
        assert col in features, f"Missing feature column: {col}"

def test_build_features_first_login_no_crash():
    # profile=None should not crash
    event = {
        "user_id": "user1",
        "timestamp": datetime(2024, 6, 15, 10, 0),
        "ip": "1.2.3.4",
        "country": "Armenia",
        "city": "Yerevan",
        "device": "Desktop-PC",
        "os": "Windows",
        "browser": "Chrome",
        "login_success": True,
        "auth_method": "password",
    }
    features = build_features(event, None, [])
    # First login: all mismatch features should be 0 (compared against itself)
    assert_eq(features["is_new_country"], 0, "First login: country matches itself")
    assert_eq(features["is_new_device"], 0, "First login: device matches itself")

def test_build_features_detects_new_country():
    event = {
        "user_id": "user1",
        "timestamp": datetime(2024, 6, 15, 10, 0),
        "ip": "185.1.2.3",
        "country": "Germany",
        "city": "Berlin",
        "device": "Desktop-PC",
        "os": "Windows",
        "browser": "Chrome",
        "login_success": True,
        "auth_method": "password",
    }
    profile = {
        "avg_login_hour": 10,
        "std_login_hour": 1,
        "last_login_ts": datetime(2024, 6, 14, 10, 0),
        "last_5_ips": ["10.0.0.1"],
        "ip_history": ["10.0.0.1"],
        "country": "Armenia",
        "city": "Yerevan",
        "device": "Desktop-PC",
        "os": "Windows",
        "browser": "Chrome",
    }
    features = build_features(event, profile, [])
    assert_eq(features["is_new_country"], 1, "Should detect new country")
    assert_eq(features["is_new_ip"], 1, "Should detect new IP")
    assert_eq(features["is_new_city"], 1, "Should detect new city")

def test_feature_vector_length():
    event = {
        "user_id": "user1",
        "timestamp": datetime(2024, 6, 15, 10, 0),
        "ip": "1.2.3.4",
        "country": "Armenia",
        "city": "Yerevan",
        "device": "Desktop-PC",
        "os": "Windows",
        "browser": "Chrome",
        "login_success": True,
        "auth_method": "password",
    }
    features = build_features(event, None, [])
    vector = [features[col] for col in FEATURE_COLUMNS]
    assert_eq(len(vector), len(FEATURE_COLUMNS), "Vector length matches FEATURE_COLUMNS")

test("extract_hour", test_extract_hour)
test("is_night: 3am = 1", test_is_night_true)
test("is_night: 10am = 0", test_is_night_false)
test("is_night: 7am boundary = 0", test_is_night_boundary)
test("is_weekend: Saturday = 1", test_is_weekend_saturday)
test("is_weekend: Monday = 0", test_is_weekend_monday)
test("day_of_week: Monday = 0", test_day_of_week)
test("zscore: same hour = 0", test_zscore_normal)
test("zscore: std=0 no crash", test_zscore_std_zero)
test("zscore: std=None no crash", test_zscore_std_none)
test("time_since: no history = 99999", test_time_since_last_login_none)
test("time_since: 60 min diff", test_time_since_last_login_60min)
test("is_new_ip: new IP = 1", test_is_new_ip_true)
test("is_new_ip: known IP = 0", test_is_new_ip_false)
test("ip_risk: no IP = 1.0", test_ip_risk_score_no_ip)
test("ip_risk: new IP high risk", test_ip_risk_score_new_ip)
test("ip_risk: frequent IP low risk", test_ip_risk_score_known_ip)
test("ip_risk: never exceeds 1.0", test_ip_risk_capped_at_1)
test("mismatch: different = 1", test_mismatch_different)
test("mismatch: same = 0", test_mismatch_same)
test("mismatch: None vs None = 0", test_mismatch_none)
test("encode_os: known values", test_encode_os_known)
test("encode_os: unknown = 99", test_encode_os_unknown)
test("encode_browser: known values", test_encode_browser_known)
test("encode_browser: unknown = 99", test_encode_browser_unknown)
test("encode_auth: known values", test_encode_auth_known)
test("encode_auth: None = 99", test_encode_auth_none)
test("encode_auth: unknown = 99", test_encode_auth_unknown)
test("failed_logins: empty past = 0", test_failed_logins_last_5min_none)
test("failed_logins: counts correctly", test_failed_logins_last_5min_counts_correctly)
test("impossible_travel: no profile = 0", test_impossible_travel_no_profile)
test("impossible_travel: same country = 0", test_impossible_travel_same_country)
test("impossible_travel: triggered in 1hr", test_impossible_travel_triggered)
test("impossible_travel: 10hrs apart = OK", test_impossible_travel_ok_time)
test("build_features: all columns present", test_build_features_returns_all_columns)
test("build_features: first login no crash", test_build_features_first_login_no_crash)
test("build_features: detects new country", test_build_features_detects_new_country)
test("build_features: vector correct length", test_feature_vector_length)


# ─────────────────────────────────────────────────────────────────────────────
# 2. PROFILE_UPDATE.PY TESTS
# ─────────────────────────────────────────────────────────────────────────────
print("\n── profile_update.py ───────────────────────────────────────────────────")

from profile_update import update_user_profile

BASE_EVENT = {
    "timestamp": datetime(2024, 6, 15, 10, 0),
    "ip": "1.2.3.4",
    "country": "Armenia",
    "city": "Yerevan",
    "device": "Desktop-PC",
    "os": "Windows",
    "browser": "Chrome",
    "login_success": True,
    "auth_method": "password",
}

def test_profile_created_from_none():
    profile = update_user_profile(None, BASE_EVENT)
    assert profile is not None, "Profile should be created"
    assert_eq(profile["country"], "Armenia")
    assert_eq(profile["os"], "Windows")
    assert_eq(profile["browser"], "Chrome")
    assert_eq(profile["avg_login_hour"], 10)
    assert_eq(profile["last_5_ips"], ["1.2.3.4"])

def test_avg_login_hour_updates():
    profile = update_user_profile(None, BASE_EVENT)
    # Second login at hour 14
    event2 = {**BASE_EVENT, "timestamp": datetime(2024, 6, 15, 14, 0)}
    profile = update_user_profile(profile, event2)
    # avg should move slightly toward 14 from 10
    assert profile["avg_login_hour"] > 10, "avg_login_hour should increase toward 14"
    assert profile["avg_login_hour"] < 14, "avg_login_hour should not jump to 14 immediately"

def test_ip_history_grows():
    profile = update_user_profile(None, BASE_EVENT)
    event2 = {**BASE_EVENT, "ip": "5.6.7.8"}
    profile = update_user_profile(profile, event2)
    assert "5.6.7.8" in profile["ip_history"]
    assert "1.2.3.4" in profile["ip_history"]

def test_last_5_ips_capped():
    profile = update_user_profile(None, BASE_EVENT)
    for i in range(10):
        event = {**BASE_EVENT, "ip": f"10.0.0.{i}"}
        profile = update_user_profile(profile, event)
    assert len(profile["last_5_ips"]) <= 5, "last_5_ips must never exceed 5"

def test_country_does_not_change_immediately():
    profile = update_user_profile(None, BASE_EVENT)
    event_germany = {**BASE_EVENT, "country": "Germany"}
    profile = update_user_profile(profile, event_germany)
    assert_eq(profile["country"], "Armenia", "Country should not change after 1 foreign login")

def test_country_changes_after_5_logins():
    profile = update_user_profile(None, BASE_EVENT)
    event_germany = {**BASE_EVENT, "country": "Germany"}
    for _ in range(5):
        profile = update_user_profile(profile, event_germany)
    assert_eq(profile["country"], "Germany", "Country should update after 5 foreign logins")

def test_browser_does_not_change_immediately():
    profile = update_user_profile(None, BASE_EVENT)
    event_firefox = {**BASE_EVENT, "browser": "Firefox"}
    profile = update_user_profile(profile, event_firefox)
    assert_eq(profile["browser"], "Chrome", "Browser should not change after 1 login")

def test_browser_changes_after_3_logins():
    profile = update_user_profile(None, BASE_EVENT)
    event_firefox = {**BASE_EVENT, "browser": "Firefox"}
    for _ in range(3):
        profile = update_user_profile(profile, event_firefox)
    assert_eq(profile["browser"], "Firefox", "Browser should update after 3 logins")

def test_failed_login_count_increments():
    profile = update_user_profile(None, BASE_EVENT)
    fail_event = {**BASE_EVENT, "login_success": False}
    profile = update_user_profile(profile, fail_event)
    profile = update_user_profile(profile, fail_event)
    assert_eq(profile["failed_login_count"], 2, "Failed count should be 2")

def test_failed_login_count_resets_on_success():
    profile = update_user_profile(None, BASE_EVENT)
    fail_event = {**BASE_EVENT, "login_success": False}
    profile = update_user_profile(profile, fail_event)
    profile = update_user_profile(profile, fail_event)
    # Now a successful login
    profile = update_user_profile(profile, BASE_EVENT)
    assert_eq(profile["failed_login_count"], 0, "Failed count should reset on success")

def test_std_never_zero():
    profile = update_user_profile(None, BASE_EVENT)
    # Log in at the same hour 20 times — std should never hit 0
    for _ in range(20):
        profile = update_user_profile(profile, BASE_EVENT)
    assert profile["std_login_hour"] >= 0.1, "std_login_hour must never go below 0.1"

test("profile created from None", test_profile_created_from_none)
test("avg_login_hour moves toward new hour", test_avg_login_hour_updates)
test("ip_history grows with new IPs", test_ip_history_grows)
test("last_5_ips capped at 5", test_last_5_ips_capped)
test("country stays after 1 foreign login", test_country_does_not_change_immediately)
test("country updates after 5 foreign logins", test_country_changes_after_5_logins)
test("browser stays after 1 change", test_browser_does_not_change_immediately)
test("browser updates after 3 logins", test_browser_changes_after_3_logins)
test("failed_login_count increments", test_failed_login_count_increments)
test("failed_login_count resets on success", test_failed_login_count_resets_on_success)
test("std_login_hour never below 0.1", test_std_never_zero)


# ─────────────────────────────────────────────────────────────────────────────
# 3. POLICY.PY TESTS
# ─────────────────────────────────────────────────────────────────────────────
print("\n── policy.py ───────────────────────────────────────────────────────────")

from app.policy import decide

NORMAL_FEATURES = {
    "login_hour": 10,
    "is_night": 0,
    "is_weekend": 0,
    "day_of_week": 0,
    "login_hour_zscore": 0.1,
    "time_since_last_login": 480,
    "is_new_ip": 0,
    "ip_risk_score": 0.1,
    "is_new_country": 0,
    "is_new_city": 0,
    "is_new_device": 0,
    "os_encoded": 0,
    "os_is_new": 0,
    "browser_encoded": 0,
    "browser_is_new": 0,
    "failed_logins_last_5min": 0,
    "mfa_used": 0,
    "auth_method_encoded": 0,
    "impossible_travel": 0,
}

def test_normal_login_allowed():
    result = decide(0.1, NORMAL_FEATURES, {})
    assert_eq(result["decision"], "allow", "Low risk score = allow")
    assert_eq(result["hard_rule_triggered"], False)

def test_high_score_triggers_block():
    result = decide(0.9, NORMAL_FEATURES, {})
    assert_eq(result["decision"], "block", "Score 0.9 = block")

def test_medium_score_triggers_mfa():
    result = decide(0.5, NORMAL_FEATURES, {})
    assert_eq(result["decision"], "mfa", "Score 0.5 = mfa")

def test_impossible_travel_blocks_regardless_of_score():
    features = {**NORMAL_FEATURES, "impossible_travel": 1}
    # Even with a low risk score, impossible travel should block
    result = decide(0.05, features, {})
    assert_eq(result["decision"], "block", "Impossible travel always blocks")
    assert_eq(result["hard_rule_triggered"], True, "Should be a hard rule")

def test_brute_force_blocks():
    features = {**NORMAL_FEATURES, "failed_logins_last_5min": 5}
    result = decide(0.05, features, {})
    assert_eq(result["decision"], "block", "5 failures = brute force block")
    assert_eq(result["hard_rule_triggered"], True)

def test_brute_force_threshold_is_5_not_4():
    features = {**NORMAL_FEATURES, "failed_logins_last_5min": 4}
    result = decide(0.05, features, {})
    # 4 failures is not enough to trigger the hard rule
    assert result["hard_rule_triggered"] == False, "4 failures should NOT trigger hard block"

def test_new_country_device_ip_triggers_mfa():
    features = {**NORMAL_FEATURES, "is_new_country": 1, "is_new_device": 1, "is_new_ip": 1}
    result = decide(0.05, features, {})
    assert_eq(result["decision"], "mfa", "New country+device+IP = MFA")
    assert_eq(result["hard_rule_triggered"], True)

def test_only_new_country_not_enough_for_hard_rule():
    # New country alone should NOT trigger the hard rule (needs all three)
    features = {**NORMAL_FEATURES, "is_new_country": 1}
    result = decide(0.05, features, {})
    assert result["hard_rule_triggered"] == False, "New country alone = no hard rule"

def test_night_login_unusual_hour_triggers_mfa():
    features = {**NORMAL_FEATURES, "is_night": 1, "login_hour_zscore": 4.0}
    result = decide(0.05, features, {"avg_login_hour": 10})
    assert_eq(result["decision"], "mfa", "Night + high zscore = MFA")
    assert_eq(result["hard_rule_triggered"], True)

def test_night_login_normal_zscore_does_not_hard_trigger():
    # Night but zscore is low (user sometimes logs in at night)
    features = {**NORMAL_FEATURES, "is_night": 1, "login_hour_zscore": 1.0}
    result = decide(0.05, features, {"avg_login_hour": 5})
    assert result["hard_rule_triggered"] == False, "Night with normal zscore = no hard rule"

def test_decision_dict_has_required_keys():
    result = decide(0.1, NORMAL_FEATURES, {})
    for key in ["decision", "reason", "risk_score", "hard_rule_triggered"]:
        assert key in result, f"Missing key in result: {key}"

def test_risk_score_in_result_is_rounded():
    result = decide(0.123456789, NORMAL_FEATURES, {})
    # Should be rounded to 4 decimal places
    assert result["risk_score"] == round(0.123456789, 4)

test("normal login = allow", test_normal_login_allowed)
test("score 0.9 = block", test_high_score_triggers_block)
test("score 0.5 = mfa", test_medium_score_triggers_mfa)
test("impossible travel = block (hard rule)", test_impossible_travel_blocks_regardless_of_score)
test("brute force 5 failures = block (hard rule)", test_brute_force_blocks)
test("brute force 4 failures = NOT hard block", test_brute_force_threshold_is_5_not_4)
test("new country+device+IP = mfa (hard rule)", test_new_country_device_ip_triggers_mfa)
test("new country alone = no hard rule", test_only_new_country_not_enough_for_hard_rule)
test("night + high zscore = mfa (hard rule)", test_night_login_unusual_hour_triggers_mfa)
test("night + normal zscore = no hard rule", test_night_login_normal_zscore_does_not_hard_trigger)
test("result dict has all required keys", test_decision_dict_has_required_keys)
test("risk_score rounded to 4dp", test_risk_score_in_result_is_rounded)


# ─────────────────────────────────────────────────────────────────────────────
# 4. FULL PIPELINE INTEGRATION TEST (no DB, no model files needed)
# ─────────────────────────────────────────────────────────────────────────────
print("\n── Full pipeline integration (no DB, no model) ─────────────────────────")

def make_event(user_id, hour, country, browser, os, ip, success=True, auth="password"):
    return {
        "user_id": user_id,
        "timestamp": datetime(2024, 6, 15, hour, 0),
        "ip": ip,
        "country": country,
        "city": "Yerevan" if country == "Armenia" else "Berlin",
        "device": "Desktop-PC",
        "os": os,
        "browser": browser,
        "login_success": success,
        "auth_method": auth,
    }

def test_pipeline_normal_user():
    """Simulate 10 normal logins for a user, check features stay normal."""
    profile = None
    for i in range(10):
        event = make_event("user1", 10, "Armenia", "Chrome", "Windows", "10.0.0.1")
        features = build_features(event, profile, [])
        profile = update_user_profile(profile, event)

    # After 10 normal logins, features should look normal
    assert_eq(features["is_new_country"], 0)
    assert_eq(features["is_new_device"], 0)
    assert features["login_hour_zscore"] < 1.0, "Consistent hour = low zscore"

def test_pipeline_attack_scenario():
    """
    Simulate a real attack: user always logs in from Armenia at 10am,
    then suddenly logs in from Germany at 3am.
    The features should clearly signal this as anomalous.
    """
    profile = None
    # 10 normal logins
    for i in range(10):
        event = make_event("user2", 10, "Armenia", "Chrome", "Windows", "10.0.0.1")
        past = []
        features = build_features(event, profile, past)
        profile = update_user_profile(profile, event)

    # Now the attack login
    attack_event = make_event("user2", 3, "Germany", "Firefox", "Linux", "185.99.1.1")
    attack_features = build_features(attack_event, profile, [])

    assert_eq(attack_features["is_night"], 1, "3am = night")
    assert_eq(attack_features["is_new_country"], 1, "Germany = new country")
    assert_eq(attack_features["is_new_ip"], 1, "New IP")
    assert attack_features["login_hour_zscore"] > 2.0, (
        f"3am after always logging in at 10am should have high zscore, "
        f"got {attack_features['login_hour_zscore']:.2f}"
    )

def test_pipeline_brute_force_scenario():
    """5 failed logins in a row should be detected by policy."""
    profile = None
    now = datetime(2024, 6, 15, 10, 0)
    past_events = []

    for i in range(5):
        fail_event = {
            "user_id": "user3",
            "timestamp": now - timedelta(minutes=4 - i),
            "ip": "10.0.0.1",
            "country": "Armenia",
            "city": "Yerevan",
            "device": "Desktop-PC",
            "os": "Windows",
            "browser": "Chrome",
            "login_success": False,
            "auth_method": "password",
        }
        past_events.append(fail_event)

    current_event = {**fail_event, "timestamp": now}
    features = build_features(current_event, profile, past_events)

    result = decide(0.1, features, profile)
    assert_eq(result["decision"], "block", "5 failures should trigger block")

def test_profile_update_after_pipeline():
    """Profile should accumulate IP history across logins."""
    profile = None
    ips = ["10.0.0.1", "10.0.0.2", "10.0.0.3"]
    for ip in ips:
        event = make_event("user4", 10, "Armenia", "Chrome", "Windows", ip)
        profile = update_user_profile(profile, event)

    for ip in ips:
        assert ip in profile["ip_history"], f"{ip} should be in ip_history"

test("pipeline: 10 normal logins stay normal", test_pipeline_normal_user)
test("pipeline: attack scenario features are anomalous", test_pipeline_attack_scenario)
test("pipeline: brute force detected by policy", test_pipeline_brute_force_scenario)
test("pipeline: IP history accumulates", test_profile_update_after_pipeline)


# ─────────────────────────────────────────────────────────────────────────────
# SUMMARY
# ─────────────────────────────────────────────────────────────────────────────
total = len(passed) + len(failed)
print(f"\n{'='*60}")
print(f"  {len(passed)}/{total} tests passed")
if failed:
    print(f"\n  Failed tests:")
    for name in failed:
        print(f"    ✗ {name}")
else:
    print(f"\n  All tests passed. Your pipeline logic is correct.")
print(f"{'='*60}\n")

sys.exit(0 if not failed else 1)