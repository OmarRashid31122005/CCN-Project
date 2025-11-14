"""
student_dao.py — Data Access Object (DAO) for students.

Handles all Create, Read, Update, and Delete (CRUD) operations
on the 'students' table in the SQLite database.
"""

from typing import List, Dict, Optional
from src.db.database import get_connection


# ---------------------------------------------------------------------
# Internal Helper
# ---------------------------------------------------------------------
def _get_cursor():
    """
    Internal helper to return a reusable (connection, cursor) pair
    without closing the shared in-memory database accidentally.
    """
    conn = get_connection()
    cur = conn.cursor()
    return conn, cur


# ---------------------------------------------------------------------
# CREATE or UPDATE
# ---------------------------------------------------------------------
def add_or_update_student(
    student_id: str,
    name: str,
    email: str,
    gpa: float,
    major: str,
    enrollment_year: int,
) -> dict:
    """
    Insert a new student or update an existing one by student_id.

    Returns:
        dict: Success or error info.
    """
    if not student_id or not name or not email:
        return {"success": False, "error": "Student ID, name, and email are required."}

    try:
        conn, cur = _get_cursor()

        # Ensure table exists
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

        cur.execute(
            """
            INSERT INTO students (student_id, name, email, gpa, major, enrollment_year)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id)
            DO UPDATE SET
                name=excluded.name,
                email=excluded.email,
                gpa=excluded.gpa,
                major=excluded.major,
                enrollment_year=excluded.enrollment_year;
            """,
            (student_id.strip(), name.strip(), email.strip(), gpa, major.strip(), enrollment_year),
        )

        conn.commit()
        return {"success": True, "message": "Student record saved successfully.", "student_id": student_id}

    except Exception as e:
        return {"success": False, "error": f"Database operation failed: {str(e)}"}


# ---------------------------------------------------------------------
# READ OPERATIONS
# ---------------------------------------------------------------------
def get_all_students() -> List[Dict]:
    """
    Retrieve all students from the database as a list of dictionaries.
    """
    conn, cur = _get_cursor()
    conn.row_factory = lambda cursor, row: {
        col[0]: row[idx] for idx, col in enumerate(cursor.description)
    }

    cur.execute("SELECT * FROM students ORDER BY created_at DESC;")
    rows = cur.fetchall()
    return rows or []


def get_student(student_id: str) -> Optional[Dict]:
    """
    Retrieve a single student record by student_id.
    Returns a dict or None if not found.
    """
    if not student_id:
        return None

    conn, cur = _get_cursor()
    conn.row_factory = lambda cursor, row: {
        col[0]: row[idx] for idx, col in enumerate(cursor.description)
    }

    cur.execute("SELECT * FROM students WHERE student_id = ?;", (student_id.strip(),))
    row = cur.fetchone()
    return row


def count_students() -> int:
    """
    Return the total number of students in the database.
    """
    conn, cur = _get_cursor()
    cur.execute("SELECT COUNT(*) FROM students;")
    result = cur.fetchone()
    return result[0] if result else 0


# ---------------------------------------------------------------------
# DELETE OPERATION
# ---------------------------------------------------------------------
def delete_student(student_id: str) -> bool:
    """
    Delete a student by ID.

    Returns:
        bool: True if deletion succeeded, False otherwise.
    """
    if not student_id:
        return False

    try:
        conn, cur = _get_cursor()
        cur.execute("DELETE FROM students WHERE student_id = ?;", (student_id.strip(),))
        conn.commit()
        return cur.rowcount > 0

    except Exception:
        return False


# ---------------------------------------------------------------------
# Helper: Initialize students table (if not exists)
# ---------------------------------------------------------------------
def ensure_students_table() -> None:
    """
    Ensure the students table exists (auto-create if missing).
    Useful during initial DB setup or test initialization.
    """
    conn, cur = _get_cursor()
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
    conn.commit()
