"""
models.py
Core data models for the University Management System (UMS).

These classes define in-memory representations of the system's entities
(Student, Faculty, User). They are also used to map to database tables.

Each model includes:
- Proper type hints
- to_dict() and from_dict() helpers
- ISO 8601 timestamp handling
"""

import json
from typing import Dict, Optional
from datetime import datetime


# ----------------------------------------------------------------------
# STUDENT MODEL
# ----------------------------------------------------------------------
class Student:
    """
    Represents a student in the university.

    Attributes:
        student_id: Unique identifier (e.g., "S001")
        name: Full name of student
        email: Email address
        gpa: Grade point average (0.0 to 4.0)
        major: Field of study
        enrollment_year: Year student enrolled
        created_at: Timestamp (ISO 8601 string)
    """

    def __init__(
        self,
        student_id: str,
        name: str,
        email: str,
        gpa: float = 0.0,
        major: str = "Undeclared",
        enrollment_year: int = 2024,
        created_at: Optional[str] = None,
    ):
        """Initialize a Student instance."""
        self.student_id = student_id
        self.name = name
        self.email = email
        self.gpa = float(gpa)
        self.major = major
        self.enrollment_year = int(enrollment_year)
        self.created_at = created_at or datetime.now().isoformat()

    # ---------------------------
    # Serialization helpers
    # ---------------------------
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON or DB storage."""
        return {
            "student_id": self.student_id,
            "name": self.name,
            "email": self.email,
            "gpa": self.gpa,
            "major": self.major,
            "enrollment_year": self.enrollment_year,
            "created_at": self.created_at,
        }

    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @staticmethod
    def from_dict(data: Dict) -> "Student":
        """Create Student object from dictionary."""
        return Student(
            student_id=data.get("student_id", ""),
            name=data.get("name", ""),
            email=data.get("email", ""),
            gpa=float(data.get("gpa", 0.0)),
            major=data.get("major", "Undeclared"),
            enrollment_year=int(data.get("enrollment_year", 2024)),
            created_at=data.get("created_at"),
        )

    def __repr__(self) -> str:
        return f"<Student id={self.student_id}, name={self.name}, gpa={self.gpa:.2f}>"


# ----------------------------------------------------------------------
# FACULTY MODEL
# ----------------------------------------------------------------------
class Faculty:
    """
    Represents a faculty member in the university.

    Attributes:
        faculty_id: Unique identifier (e.g., "F001")
        name: Full name
        email: Email address
        department: Department name (e.g., "Computer Science")
        title: Position (e.g., "Associate Professor")
        created_at: Timestamp (ISO 8601 string)
    """

    def __init__(
        self,
        faculty_id: str,
        name: str,
        email: str,
        department: str = "Unknown",
        title: str = "Lecturer",
        created_at: Optional[str] = None,
    ):
        """Initialize a Faculty instance."""
        self.faculty_id = faculty_id
        self.name = name
        self.email = email
        self.department = department
        self.title = title
        self.created_at = created_at or datetime.now().isoformat()

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "faculty_id": self.faculty_id,
            "name": self.name,
            "email": self.email,
            "department": self.department,
            "title": self.title,
            "created_at": self.created_at,
        }

    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @staticmethod
    def from_dict(data: Dict) -> "Faculty":
        """Create Faculty from dictionary."""
        return Faculty(
            faculty_id=data.get("faculty_id", ""),
            name=data.get("name", ""),
            email=data.get("email", ""),
            department=data.get("department", "Unknown"),
            title=data.get("title", "Lecturer"),
            created_at=data.get("created_at"),
        )

    def __repr__(self) -> str:
        return f"<Faculty id={self.faculty_id}, name={self.name}, dept={self.department}>"


# ----------------------------------------------------------------------
# USER MODEL
# ----------------------------------------------------------------------
class User:
    """
    Represents a login account in the system (admin, student, or faculty).

    Attributes:
        user_id: Unique identifier for user record
        username: Login username (unique)
        role: Role string ("admin", "student", or "faculty")
        associated_id: ID of linked entity (student_id or faculty_id)
        created_at: Timestamp (ISO 8601 string)
    """

    def __init__(
        self,
        user_id: str,
        username: str,
        role: str,
        associated_id: Optional[str] = None,
        created_at: Optional[str] = None,
    ):
        """Initialize User instance."""
        self.user_id = user_id
        self.username = username
        self.role = role.lower().strip()  # Normalize input
        self.associated_id = associated_id
        self.created_at = created_at or datetime.now().isoformat()

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON or DB use."""
        return {
            "user_id": self.user_id,
            "username": self.username,
            "role": self.role,
            "associated_id": self.associated_id,
            "created_at": self.created_at,
        }

    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @staticmethod
    def from_dict(data: Dict) -> "User":
        """Create User instance from dict."""
        return User(
            user_id=data.get("user_id", ""),
            username=data.get("username", ""),
            role=data.get("role", "student"),
            associated_id=data.get("associated_id"),
            created_at=data.get("created_at"),
        )

    def __repr__(self) -> str:
        return f"<User username={self.username}, role={self.role}>"
