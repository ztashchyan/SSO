"""
The purpose of this file is to maintain and continuously update a behavioral
profile of a user based on login activity. It kind of creates a digital fingerprint
of how a user behaves when logging in, and keeps refining it over time.

This is learning what is normal for a user.
Updates the user's behavior profile after a login event. Must be called
after features are built, not before
"""


def update_user_profile(profile, event):

#If the user still has no profile
    if profile is None:
        return {
            "avg_login_hour": event["timestamp"].hour,
            "std_login_hour": 1.0,
            "last_login_ts": event["timestamp"],
            "last_5_ips": [event["ip"]] if event.get("ip") else [],
            "ip_history": [event["ip"]] if event.get("ip") else [],
            "country": event.get("country"),
            "city": event.get("city"),
            "device": event.get("device"),
            "os": event.get("os"),
            "browser": event.get("browser"),
            "country_change_count": 0,
            "device_counts": {},
            "os_counts": {},
            "browser_counts": {},
            "failed_login_count": 0,
        }

    # Update average login hour
    # Average login hour, calculated using an exponential moving average
    alpha = 0.1 # learning rate
    current_hour = event["timestamp"].hour # extracts the hour of the current login
    old_avg = profile.get("avg_login_hour", current_hour)
    new_avg = old_avg + alpha * (current_hour - old_avg)
    profile["avg_login_hour"] = new_avg

    # Update standard deviation keeps track of how consistent login times are
    old_std = profile.get("std_login_hour", 1.0)
    new_std = old_std + alpha * (abs(current_hour - new_avg) - old_std)
    profile["std_login_hour"] = max(new_std, 0.1)  # Never let std drop to 0

    profile["last_login_ts"] = event["timestamp"]

    # Update IP history
    ip = event.get("ip")
    if ip:
        profile.setdefault("ip_history", []).append(ip)
        profile["ip_history"] = profile["ip_history"][-100:]  # Keep last 100

        profile.setdefault("last_5_ips", []).append(ip)
        profile["last_5_ips"] = profile["last_5_ips"][-5:]    # Keep last 5

    # Update country: adaptive: accepts new country after 5 logins
    new_country = event.get("country")
    if new_country and new_country != profile.get("country"):
        profile["country_change_count"] = profile.get("country_change_count", 0) + 1
        if profile["country_change_count"] >= 5:
            profile["country"] = new_country
            profile["country_change_count"] = 0
    else:
        profile["country_change_count"] = 0

    # Update city
    # Now uses a count of 3 to accept a new city as "normal", consistent
    # with the OS and browser logic below.
    new_city = event.get("city")
    if new_city and new_city != profile.get("city"):
        profile.setdefault("city_counts", {})
        profile["city_counts"][new_city] = profile["city_counts"].get(new_city, 0) + 1
        if profile["city_counts"][new_city] >= 3:
            profile["city"] = new_city
    # If city is the same, nothing needs to be changed

    # Update device (accepts new device after 5 logins)
    device = event.get("device")
    if device:
        profile.setdefault("device_counts", {})
        profile["device_counts"][device] = profile["device_counts"].get(device, 0) + 1
        if profile["device_counts"][device] >= 5:
            profile["device"] = device

    # Update OS after 3 logins
    os_name = event.get("os")
    if os_name:
        profile.setdefault("os_counts", {})
        profile["os_counts"][os_name] = profile["os_counts"].get(os_name, 0) + 1
        if profile["os_counts"][os_name] >= 3:
            profile["os"] = os_name

    # Update browser after 3 logins from a different browser
    browser = event.get("browser")
    if browser: #only proceed if the browser value exists and is not None
        profile.setdefault("browser_counts", {})
        profile["browser_counts"][browser] = profile["browser_counts"].get(browser, 0) + 1
        #Increments how many times this browser has been used

        if profile["browser_counts"][browser] >= 3:
            profile["browser"] = browser #it becomes the user's normal browser

    # Update failed login counter
    if event.get("login_success"):
        profile["failed_login_count"] = 0
    else:
        profile["failed_login_count"] = profile.get("failed_login_count", 0) + 1

    return profile
