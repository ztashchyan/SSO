import json
import psycopg2
from psycopg2.extras import RealDictCursor


def get_connection():
    return psycopg2.connect(
        host="localhost",
        database="SSO_database",
        user="postgres",
        password="1111"
    )


def get_user_profile(user_id):
    conn = get_connection()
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
            device_counts,
            os_counts,
            browser_counts,
            failed_login_count
        FROM user_profiles
        WHERE user_id = %s
    """, (user_id,))

    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if row is None:
        return None

    def parse_json_field(value):
        """
        BUG FIX: PostgreSQL JSON columns may come back as a Python dict/list already
        (if the column type is JSON/JSONB), or as a raw string (if stored as TEXT).
        This helper handles both cases safely.
        """
        if value is None:
            return None
        if isinstance(value, (dict, list)):
            return value
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return None

    return {
        "avg_login_hour": row[0],
        "std_login_hour": row[1],
        "last_login_ts": row[2],
        "last_5_ips": parse_json_field(row[3]) or [],
        "ip_history": parse_json_field(row[4]) or [],
        "country": row[5],
        "city": row[6],
        "device": row[7],
        "os": row[8],
        "browser": row[9],
        "country_change_count": row[10] or 0,
        "device_counts": parse_json_field(row[11]) or {},
        "os_counts": parse_json_field(row[12]) or {},
        "browser_counts": parse_json_field(row[13]) or {},
        "failed_login_count": row[14] or 0,
    }


def save_user_profile(user_id, profile):
    """
    BUG FIX: This function was completely missing from your original queries.py.
    Without it, profile updates computed in profile_update.py were thrown away
    and never written back to the database.

    Uses INSERT ... ON CONFLICT (upsert) so it works for both new and existing users.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO user_profiles (
            user_id,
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
            device_counts,
            os_counts,
            browser_counts,
            failed_login_count
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (user_id) DO UPDATE SET
            avg_login_hour      = EXCLUDED.avg_login_hour,
            std_login_hour      = EXCLUDED.std_login_hour,
            last_login_ts       = EXCLUDED.last_login_ts,
            last_5_ips          = EXCLUDED.last_5_ips,
            ip_history          = EXCLUDED.ip_history,
            country             = EXCLUDED.country,
            city                = EXCLUDED.city,
            device              = EXCLUDED.device,
            os                  = EXCLUDED.os,
            browser             = EXCLUDED.browser,
            country_change_count = EXCLUDED.country_change_count,
            device_counts       = EXCLUDED.device_counts,
            os_counts           = EXCLUDED.os_counts,
            browser_counts      = EXCLUDED.browser_counts,
            failed_login_count  = EXCLUDED.failed_login_count
    """, (
        user_id,
        profile.get("avg_login_hour"),
        profile.get("std_login_hour"),
        profile.get("last_login_ts"),
        json.dumps(profile.get("last_5_ips", [])),
        json.dumps(profile.get("ip_history", [])),
        profile.get("country"),
        profile.get("city"),
        profile.get("device"),
        profile.get("os"),
        profile.get("browser"),
        profile.get("country_change_count", 0),
        json.dumps(profile.get("device_counts", {})),
        json.dumps(profile.get("os_counts", {})),
        json.dumps(profile.get("browser_counts", {})),
        profile.get("failed_login_count", 0),
    ))

    conn.commit()
    cursor.close()
    conn.close()