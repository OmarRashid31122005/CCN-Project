"""
database.py — manages the SQLite connection and schema setup.
This module ensures the database file exists and creates the necessary tables
on the first run, including demo users for authentication.
"""

import sqlite3
import hashlib
import os
from pathlib import Path
from typing import Optional, Union

# ---------------------------------------------------------------------------
# Database configuration
# ---------------------------------------------------------------------------
# Normally points to data/ums.db, but tests may override this to ":memory:"
DB_PATH: Union[str, Path] = Path(__file__).resolve().parent.parent.parent / "data" / "ums.db"

# Global shared connection for in-memory testing
_shared_test_conn: Optional[sqlite3.Connection] = None


# ---------------------------------------------------------------------------
# Connection management
# ---------------------------------------------------------------------------
def get_connection() -> sqlite3.Connection:
    """
    Opens a connection to the SQLite database.
    Handles both file-based and in-memory databases.

    For tests, if DB_PATH == ":memory:", uses a shared in-memory URI
    so all connections share the same temporary DB instance.
    """
    global _shared_test_conn

    # Shared in-memory DB (used for tests)
    if isinstance(DB_PATH, str) and DB_PATH == ":memory:":
        if _shared_test_conn is None:
            shared_uri = "file:shared_mem_db?mode=memory&cache=shared"
            _shared_test_conn = sqlite3.connect(shared_uri, uri=True, check_same_thread=False)
            _shared_test_conn.row_factory = sqlite3.Row
        return _shared_test_conn

    # File-based DB (production)
    if isinstance(DB_PATH, Path):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        db_target = str(DB_PATH)
    else:
        db_target = DB_PATH

    conn = sqlite3.connect(db_target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------
def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    """
    Securely hash a password with SHA-256 and a random salt.
    Returns (hashed_password, salt).
    """
    if salt is None:
        salt = os.urandom(16).hex()  # 32-char hex string
    hashed = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return hashed, salt


# ---------------------------------------------------------------------------
# Database initialization
# ---------------------------------------------------------------------------
def initialize_database() -> None:
    """
    Creates the database file and all necessary tables if they don't exist.
    Adds demo users for testing on first run.
    """
    print(f"[DB] Initializing database at: {DB_PATH}")

    conn = get_connection()
    cur = conn.cursor()

    # --- STUDENTS TABLE ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            student_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            gpa REAL DEFAULT 0.0,
            major TEXT DEFAULT 'Undeclared',
            enrollment_year INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # --- FACULTY TABLE ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS faculty (
            faculty_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            department TEXT DEFAULT 'Unknown',
            title TEXT DEFAULT 'Lecturer',
            hire_year INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # --- USERS TABLE ---
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT DEFAULT 'student',  -- e.g., admin, faculty, student
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # --- DEMO USERS ---
    cur.execute("SELECT COUNT(*) AS count FROM users;")
    count = cur.fetchone()["count"]
    if count == 0:
        print("[DB] No users found — creating demo users...")
        demo_users = [
            ("admin", "admin123", "admin"),
            ("faculty1", "teach123", "faculty"),
            ("student1", "learn123", "student"),
        ]
        for username, password, role in demo_users:
            hashed, salt = hash_password(password)
            cur.execute(
                """
                INSERT INTO users (username, password_hash, salt, role)
                VALUES (?, ?, ?, ?);
                """,
                (username, hashed, salt, role),
            )
        print("[DB] Demo users added successfully.")

    conn.commit()

    # ✅ Keep shared test DB alive
    if not (isinstance(DB_PATH, str) and DB_PATH == ":memory:"):
        conn.close()

    print("[DB] ✓ Database initialized successfully.")


# ---------------------------------------------------------------------------
# Authentication helper
# ---------------------------------------------------------------------------
def authenticate_user(username: str, password: str) -> Optional[dict]:
    """
    Verifies a username and password combination.

    Returns:
        dict with user data if authentication successful, None otherwise.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM users WHERE username = ?;", (username,))
    user = cur.fetchone()
    if not user:
        if not (isinstance(DB_PATH, str) and DB_PATH == ":memory:"):
            conn.close()
        return None

    stored_hash = user["password_hash"]
    stored_salt = user["salt"]
    new_hash, _ = hash_password(password, stored_salt)

    is_valid = new_hash == stored_hash

    if not (isinstance(DB_PATH, str) and DB_PATH == ":memory:"):
        conn.close()

    if not is_valid:
        return None

    return {
        "username": user["username"],
        "role": user["role"],
        "created_at": user["created_at"],
    }
