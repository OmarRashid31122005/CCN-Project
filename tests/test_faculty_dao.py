"""
tests/test_faculty_dao.py
Unit tests for src/db/faculty_dao.py

Verifies CRUD (Create, Read, Update, Delete) functionality
for the 'faculty' table using an in-memory SQLite database.
"""

import pytest
from src.db import faculty_dao, database


# ----------------------------------------------------------------------
# TEST SETUP: Use shared in-memory database
# ----------------------------------------------------------------------
@pytest.fixture(autouse=True)
def setup_in_memory_db(monkeypatch):
    """
    Automatically runs before each test.
    Uses shared in-memory SQLite DB for consistent isolation.
    """
    # Redirect DB to in-memory
    monkeypatch.setattr(database, "DB_PATH", ":memory:")
    database._shared_test_conn = None

    # Initialize schema and create faculty table
    database.initialize_database()
    faculty_dao.ensure_faculty_table()

    yield

    # Cleanup shared connection
    database._shared_test_conn = None


# ----------------------------------------------------------------------
# TESTS
# ----------------------------------------------------------------------
def test_add_and_get_faculty():
    """Insert and retrieve a faculty record."""
    faculty_dao.add_or_update_faculty(
        faculty_id="F001",
        name="Dr. Smith",
        email="smith@uni.edu",
        department="Physics",
        title="Professor",
        hire_year=2015,
    )

    record = faculty_dao.get_faculty("F001")
    assert record is not None
    assert record["name"] == "Dr. Smith"
    assert record["department"] == "Physics"
    assert record["hire_year"] == 2015


def test_update_faculty():
    """Update an existing faculty record."""
    faculty_dao.add_or_update_faculty(
        "F002", "Dr. Jones", "jones@uni.edu", "Chemistry", "Lecturer", 2017
    )

    # Update fields
    faculty_dao.add_or_update_faculty(
        "F002", "Dr. Jones", "jones@uni.edu", "Biochemistry", "Professor", 2019
    )

    result = faculty_dao.get_faculty("F002")
    assert result is not None
    assert result["department"] == "Biochemistry"
    assert result["title"] == "Professor"
    assert result["hire_year"] == 2019


def test_get_all_faculty():
    """Retrieve all faculty members."""
    faculty_dao.add_or_update_faculty("F003", "Dr. Adams", "adams@uni.edu", "Math", "Lecturer", 2018)
    faculty_dao.add_or_update_faculty("F004", "Dr. Baker", "baker@uni.edu", "History", "Professor", 2020)

    all_faculty = faculty_dao.get_all_faculty()

    assert isinstance(all_faculty, list)
    assert len(all_faculty) >= 2

    ids = [f["faculty_id"] for f in all_faculty]
    assert "F003" in ids
    assert "F004" in ids


def test_delete_faculty():
    """Delete a faculty record."""
    faculty_dao.add_or_update_faculty("F005", "Dr. Clark", "clark@uni.edu", "CS", "Lecturer", 2021)
    assert faculty_dao.get_faculty("F005") is not None

    deleted = faculty_dao.delete_faculty("F005")
    assert deleted is True

    # Confirm deletion
    assert faculty_dao.get_faculty("F005") is None


def test_delete_nonexistent_faculty():
    """Deleting a non-existent faculty should return False."""
    deleted = faculty_dao.delete_faculty("FAKE123")
    assert deleted is False


def test_faculty_exists():
    """Test helper for existence check."""
    faculty_dao.add_or_update_faculty("F006", "Dr. Allen", "allen@uni.edu", "Economics", "Lecturer", 2016)
    assert faculty_dao.faculty_exists("F006") is True
    assert faculty_dao.faculty_exists("ZZZ999") is False


def test_count_faculty():
    """Verify count_faculty() returns correct number."""
    faculty_dao.add_or_update_faculty("F007", "Dr. Lee", "lee@uni.edu", "Philosophy", "Professor", 2022)
    faculty_dao.add_or_update_faculty("F008", "Dr. Green", "green@uni.edu", "Engineering", "Lecturer", 2018)

    count = faculty_dao.count_faculty()
    assert isinstance(count, int)
    assert count >= 2
