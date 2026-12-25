"""
Data Models & Academic Rules Module (`src/models.py`)
=====================================================

Paragraph Overview:
This module defines the core domain entities of the Student Management System
using Python's built-in `@dataclass` decorator: `Student`, `Course`, and
`AuditEntry`. Separating domain models and validation rules into their own
module keeps the database layer and the Streamlit UI decoupled from business
validation logic.

Every student record includes academic details (roll number, department,
semester, subject marks, calculated GPA, letter grade, and attendance
percentage) as well as contact metadata. Helper functions in this module
validate email/phone formats, calculate percentage/GPA/letter grade on a
standard 10-point university grading scale, and serialize objects cleanly
to and from JSON-compatible Python dictionaries.
"""

from __future__ import annotations

# Standard library imports for dataclasses, regex validation, and timestamps.
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
import re
from typing import Dict, List, Optional


# Regular expression pattern to validate standard email addresses (e.g., user@college.edu).
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

# Regular expression pattern to validate 10-digit mobile numbers (optional +91/country code).
PHONE_REGEX = re.compile(r"^(\+?\d{1,3}[- ]?)?\d{10}$")

# Allowed enrollment statuses for a student record.
VALID_STATUSES = ("Active", "Graduated", "On Leave", "Suspended")

# Standard engineering/college departments supported by the system.
DEFAULT_DEPARTMENTS = (
    "Computer Science & Engineering (CSE)",
    "Information Technology (IT)",
    "Electronics & Communication (ECE)",
    "Mechanical Engineering (ME)",
    "Artificial Intelligence & Data Science (AI&DS)",
    "Civil Engineering (CE)",
)


def utc_now_iso() -> str:
    """
    Return the current UTC timestamp formatted as an ISO-8601 string.

    This helper ensures consistent, timezone-aware timestamps across all
    student records and GitHub database audit logs.
    """
    # Strip microseconds for cleaner display in tables and JSON files.
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def calculate_academic_metrics(marks: Dict[str, float]) -> tuple[float, float, str]:
    """
    Compute average percentage, 10-point GPA, and letter grade from subject marks.

    Paragraph Explanation:
    Given a dictionary mapping subject names to numeric scores (0–100), this
    function computes the arithmetic mean percentage. It then converts that
    percentage into an approximate 10-point CGPA/SGPA scale (percentage / 9.5,
    capped at 10.0, which follows common Indian university guidelines) and assigns
    a standard university letter grade from 'O' (Outstanding) down to 'F' (Fail).

    Parameters:
        marks (Dict[str, float]): Dictionary of {subject_name: score_out_of_100}.

    Returns:
        tuple[float, float, str]: (average_percentage, gpa_out_of_10, letter_grade)
    """
    # If no subject marks are recorded yet, return baseline zeros and 'N/A'.
    if not marks:
        return 0.0, 0.0, "N/A"

    # Validate that every score is within the legal 0 to 100 range.
    for subject, score in marks.items():
        if score < 0 or score > 100:
            raise ValueError(f"Marks for '{subject}' must be between 0 and 100 (got {score}).")

    # Compute the mean percentage across all enrolled subjects.
    total_score = sum(float(v) for v in marks.values())
    avg_percentage = round(total_score / len(marks), 2)

    # Convert percentage to a 10.0-point GPA scale and cap at 10.0.
    gpa = round(min(10.0, avg_percentage / 9.5), 2)

    # Determine the university letter grade based on percentage thresholds.
    grade = calculate_subject_grade(avg_percentage)

    return avg_percentage, gpa, grade


def calculate_subject_grade(score: float) -> str:
    """
    Map a single percentage/subject score (0–100) to its university letter grade.

    This helper is shared by overall GPA grading and the Student Portal's
    subject-by-subject report card view.
    """
    if score >= 90:
        return "O"    # Outstanding
    if score >= 80:
        return "A+"   # Excellent
    if score >= 70:
        return "A"    # Very Good
    if score >= 60:
        return "B+"   # Good
    if score >= 50:
        return "B"    # Above Average
    if score >= 40:
        return "C"    # Pass / Average
    return "F"        # Fail


@dataclass
class Student:
    """
    Represents a single Student entity stored in the GitHub JSON database.

    Paragraph Explanation:
    Each `Student` instance corresponds to one JSON object inside
    `data/students.json`. The `roll_no` field acts as the primary key across
    the system. Derived academic metrics (`percentage`, `gpa`, `grade`) are
    automatically recomputed in `__post_init__` whenever the model is created
    or updated so that stored values never drift out of sync with `marks`.
    """

    # Primary key: unique university roll number (e.g., "CS2024001").
    roll_no: str
    # Student's full legal name.
    name: str
    # Institutional or personal email address.
    email: str
    # 10-digit contact number.
    phone: str
    # Academic department name.
    department: str
    # Current semester (integer from 1 to 8).
    semester: int
    # Attendance percentage (0.0 to 100.0); below 75% triggers an exam warning.
    attendance: float = 100.0
    # Subject-wise marks out of 100, stored as {"Subject Name": score}.
    marks: Dict[str, float] = field(default_factory=dict)
    # Current enrollment status ("Active", "Graduated", "On Leave", "Suspended").
    status: str = "Active"
    # Optional date of birth stored in YYYY-MM-DD format.
    dob: str = ""
    # Optional residential city/address note.
    address: str = ""
    # Student portal login passcode (default "1234" for seeded demo records).
    passcode: str = "1234"
    # Automatically derived academic performance fields.
    percentage: float = 0.0
    gpa: float = 0.0
    grade: str = "N/A"
    # Audit timestamps for creation and last modification.
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        """
        Normalize string fields, validate business constraints, and recompute metrics.
        """
        # Strip leading/trailing whitespace and standardize roll number to uppercase.
        self.roll_no = self.roll_no.strip().upper()
        self.name = self.name.strip()
        self.email = self.email.strip().lower()
        self.phone = self.phone.strip()
        self.department = self.department.strip()
        self.passcode = str(self.passcode).strip() or "1234"

        # Run strict field-level validation checks.
        self.validate()

        # Recompute percentage, GPA, and letter grade from subject marks.
        self.recalculate_performance()

    def validate(self) -> None:
        """
        Validate all student attributes and raise `ValueError` on invalid input.
        """
        if not self.roll_no or len(self.roll_no) < 3:
            raise ValueError("Roll Number must be at least 3 characters long.")

        if not self.name or len(self.name) < 2:
            raise ValueError("Student Name must be at least 2 characters long.")

        if not EMAIL_REGEX.match(self.email):
            raise ValueError(f"Invalid email format: '{self.email}'.")

        if not PHONE_REGEX.match(self.phone):
            raise ValueError("Phone number must contain 10 digits (optional country code).")

        if not self.department:
            raise ValueError("Department cannot be empty.")

        if not isinstance(self.semester, int) or not (1 <= self.semester <= 8):
            raise ValueError("Semester must be an integer between 1 and 8.")

        if not (0.0 <= float(self.attendance) <= 100.0):
            raise ValueError("Attendance percentage must be between 0 and 100.")

        if self.status not in VALID_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(VALID_STATUSES)}.")

        if len(self.passcode) < 4:
            raise ValueError("Student Portal passcode must be at least 4 characters long.")

    def recalculate_performance(self) -> None:
        """
        Refresh `percentage`, `gpa`, and `grade` from `self.marks`.
        """
        # Round attendance to 2 decimal places for neat presentation.
        self.attendance = round(float(self.attendance), 2)
        # Delegate grade math to the shared helper function.
        self.percentage, self.gpa, self.grade = calculate_academic_metrics(self.marks)

    def is_exam_eligible(self, min_attendance: float = 75.0) -> bool:
        """
        Return True if the student meets the college attendance requirement (default 75%).
        """
        return self.attendance >= min_attendance

    def to_dict(self) -> Dict:
        """
        Serialize this `Student` dataclass into a plain JSON-serializable dict.
        """
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "Student":
        """
        Construct a validated `Student` instance from a JSON dictionary.
        """
        return cls(
            roll_no=data["roll_no"],
            name=data["name"],
            email=data["email"],
            phone=data["phone"],
            department=data["department"],
            semester=int(data["semester"]),
            attendance=float(data.get("attendance", 100.0)),
            marks={str(k): float(v) for k, v in data.get("marks", {}).items()},
            status=data.get("status", "Active"),
            dob=data.get("dob", ""),
            address=data.get("address", ""),
            passcode=str(data.get("passcode", "1234")),
            created_at=data.get("created_at", utc_now_iso()),
            updated_at=data.get("updated_at", utc_now_iso()),
        )


@dataclass
class Course:
    """
    Represents a Course / Subject Catalog entry stored in `data/courses.json`.

    Paragraph Explanation:
    Courses define the curriculum offered per department and semester. Keeping
    a separate `courses.json` table gives the database a clean relational
    structure (Department + Semester -> Courses) alongside `students.json`.
    """

    course_code: str
    course_name: str
    department: str
    semester: int
    credits: int = 4

    def __post_init__(self) -> None:
        self.course_code = self.course_code.strip().upper()
        self.course_name = self.course_name.strip()
        self.department = self.department.strip()
        if not self.course_code or not self.course_name:
            raise ValueError("Course code and course name are required.")
        if not (1 <= int(self.semester) <= 8):
            raise ValueError("Course semester must be between 1 and 8.")
        if not (1 <= int(self.credits) <= 6):
            raise ValueError("Course credits must be between 1 and 6.")

    def to_dict(self) -> Dict:
        """Convert the Course dataclass into a JSON dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "Course":
        """Create a Course object from a JSON dictionary."""
        return cls(
            course_code=data["course_code"],
            course_name=data["course_name"],
            department=data["department"],
            semester=int(data["semester"]),
            credits=int(data.get("credits", 4)),
        )


@dataclass
class AuditEntry:
    """
    Represents a single database activity log entry stored in `data/audit_log.json`.

    Paragraph Explanation:
    Every Create, Update, Delete, or Sync operation appends an `AuditEntry`
    so faculty evaluators and administrators can trace when and how records
    changed—mirroring the Git commit history when using GitHub as the database.
    """

    timestamp: str
    action: str
    roll_no: str
    details: str
    backend: str = "local"

    def to_dict(self) -> Dict:
        """Convert the AuditEntry into a JSON dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "AuditEntry":
        """Create an AuditEntry from a JSON dictionary."""
        return cls(
            timestamp=data.get("timestamp", utc_now_iso()),
            action=data.get("action", "INFO"),
            roll_no=data.get("roll_no", "-"),
            details=data.get("details", ""),
            backend=data.get("backend", "local"),
        )
