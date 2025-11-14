"""
tests/test_student_dao.py
Unit tests for src/db/student_dao.py

Verifies Create, Read, Update, Delete (CRUD) functionality
for the 'students' table using a shared in-memory SQLite database.
"""

import pytest
from src.db import student_dao, database


# ----------------------------------------------------------------------
# FIXTURE — Shared in-memory database setup
# ----------------------------------------------------------------------
@pytest.fixture(autouse=True)
def setup_in_memory_db(monkeypatch):
    """
    Automatically runs before each test.
    Uses shared in-memory SQLite DB for isolation and persistence across DAO calls.
    """
    # Redirect DB to shared in-memory
    monkeypatch.setattr(database, "DB_PATH", ":memory:")
    database._shared_test_conn = None

    # Initialize schema
    database.initialize_database()

    yield

    # Cleanup after test
    database._shared_test_conn = None


# ----------------------------------------------------------------------
# TESTS
# ----------------------------------------------------------------------
def test_add_student():
    """Insert and retrieve a student record."""
    student_dao.add_or_update_student(
        student_id="S001",
        name="John Doe",
        email="john@example.com",
        gpa=3.8,
        major="Computer Science",
        enrollment_year=2024,
    )

    student = student_dao.get_student("S001")
    assert student is not None
    assert student["name"] == "John Doe"
    assert student["email"] == "john@example.com"
    assert student["major"] == "Computer Science"
    assert abs(student["gpa"] - 3.8) < 1e-6


def test_update_student():
    """Update an existing student record."""
    student_dao.add_or_update_student(
        student_id="S002",
        name="Jane Doe",
        email="jane@example.com",
        gpa=3.5,
        major="Mathematics",
        enrollment_year=2023,
    )

    # Update same student
    student_dao.add_or_update_student(
        student_id="S002",
        name="Jane D.",
        email="jane_doe@example.com",
        gpa=3.9,
        major="Applied Math",
        enrollment_year=2023,
    )

    updated = student_dao.get_student("S002")
    assert updated is not None
    assert updated["name"] == "Jane D."
    assert updated["email"] == "jane_doe@example.com"
    assert updated["major"] == "Applied Math"
    assert abs(updated["gpa"] - 3.9) < 1e-6


def test_get_all_students():
    """Retrieve all student records."""
    student_dao.add_or_update_student(
        student_id="S003",
        name="Alice",
        email="alice@example.com",
        gpa=3.6,
        major="Physics",
        enrollment_year=2022,
    )
    student_dao.add_or_update_student(
        student_id="S004",
        name="Bob",
        email="bob@example.com",
        gpa=3.4,
        major="Engineering",
        enrollment_year=2021,
    )

    all_students = student_dao.get_all_students()
    assert isinstance(all_students, list)
    assert len(all_students) >= 2

    ids = [s["student_id"] for s in all_students]
    assert "S003" in ids
    assert "S004" in ids


def test_count_students():
    """Verify student count matches inserted records."""
    count = student_dao.count_students()
    assert isinstance(count, int)
    assert count >= 2


def test_delete_student():
    """Delete an existing student and confirm removal."""
    student_dao.add_or_update_student(
        "S005", "Charlie", "charlie@example.com", 3.7, "History", 2020
    )

    record = student_dao.get_student("S005")
    assert record is not None

    deleted = student_dao.delete_student("S005")
    assert deleted is True

    # Verify deletion
    assert student_dao.get_student("S005") is None


def test_delete_nonexistent_student():
    """Deleting a non-existent student should return False."""
    deleted = student_dao.delete_student("NOEXIST")
    assert deleted is False


def test_idempotent_add_student():
    """Reinserting the same student should update (upsert) not fail."""
    student_dao.add_or_update_student(
        "S006", "Eve", "eve@example.com", 3.9, "Economics", 2023
    )
    student_dao.add_or_update_student(
        "S006", "Eve", "eve@example.com", 3.9, "Economics", 2023
    )

    student = student_dao.get_student("S006")
    assert student is not None
    assert student["student_id"] == "S006"
    assert student["email"] == "eve@example.com"
