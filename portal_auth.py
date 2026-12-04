"""Authentication, session management, and portal usage metrics."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

import streamlit as st


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "portal.db"
DB_PATH = Path(os.environ.get("PORTAL_DB_PATH", str(DEFAULT_DB_PATH))).expanduser().resolve()

PASSWORD_ITERATIONS = 310_000
ACTIVE_SESSION_WINDOW_MINUTES = 3
SESSION_TIMEOUT_HOURS = 12

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def now():
    """Return the current UTC timestamp in a sortable ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect():
    """Open a configured SQLite connection."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


def init_db():
    """Create portal tables and indexes."""
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS visits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                visited_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_last_seen
                ON sessions(last_seen);
            CREATE INDEX IF NOT EXISTS idx_visits_user_id
                ON visits(user_id);
            CREATE INDEX IF NOT EXISTS idx_visits_visited_at
                ON visits(visited_at);
            """
        )


def hash_password(password, salt):
    """Hash a password with PBKDF2-HMAC-SHA256 and its per-user salt."""
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        PASSWORD_ITERATIONS,
    ).hex()


def register_user(username, email, password):
    """Validate and create a new portal account."""
    username = (username or "").strip()
    email = (email or "").strip().lower()

    if not USERNAME_PATTERN.fullmatch(username):
        return False, "Username must be 3–32 characters and use only letters, numbers, dots, underscores or hyphens."
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        return False, "Enter a valid email address."
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        return False, "Password must contain between 8 and 128 characters."

    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    try:
        with connect() as conn:
            # Serialize the duplicate check and insert so concurrent signups
            # cannot create usernames that differ only by letter case.
            conn.execute("BEGIN IMMEDIATE")
            duplicate = conn.execute(
                """
                SELECT 1 FROM users
                WHERE username = ? COLLATE NOCASE OR email = ?
                LIMIT 1
                """,
                (username, email),
            ).fetchone()
            if duplicate:
                return False, "That username or email is already registered."

            conn.execute(
                """
                INSERT INTO users
                    (username, email, password_hash, salt, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username, email, password_hash, salt, now()),
            )
        return True, "Account created successfully. You can now log in."
    except sqlite3.IntegrityError:
        return False, "That username or email is already registered."


def authenticate_user(username, password):
    """Return the account identity when credentials are valid."""
    with connect() as conn:
        user = conn.execute(
            "SELECT id, username, password_hash, salt FROM users "
            "WHERE username = ? COLLATE NOCASE",
            ((username or "").strip(),),
        ).fetchone()

    if not user or not isinstance(password, str):
        return None

    calculated_hash = hash_password(password, user["salt"])
    if not hmac.compare_digest(calculated_hash, user["password_hash"]):
        return None

    return {"id": user["id"], "username": user["username"]}


def start_session(user_id):
    """Create a login session and record one portal visit."""
    session_id = str(uuid.uuid4())
    timestamp = now()
    stale_before = (
        datetime.now(timezone.utc) - timedelta(hours=SESSION_TIMEOUT_HOURS)
    ).isoformat(timespec="seconds")

    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE created_at < ?", (stale_before,))
        conn.execute(
            """
            INSERT INTO sessions (session_id, user_id, created_at, last_seen)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, user_id, timestamp, timestamp),
        )
        conn.execute(
            "INSERT INTO visits (session_id, user_id, visited_at) VALUES (?, ?, ?)",
            (session_id, user_id, timestamp),
        )

    return session_id


def touch_session(session_id):
    """Refresh a session heartbeat; return whether the session still exists."""
    if not session_id:
        return False

    valid_after = (
        datetime.now(timezone.utc) - timedelta(hours=SESSION_TIMEOUT_HOURS)
    ).isoformat(timespec="seconds")
    with connect() as conn:
        cursor = conn.execute(
            """
            UPDATE sessions SET last_seen = ?
            WHERE session_id = ? AND created_at >= ?
            """,
            (now(), session_id, valid_after),
        )
        if cursor.rowcount == 0:
            conn.execute(
                "DELETE FROM sessions WHERE session_id = ? AND created_at < ?",
                (session_id, valid_after),
            )
    return cursor.rowcount == 1


def end_session(session_id):
    """Delete an active session without deleting its visit history."""
    if session_id:
        with connect() as conn:
            conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))


def is_authenticated():
    """Validate the session against SQLite instead of trusting UI state alone."""
    user_id = st.session_state.get("user_id")
    session_id = st.session_state.get("session_id")

    if not user_id or not session_id:
        return False

    timestamp = now()
    valid_after = (
        datetime.now(timezone.utc) - timedelta(hours=SESSION_TIMEOUT_HOURS)
    ).isoformat(timespec="seconds")

    with connect() as conn:
        cursor = conn.execute(
            """
            UPDATE sessions
            SET last_seen = ?
            WHERE session_id = ? AND user_id = ? AND created_at >= ?
            """,
            (timestamp, session_id, user_id, valid_after),
        )
        authenticated = cursor.rowcount == 1

    if not authenticated:
        end_session(session_id)
        for key in ("user_id", "username", "session_id"):
            st.session_state.pop(key, None)

    return authenticated


def require_login():
    """Stop access to a protected page when the session is invalid."""
    if not is_authenticated():
        st.warning("Your session is missing or has expired. Please log in through the portal.")
        st.stop()


def logout():
    """End the current session and clear its Streamlit state."""
    end_session(st.session_state.get("session_id"))
    for key in ("user_id", "username", "session_id"):
        st.session_state.pop(key, None)


def get_stats():
    """
    Return aggregate portal usage metrics.

    A visit is recorded once per successful login. Unique visitors are distinct
    registered accounts that have logged in, not verified real-world people.
    """
    current = datetime.now(timezone.utc)
    active_cutoff = (
        current - timedelta(minutes=ACTIVE_SESSION_WINDOW_MINUTES)
    ).isoformat(timespec="seconds")
    today_cutoff = current.replace(
        hour=0, minute=0, second=0, microsecond=0
    ).isoformat(timespec="seconds")
    week_cutoff = (current - timedelta(days=7)).isoformat(timespec="seconds")

    with connect() as conn:
        registered_users = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]
        unique_visitors = conn.execute(
            "SELECT COUNT(DISTINCT user_id) FROM visits"
        ).fetchone()[0]
        portal_visits = conn.execute(
            "SELECT COUNT(*) FROM visits"
        ).fetchone()[0]
        session_lifetime_cutoff = (
            current - timedelta(hours=SESSION_TIMEOUT_HOURS)
        ).isoformat(timespec="seconds")
        active_sessions = conn.execute(
            """
            SELECT COUNT(*) FROM sessions
            WHERE last_seen >= ? AND created_at >= ?
            """,
            (active_cutoff, session_lifetime_cutoff),
        ).fetchone()[0]
        visits_today = conn.execute(
            "SELECT COUNT(*) FROM visits WHERE visited_at >= ?",
            (today_cutoff,),
        ).fetchone()[0]
        visits_last_7_days = conn.execute(
            "SELECT COUNT(*) FROM visits WHERE visited_at >= ?",
            (week_cutoff,),
        ).fetchone()[0]

    return {
        "registered_users": registered_users,
        "unique_visitors": unique_visitors,
        "portal_visits": portal_visits,
        "active_sessions": active_sessions,
        "visits_today": visits_today,
        "visits_last_7_days": visits_last_7_days,
    }
