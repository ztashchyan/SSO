

BLOCK_THRESHOLD = 0.50


def decide(risk_score: float, features: dict, user_profile: dict | None) -> dict:
    """
    Returns:
    {
        "decision": "allow" | "block",
        "reason": str,
        "risk_score": float,
        "hard_rule_triggered": bool
    }
    """


    if features.get("impossible_travel") == 1:
        return _decision("block", risk_score, "Impossible travel detected", hard=True)

    if features.get("failed_logins_last_5min", 0) >= 5:
        return _decision("block", risk_score, "Brute force: 5+ failures in 5 min", hard=True)

    if (features.get("is_new_country") == 1
            and features.get("is_new_device") == 1
            and features.get("is_new_ip") == 1):
        return _decision("block", risk_score, "New country + device + IP simultaneously", hard=True)

    if (features.get("is_night") == 1
            and user_profile is not None
            and features.get("login_hour_zscore", 0) > 3.0):
        return _decision("block", risk_score, "Highly unusual login hour", hard=True)

    if risk_score >= BLOCK_THRESHOLD:
        return _decision("block", risk_score, f"Risk score {risk_score:.2f} exceeds threshold")

    return _decision("allow", risk_score, "Normal behaviour")


def _decision(action: str, risk_score: float, reason: str, hard: bool = False) -> dict:
    return {
        "decision":            action,
        "reason":              reason,
        "risk_score":          round(risk_score, 4),
        "hard_rule_triggered": hard,
    }