"""
faculty_dao.py
Data Access Object (DAO) for faculty records.

Handles all Create / Read / Update / Delete operations on the 'faculty' table.
This module interacts with SQLite via src/db/database.get_connection().
"""

from typing import Optional
from src.db.database import get_connection


# ----------------------------------------------------------------------
# Internal helper: Get a reusable connection + cursor
# ----------------------------------------------------------------------
def _get_cursor():
    """Return a (conn, cursor) pair without closing shared in-memory DB."""
    conn = get_connection()
    cur = conn.cursor()
    return conn, cur


# ----------------------------------------------------------------------
# CREATE or UPDATE faculty
# ----------------------------------------------------------------------
def add_or_update_faculty(
    faculty_id: str,
    name: str,
    email: str,
    department: str = "Unknown",
    title: str = "Lecturer",
    hire_year: Optional[int] = None,
) -> dict:
    """
    Insert or update a faculty record.
    If the faculty_id already exists, the record is updated instead.

    Returns:
        dict: A result object with success status and message.
    """
    if not faculty_id or not name or not email:
        return {"success": False, "error": "Faculty ID, name, and email are required."}

    try:
        conn, cur = _get_cursor()

        # Ensure table exists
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

        # Check if faculty exists
        cur.execute("SELECT faculty_id FROM faculty WHERE faculty_id = ?", (faculty_id,))
        existing = cur.fetchone()

        if existing:
            cur.execute(
                """
                UPDATE faculty
                SET name = ?, email = ?, department = ?, title = ?, hire_year = ?
                WHERE faculty_id = ?;
                """,
                (
                    name.strip(),
                    email.strip(),
                    department.strip(),
                    title.strip(),
                    hire_year,
                    faculty_id.strip(),
                ),
            )
            message = "Faculty record updated successfully."
        else:
            cur.execute(
                """
                INSERT INTO faculty (faculty_id, name, email, department, title, hire_year)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    faculty_id.strip(),
                    name.strip(),
                    email.strip(),
                    department.strip(),
                    title.strip(),
                    hire_year,
                ),
            )
            message = "Faculty record created successfully."

        conn.commit()
        return {"success": True, "message": message, "faculty_id": faculty_id}

    except Exception as e:
        return {"success": False, "error": f"Database operation failed: {str(e)}"}


# ----------------------------------------------------------------------
# READ all faculty
# ----------------------------------------------------------------------
def get_all_faculty() -> list[dict]:
    """
    Retrieve all faculty records.

    Returns:
        list[dict]: A list of faculty records as dictionaries.
    """
    conn, cur = _get_cursor()
    conn.row_factory = lambda cursor, row: {
        col[0]: row[idx] for idx, col in enumerate(cursor.description)
    }

    cur.execute(
        """
        SELECT faculty_id, name, email, department, title, hire_year, created_at
        FROM faculty
        ORDER BY name ASC;
        """
    )

    rows = cur.fetchall()
    return rows or []


# ----------------------------------------------------------------------
# READ single faculty by ID
# ----------------------------------------------------------------------
def get_faculty(faculty_id: str) -> Optional[dict]:
    """
    Retrieve a specific faculty record by faculty_id.

    Returns:
        dict | None: Faculty record if found, else None.
    """
    if not faculty_id:
        return None

    conn, cur = _get_cursor()
    conn.row_factory = lambda cursor, row: {
        col[0]: row[idx] for idx, col in enumerate(cursor.description)
    }

    cur.execute(
        """
        SELECT faculty_id, name, email, department, title, hire_year, created_at
        FROM faculty
        WHERE faculty_id = ?;
        """,
        (faculty_id.strip(),),
    )

    return cur.fetchone()


# ----------------------------------------------------------------------
# DELETE faculty
# ----------------------------------------------------------------------
def delete_faculty(faculty_id: str):
    """
    Delete a faculty record by ID.

    Returns:
        bool: True if deletion succeeded, False otherwise.
    """
    if not faculty_id:
        return False

    try:
        conn, cur = _get_cursor()
        cur.execute("DELETE FROM faculty WHERE faculty_id = ?;", (faculty_id.strip(),))
        conn.commit()
        return cur.rowcount > 0

    except Exception:
        return False


# ----------------------------------------------------------------------
# Helper: Check existence
# ----------------------------------------------------------------------
def faculty_exists(faculty_id: str) -> bool:
    """Return True if a faculty with this ID exists."""
    if not faculty_id:
        return False

    conn, cur = _get_cursor()
    cur.execute("SELECT 1 FROM faculty WHERE faculty_id = ?;", (faculty_id.strip(),))
    return cur.fetchone() is not None


# ----------------------------------------------------------------------
# Helper: Count total faculty
# ----------------------------------------------------------------------
def count_faculty() -> int:
    """Return total number of faculty records."""
    conn, cur = _get_cursor()
    cur.execute("SELECT COUNT(*) FROM faculty;")
    (count,) = cur.fetchone()
    return count


# ----------------------------------------------------------------------
# Helper: Initialize faculty table (if not exists)
# ----------------------------------------------------------------------
def ensure_faculty_table() -> None:
    """
    Ensure the faculty table exists (auto-create if missing).
    Used during DB setup or test initialization.
    """
    conn, cur = _get_cursor()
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
    conn.commit()
