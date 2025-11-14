"""
tests/test_user_dao.py

Unit tests for user authentication, password hashing, and CRUD operations
with role-based access control (admin vs. non-admin).

Assumes:
- src/db/database.py exports initialize_database(), hash_password(), get_connection()
- src/db/user_dao.py exports:
    create_user(username, password, role),
    authenticate_user(username, password),
    update_user_password(username, new_password),
    delete_user(username, acting_user=None),
    list_users(acting_user=None)
"""

import pytest
from src.db import database
from src.db import user_dao


# ---------------------------------------------------------------------------
# Fixture: shared in-memory DB for isolated tests
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def temp_db_setup(monkeypatch):
    """
    Automatically runs before each test.
    Uses a shared in-memory SQLite DB for consistent testing.
    """
    monkeypatch.setattr(database, "DB_PATH", ":memory:")
    database.initialize_database()  # Creates tables + demo users


# ---------------------------------------------------------------------------
# Tests for password hashing
# ---------------------------------------------------------------------------
def test_hash_password_consistency_and_salt():
    password = "secret-password-123"

    # Same salt -> same hash
    hashed1, salt = database.hash_password(password)
    hashed2, salt2 = database.hash_password(password, salt)
    assert salt == salt2
    assert hashed1 == hashed2

    # Different salt -> different hash
    hashed3, salt3 = database.hash_password(password)
    assert salt3 != salt
    assert hashed3 != hashed1


# ---------------------------------------------------------------------------
# Test user creation + authentication
# ---------------------------------------------------------------------------
def test_create_and_authenticate_user():
    username = "new_user"
    password = "mypassword"

    # Create user
    created = user_dao.create_user(username, password, role="student")
    assert created is True

    # Authenticate should succeed
    auth = user_dao.authenticate_user(username, password)
    assert auth is not None
    assert auth["username"] == username
    assert auth["role"] == "student"

    # Wrong password -> fail
    assert user_dao.authenticate_user(username, "wrongpass") is None


# ---------------------------------------------------------------------------
# Test password update functionality
# ---------------------------------------------------------------------------
def test_update_user_password():
    username = "student1"
    old_pw = "learn123"
    new_pw = "newlearn"

    # Ensure old password works
    assert user_dao.authenticate_user(username, old_pw) is not None

    # Update password
    updated = user_dao.update_user_password(username, new_pw)
    assert updated is True

    # Old password should fail now
    assert user_dao.authenticate_user(username, old_pw) is None

    # New password should succeed
    auth = user_dao.authenticate_user(username, new_pw)
    assert auth is not None
    assert auth["username"] == username


# ---------------------------------------------------------------------------
# Test deletion and admin role restrictions
# ---------------------------------------------------------------------------
def test_delete_user_as_admin():
    # Admin deletes a temporary user
    user_dao.create_user("temp_user", "temppass", "student")
    result = user_dao.delete_user("temp_user", acting_user="admin")
    assert result is True

    # Should no longer authenticate
    assert user_dao.authenticate_user("temp_user", "temppass") is None


def test_delete_user_as_non_admin_fails():
    # Non-admin user should not be allowed to delete another user
    user_dao.create_user("victim", "pass123", "student")

    result = user_dao.delete_user("victim", acting_user="student1")
    assert result is False  # Should be denied

    # Admin can still delete
    assert user_dao.delete_user("victim", acting_user="admin") is True


# ---------------------------------------------------------------------------
# Test listing users with role awareness
# ---------------------------------------------------------------------------
def test_list_users_admin_vs_non_admin():
    # Add an extra user
    user_dao.create_user("extra", "extra123", "faculty")

    # Admin can list all users
    admin_view = user_dao.list_users(acting_user="admin")
    usernames_admin = [u["username"] for u in admin_view]
    assert "admin" in usernames_admin
    assert "faculty1" in usernames_admin
    assert "student1" in usernames_admin
    assert "extra" in usernames_admin

    # Non-admin should only see self (depending on your RBAC logic)
    student_view = user_dao.list_users(acting_user="student1")
    usernames_student = [u["username"] for u in student_view]
    assert "student1" in usernames_student
    assert "admin" not in usernames_student


# ---------------------------------------------------------------------------
# Test duplicate creation and deletion edge cases
# ---------------------------------------------------------------------------
def test_duplicate_user_creation_and_safe_delete():
    # Create user twice (should fail or ignore duplicate gracefully)
    assert user_dao.create_user("dupe", "pass1", "faculty")
    result = user_dao.create_user("dupe", "pass2", "faculty")
    assert result is False  # Duplicate user

    # Delete non-existent user -> should not crash
    result = user_dao.delete_user("ghost_user", acting_user="admin")
    assert result is False
