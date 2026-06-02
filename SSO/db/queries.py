"""
db/queries.py
"""

import json
import struct
import pyodbc
from datetime import datetime, timezone, timedelta


def _parse_datetimeoffset(raw):
    # pyodbc cannot natively deserialize SQL Server datetimeoffset (type -155).
    # Binary layout: year, month, day, hour, min, sec (2 bytes each signed),
    # fraction in nanoseconds (4 bytes unsigned), tz_hour + tz_min (2 bytes each signed).
    y, mo, d, h, mi, s = struct.unpack_from('<6h', raw, 0)
    frac                = struct.unpack_from('<I',  raw, 12)[0]
    tz_h, tz_m          = struct.unpack_from('<2h', raw, 16)
    dt = datetime(y, mo, d, h, mi, s, frac // 1000,
                  tzinfo=timezone(timedelta(hours=int(tz_h), minutes=int(tz_m))))
    return dt.astimezone(timezone.utc).replace(tzinfo=None)

SERVER   = "localhost\\SQLEXPRESS"
DATABASE = "SSO_database"
DRIVER   = "ODBC Driver 17 for SQL Server"


def get_connection():
    conn_str = (
        f"DRIVER={{{DRIVER}}};"
        f"SERVER={SERVER};"
        f"DATABASE={DATABASE};"
        f"Trusted_Connection=yes;"
        f"TrustServerCertificate=yes;"
    )
    conn = pyodbc.connect(conn_str)
    conn.add_output_converter(-155, _parse_datetimeoffset)
    return conn


def parse_json_field(value):
    """MSSQL stores JSON as NVARCHAR. This parses it back to Python dict/list."""
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return None



def get_user_profile(user_id):
    """Returns the user's behavioural profile. Returns None on first login."""
    conn   = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            avg_login_hour,
            std_login_hour,
            last_login_ts,
            last_5_ips,
            ip_history,
            country,
            city,
            device,
            os,
            browser,
            country_change_count,
            city_counts,
            device_counts,
            os_counts,
            browser_counts,
            failed_login_count
        FROM user_profiles
        WHERE user_id = ?
    """, (user_id,))

    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if row is None:
        return None

    return {
        "avg_login_hour":       row[0],
        "std_login_hour":       row[1],
        "last_login_ts":        row[2],
        "last_5_ips":           parse_json_field(row[3])  or [],
        "ip_history":           parse_json_field(row[4])  or [],
        "country":              row[5],
        "city":                 row[6],
        "device":               row[7],
        "os":                   row[8],
        "browser":              row[9],
        "country_change_count": row[10] or 0,
        "city_counts":          parse_json_field(row[11]) or {},
        "device_counts":        parse_json_field(row[12]) or {},
        "os_counts":            parse_json_field(row[13]) or {},
        "browser_counts":       parse_json_field(row[14]) or {},
        "failed_login_count":   row[15] or 0,
    }


def save_user_profile(user_id, profile):
    """
    Saves or updates a user profile.
    MERGE = MSSQL upsert: inserts if user is new, updates if user exists.
    """
    conn   = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        MERGE user_profiles AS target
        USING (SELECT ? AS user_id) AS source
        ON target.user_id = source.user_id

        WHEN MATCHED THEN UPDATE SET
            avg_login_hour       = ?,
            std_login_hour       = ?,
            last_login_ts        = ?,
            last_5_ips           = ?,
            ip_history           = ?,
            country              = ?,
            city                 = ?,
            device               = ?,
            os                   = ?,
            browser              = ?,
            country_change_count = ?,
            city_counts          = ?,
            device_counts        = ?,
            os_counts            = ?,
            browser_counts       = ?,
            failed_login_count   = ?,
            updated_at           = SYSDATETIMEOFFSET()

        WHEN NOT MATCHED THEN INSERT (
            user_id, avg_login_hour, std_login_hour, last_login_ts,
            last_5_ips, ip_history, country, city, device, os, browser,
            country_change_count, city_counts, device_counts, os_counts,
            browser_counts, failed_login_count
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        );
    """, (
        # WHEN MATCHED — 17 values
        user_id,
        profile.get("avg_login_hour"),
        profile.get("std_login_hour"),
        profile.get("last_login_ts"),
        json.dumps(profile.get("last_5_ips",   [])),
        json.dumps(profile.get("ip_history",   [])),
        profile.get("country"),
        profile.get("city"),
        profile.get("device"),
        profile.get("os"),
        profile.get("browser"),
        profile.get("country_change_count", 0),
        json.dumps(profile.get("city_counts",    {})),
        json.dumps(profile.get("device_counts",  {})),
        json.dumps(profile.get("os_counts",      {})),
        json.dumps(profile.get("browser_counts", {})),
        profile.get("failed_login_count", 0),

        # WHEN NOT MATCHED — 17 values
        user_id,
        profile.get("avg_login_hour"),
        profile.get("std_login_hour"),
        profile.get("last_login_ts"),
        json.dumps(profile.get("last_5_ips",   [])),
        json.dumps(profile.get("ip_history",   [])),
        profile.get("country"),
        profile.get("city"),
        profile.get("device"),
        profile.get("os"),
        profile.get("browser"),
        profile.get("country_change_count", 0),
        json.dumps(profile.get("city_counts",    {})),
        json.dumps(profile.get("device_counts",  {})),
        json.dumps(profile.get("os_counts",      {})),
        json.dumps(profile.get("browser_counts", {})),
        profile.get("failed_login_count", 0),
    ))

    conn.commit()
    cursor.close()
    conn.close()



def save_login_event(event):
    """Saves a raw login event. Returns the auto-generated row ID."""
    conn   = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO login_events (
            user_id, timestamp, ip_address, country, city,
            device_id, os, browser, login_success, auth_method
        )
        OUTPUT INSERTED.id
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        event.get("user_id"),
        event.get("timestamp", datetime.utcnow()),
        event.get("ip"),
        event.get("country"),
        event.get("city"),
        event.get("device"),
        event.get("os"),
        event.get("browser"),
        1 if event.get("login_success", True) else 0,
        event.get("auth_method"),
    ))

    login_id = cursor.fetchone()[0]
    conn.commit()
    cursor.close()
    conn.close()
    return login_id


def get_user_login_history(user_id, limit=50):
    """Returns the most recent N login events for a user."""
    conn   = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT TOP (?)
            user_id, timestamp, ip_address, country, city,
            device_id, os, browser, login_success, auth_method
        FROM login_events
        WHERE user_id = ?
        ORDER BY timestamp DESC
    """, (limit, user_id))

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    return [
        {
            "user_id":       r[0],
            "timestamp":     r[1],
            "ip":            r[2],
            "country":       r[3],
            "city":          r[4],
            "device":        r[5],
            "os":            r[6],
            "browser":       r[7],
            "login_success": bool(r[8]),
            "auth_method":   r[9],
        }
        for r in rows
    ]


def get_all_login_events():
    """Loads all login events for model retraining."""
    conn   = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            user_id, timestamp, ip_address, country, city,
            device_id, os, browser, login_success, auth_method
        FROM login_events
        ORDER BY timestamp ASC
    """)

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    return [
        {
            "user_id":       r[0],
            "timestamp":     r[1],
            "ip":            r[2],
            "country":       r[3],
            "city":          r[4],
            "device":        r[5],
            "os":            r[6],
            "browser":       r[7],
            "login_success": bool(r[8]),
            "auth_method":   r[9],
            "is_anomaly":    False,
        }
        for r in rows
    ]



def save_feature_vector(login_event_id, user_id, features):
    """
    Saves the 17 computed features linked to their login event.
    Note: login_hour and mfa_used were removed from features.py
    so those columns are not inserted here.
    """
    conn   = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO feature_vectors (
            login_event_id, user_id,
            is_night, is_weekend, day_of_week,
            login_hour_zscore, time_since_last_login,
            is_new_ip, ip_risk_score,
            is_new_country, is_new_city,
            is_new_device, os_encoded, os_is_new,
            browser_encoded, browser_is_new,
            failed_logins_last_5min,
            auth_method_encoded, impossible_travel
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        login_event_id,
        user_id,
        features.get("is_night"),
        features.get("is_weekend"),
        features.get("day_of_week"),
        features.get("login_hour_zscore"),
        features.get("time_since_last_login"),
        features.get("is_new_ip"),
        features.get("ip_risk_score"),
        features.get("is_new_country"),
        features.get("is_new_city"),
        features.get("is_new_device"),
        features.get("os_encoded"),
        features.get("os_is_new"),
        features.get("browser_encoded"),
        features.get("browser_is_new"),
        features.get("failed_logins_last_5min"),
        features.get("auth_method_encoded"),
        features.get("impossible_travel"),
    ))

    conn.commit()
    cursor.close()
    conn.close()



def save_risk_decision(login_event_id, user_id, risk_score,
                       decision, reason="", model_version="v1"):
    """Saves the final risk score and policy decision."""
    conn   = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO risk_decisions (
            login_event_id, user_id, risk_score,
            decision, reason, model_version
        ) VALUES (?, ?, ?, ?, ?, ?)
    """, (login_event_id, user_id, risk_score, decision, reason, model_version))

    conn.commit()
    cursor.close()
    conn.close()
