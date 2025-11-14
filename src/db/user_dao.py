"""
user_dao.py — Data Access Object for user authentication and management.

Provides:
- authenticate_user() — login verification
- create_user() — secure user creation
- list_users(), list_admins() — view users
- delete_user(), update_user_password() — account management
- role-based access control for admin actions

Works with SQLite via shared connection from database.get_connection().
"""

from __future__ import annotations
import sqlite3
from typing import Optional, List, Dict
from src.db.database import get_connection, hash_password


# ----------------------------------------------------------------------
# Internal utility
# ----------------------------------------------------------------------
def _get_cursor() -> tuple[sqlite3.Connection, sqlite3.Cursor]:
    """Helper to get connection + cursor safely."""
    conn = get_connection()
    cur = conn.cursor()
    return conn, cur


def _is_admin(username: Optional[str]) -> bool:
    """Return True if given username exists and has admin role."""
    if not username:
        return False
    conn, cur = _get_cursor()
    cur.execute("SELECT role FROM users WHERE username = ?;", (username.strip(),))
    row = cur.fetchone()
    return row is not None and row["role"].lower() == "admin"


# ----------------------------------------------------------------------
# AUTHENTICATION
# ----------------------------------------------------------------------
def authenticate_user(username: str, password: str) -> Optional[Dict]:
    """Verify username and password combination."""
    if not username or not password:
        return None

    conn, cur = _get_cursor()
    cur.execute("SELECT * FROM users WHERE username = ?;", (username.strip(),))
    user = cur.fetchone()
    if not user:
        return None

    stored_hash = user["password_hash"]
    stored_salt = user["salt"]
    new_hash, _ = hash_password(password, stored_salt)
    if new_hash != stored_hash:
        return None

    return {
        "username": user["username"],
        "role": user["role"],
        "created_at": user["created_at"],
    }


# ----------------------------------------------------------------------
# USER CREATION
# ----------------------------------------------------------------------
def create_user(username: str, password: str, role: str = "student") -> bool:
    """Create a new user with hashed password and salt."""
    if not username or not password:
        print("[USER_DAO] ✗ Missing username or password.")
        return False

    try:
        conn, cur = _get_cursor()
        cur.execute("SELECT username FROM users WHERE username = ?;", (username.strip(),))
        if cur.fetchone():
            print(f"[USER_DAO] ✗ Username '{username}' already exists.")
            return False

        hashed, salt = hash_password(password)
        cur.execute(
            """
            INSERT INTO users (username, password_hash, salt, role)
            VALUES (?, ?, ?, ?);
            """,
            (username.strip(), hashed, salt, role.strip()),
        )
        conn.commit()
        print(f"[USER_DAO] ✓ User '{username}' created with role '{role}'.")
        return True

    except sqlite3.Error as e:
        print(f"[USER_DAO] Database error while creating user: {e}")
        return False


# ----------------------------------------------------------------------
# USER RETRIEVAL
# ----------------------------------------------------------------------
def list_users(acting_user: Optional[str] = None) -> List[Dict]:
    """
    Retrieve users.

    - Admins: see all users
    - Non-admins: see only themselves
    """
    conn, cur = _get_cursor()

    if _is_admin(acting_user):
        cur.execute("SELECT username, role, created_at FROM users ORDER BY created_at DESC;")
    else:
        cur.execute(
            "SELECT username, role, created_at FROM users WHERE username = ?;",
            (acting_user or "",),
        )

    return [dict(row) for row in cur.fetchall()]


def list_admins() -> List[Dict]:
    """Retrieve all admin users."""
    conn, cur = _get_cursor()
    cur.execute(
        "SELECT username, role, created_at FROM users WHERE role = 'admin' ORDER BY created_at DESC;"
    )
    return [dict(row) for row in cur.fetchall()]


def get_user(username: str) -> Optional[Dict]:
    """Retrieve a single user by username."""
    if not username:
        return None
    conn, cur = _get_cursor()
    cur.execute(
        "SELECT username, role, created_at FROM users WHERE username = ?;",
        (username.strip(),),
    )
    row = cur.fetchone()
    return dict(row) if row else None


# ----------------------------------------------------------------------
# UPDATE PASSWORD
# ----------------------------------------------------------------------
def update_user_password(username: str, new_password: str) -> bool:
    """Update a user's password securely."""
    if not username or not new_password:
        print("[USER_DAO] ✗ Missing username or password.")
        return False

    try:
        conn, cur = _get_cursor()
        hashed, salt = hash_password(new_password)
        cur.execute(
            """
            UPDATE users
            SET password_hash = ?, salt = ?
            WHERE username = ?;
            """,
            (hashed, salt, username.strip()),
        )
        conn.commit()
        updated = cur.rowcount > 0

        if updated:
            print(f"[USER_DAO] ✓ Password updated for '{username}'.")
        else:
            print(f"[USER_DAO] ✗ User '{username}' not found.")
        return updated

    except sqlite3.Error as e:
        print(f"[USER_DAO] Database error while updating password: {e}")
        return False


# ----------------------------------------------------------------------
# DELETE USER
# ----------------------------------------------------------------------
def delete_user(username: str, acting_user: Optional[str] = None) -> bool:
    """
    Delete a user by username.

    Only admins can delete other users.
    Returns True if deleted successfully, False otherwise.
    """
    if not username:
        print("[USER_DAO] ✗ Username required for deletion.")
        return False

    # Role check
    if not _is_admin(acting_user):
        print(f"[USER_DAO] ✗ Access denied. '{acting_user}' is not an admin.")
        return False

    conn, cur = _get_cursor()
    cur.execute("DELETE FROM users WHERE username = ?;", (username.strip(),))
    conn.commit()
    deleted = cur.rowcount > 0

    if deleted:
        print(f"[USER_DAO] ✓ User '{username}' deleted by '{acting_user}'.")
    else:
        print(f"[USER_DAO] ✗ User '{username}' not found.")
    return deleted


# ----------------------------------------------------------------------
# HELPER
# ----------------------------------------------------------------------
def ensure_user_table() -> None:
    """Ensure the users table exists."""
    conn, cur = _get_cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT DEFAULT 'student',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.commit()
