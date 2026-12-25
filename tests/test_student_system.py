"""
Automated Test Suite (`tests/test_student_system.py`)
======================================================

Paragraph Overview:
This module contains comprehensive `pytest` unit and integration tests for
the Student Management System. Testing covers:
1. Domain validation (`Student`, `Course`, email/phone regex, semester bounds).
2. Academic metric computation (percentage, 10-point GPA, letter grade O–F).
3. Service-layer CRUD operations (Create, Read, Update, Delete, duplicate check).
4. Search, filtering, dashboard KPI aggregation, attendance eligibility, & CSV export.
5. Mocked GitHub REST API read/write persistence (base64 encoding, SHA check).

Running `pytest -v` produces verifiable pass/fail evidence that can be
documented directly in the Testing section of the college Minor Project Report.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.github_db import GitHubDatabaseError, GitHubJSONDatabase
from src.models import Course, Student, calculate_academic_metrics
from src.student_service import StudentService


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def temp_service(tmp_path: Path) -> StudentService:
    """
    Create an isolated `StudentService` backed by a temporary local folder.
    """
    db = GitHubJSONDatabase(local_data_dir=tmp_path)
    return StudentService(db)


def make_sample_student(
    roll_no: str = "CS2025001",
    name: str = "Aarav Sharma",
    attendance: float = 90.0,
    marks: dict | None = None,
) -> Student:
    """
    Helper factory to build a valid `Student` object for test cases.
    """
    return Student(
        roll_no=roll_no,
        name=name,
        email=f"{roll_no.lower()}@college.edu",
        phone="9876543210",
        department="Computer Science & Engineering (CSE)",
        semester=5,
        attendance=attendance,
        marks=marks if marks is not None else {"Python": 90.0, "DBMS": 80.0},
        status="Active",
    )


# ---------------------------------------------------------------------------
# 1. Academic Metrics & Model Validation Tests
# ---------------------------------------------------------------------------


def test_calculate_academic_metrics_grades() -> None:
    """Verify percentage, GPA, and letter grade boundaries."""
    pct, gpa, grade = calculate_academic_metrics({"Math": 95, "OS": 95})
    assert pct == 95.0
    assert gpa == 10.0  # Capped at 10.0
    assert grade == "O"

    pct2, gpa2, grade2 = calculate_academic_metrics({"Math": 85, "OS": 85})
    assert pct2 == 85.0
    assert gpa2 == round(85.0 / 9.5, 2)
    assert grade2 == "A+"

    pct3, gpa3, grade3 = calculate_academic_metrics({"Math": 32, "OS": 38})
    assert pct3 == 35.0
    assert grade3 == "F"


def test_calculate_academic_metrics_empty_and_invalid() -> None:
    """Empty marks return N/A, while out-of-range marks raise ValueError."""
    assert calculate_academic_metrics({}) == (0.0, 0.0, "N/A")
    with pytest.raises(ValueError):
        calculate_academic_metrics({"Math": 105})
    with pytest.raises(ValueError):
        calculate_academic_metrics({"Math": -5})


def test_student_validation_rejects_bad_email_phone_semester() -> None:
    """Verify strict validation rules on email, phone, and semester."""
    with pytest.raises(ValueError, match="Invalid email"):
        Student(
            roll_no="CS001",
            name="Test User",
            email="not-an-email",
            phone="9876543210",
            department="CSE",
            semester=3,
        )

    with pytest.raises(ValueError, match="Phone number"):
        Student(
            roll_no="CS001",
            name="Test User",
            email="test@college.edu",
            phone="12345",
            department="CSE",
            semester=3,
        )

    with pytest.raises(ValueError, match="Semester"):
        Student(
            roll_no="CS001",
            name="Test User",
            email="test@college.edu",
            phone="9876543210",
            department="CSE",
            semester=12,
        )


# ---------------------------------------------------------------------------
# 2. CRUD & Audit Log Tests
# ---------------------------------------------------------------------------


def test_add_get_update_delete_student_lifecycle(temp_service: StudentService) -> None:
    """Verify full Create -> Read -> Update -> Delete workflow and audit trail."""
    student = make_sample_student(roll_no="cs2025010", name="Diya Verma")
    # Roll number is normalized to uppercase automatically.
    assert student.roll_no == "CS2025010"

    # CREATE
    temp_service.add_student(student)
    fetched = temp_service.get_student("CS2025010")
    assert fetched is not None
    assert fetched.name == "Diya Verma"
    assert fetched.percentage == 85.0

    # Duplicate roll_no must fail.
    with pytest.raises(ValueError, match="already exists"):
        temp_service.add_student(make_sample_student(roll_no="CS2025010"))

    # UPDATE marks & attendance
    temp_service.update_marks_and_attendance(
        roll_no="CS2025010",
        marks={"Python": 96.0, "DBMS": 94.0},
        attendance=72.0,
    )
    updated = temp_service.get_student("CS2025010")
    assert updated is not None
    assert updated.percentage == 95.0
    assert updated.grade == "O"
    assert updated.is_exam_eligible() is False  # 72% < 75%

    # DELETE
    temp_service.delete_student("CS2025010")
    assert temp_service.get_student("CS2025010") is None

    # Verify audit log recorded CREATE, UPDATE, DELETE in reverse chronological order.
    logs = temp_service.list_audit_logs()
    actions = [entry.action for entry in logs]
    assert actions == ["DELETE", "UPDATE", "CREATE"]


# ---------------------------------------------------------------------------
# 3. Search, Analytics, CSV & Course Tests
# ---------------------------------------------------------------------------


def test_search_dashboard_and_csv_export(temp_service: StudentService) -> None:
    """Verify filtering, KPI aggregation, and CSV export formatting."""
    temp_service.add_student(make_sample_student("CS001", "Aarav", attendance=92.0))
    temp_service.add_student(make_sample_student("CS002", "Rohan", attendance=68.0))

    # Search by name substring
    matches = temp_service.search_students(query="roh")
    assert len(matches) == 1
    assert matches[0].roll_no == "CS002"

    # Dashboard KPIs
    metrics = temp_service.compute_dashboard_metrics()
    assert metrics["total_students"] == 2
    assert metrics["active_students"] == 2
    assert metrics["avg_attendance"] == 80.0
    assert len(metrics["low_attendance_students"]) == 1
    assert metrics["low_attendance_students"][0].roll_no == "CS002"

    # CSV export includes headers and both records
    csv_text = temp_service.export_students_csv()
    assert "Roll No,Name,Email" in csv_text
    assert "CS001,Aarav" in csv_text
    assert "CS002,Rohan" in csv_text


def test_courses_catalog_add_and_duplicate_check(temp_service: StudentService) -> None:
    """Verify course creation and duplicate course code rejection."""
    c = Course(
        course_code="cs505",
        course_name="Artificial Intelligence",
        department="Computer Science & Engineering (CSE)",
        semester=5,
        credits=4,
    )
    temp_service.add_course(c)
    courses = temp_service.list_courses()
    assert len(courses) == 1
    assert courses[0].course_code == "CS505"

    with pytest.raises(ValueError, match="already exists"):
        temp_service.add_course(c)


# ---------------------------------------------------------------------------
# 4. Mocked GitHub REST API Persistence Tests
# ---------------------------------------------------------------------------


def test_github_cloud_db_read_and_write_via_mocked_api(tmp_path: Path) -> None:
    """
    Simulate GitHub Contents API GET and PUT responses to verify Base64 encoding,
    SHA concurrency handling, and local mirroring without hitting the network.
    """
    db = GitHubJSONDatabase(
        local_data_dir=tmp_path,
        github_repo="sundaramtiwari26/student-management-system",
        github_token="ghp_test_token_123",
        branch="main",
    )
    assert db.is_github_configured is True

    sample_payload = [{"roll_no": "CS001", "name": "Test Student"}]
    encoded = base64.b64encode(json.dumps(sample_payload).encode("utf-8")).decode("ascii")

    mock_get_resp = MagicMock()
    mock_get_resp.status_code = 200
    mock_get_resp.json.return_value = {"content": encoded, "sha": "abc123blobsha"}

    mock_put_resp = MagicMock()
    mock_put_resp.status_code = 200
    mock_put_resp.json.return_value = {"commit": {"sha": "deadbeef1234567"}}

    db.session = MagicMock()
    db.session.get.return_value = mock_get_resp
    db.session.put.return_value = mock_put_resp

    # Test Cloud Read
    records = db.read_table("students.json")
    assert records == sample_payload
    assert (tmp_path / "students.json").exists()

    # Test Cloud Write (expects SHA fetched and sent in PUT body)
    result = db.write_table("students.json", sample_payload, commit_message="test commit")
    assert "deadbee" in result
    put_kwargs = db.session.put.call_args.kwargs
    assert put_kwargs["json"]["sha"] == "abc123blobsha"
    assert put_kwargs["json"]["branch"] == "main"


def test_github_cloud_db_handles_http_error(tmp_path: Path) -> None:
    """Ensure non-200 GitHub read failures raise `GitHubDatabaseError`."""
    db = GitHubJSONDatabase(
        local_data_dir=tmp_path,
        github_repo="sundaramtiwari26/student-management-system",
        github_token="ghp_bad_token",
    )
    mock_err = MagicMock()
    mock_err.status_code = 401
    mock_err.text = "Bad credentials"
    db.session = MagicMock()
    db.session.get.return_value = mock_err

    with pytest.raises(GitHubDatabaseError, match="401"):
        db.read_table("students.json")


# ---------------------------------------------------------------------------
# 5. Role Authentication & Student Portal Summary Tests
# ---------------------------------------------------------------------------


def test_student_and_admin_authentication(temp_service: StudentService) -> None:
    """Verify Student Roll No + Passcode auth and Admin credential auth."""
    temp_service.add_student(make_sample_student("CS2025011", "Kiran Rao"))

    assert temp_service.authenticate_student("cs2025011", "1234") is not None
    assert temp_service.authenticate_student("CS2025011", "wrong") is None
    assert temp_service.authenticate_student("UNKNOWN", "1234") is None

    assert temp_service.authenticate_admin("admin", "admin123") is True
    assert temp_service.authenticate_admin("admin", "badpass") is False


def test_student_academic_summary_and_report_card(temp_service: StudentService) -> None:
    """Verify Student Portal summary metrics, dept rank, semester courses, and CSV."""
    s1 = make_sample_student("CS001", "Topper", attendance=92.0, marks={"Python": 95.0, "DBMS": 91.0})
    s2 = make_sample_student("CS002", "Peer", attendance=70.0, marks={"Python": 65.0, "DBMS": 75.0})
    temp_service.add_student(s1)
    temp_service.add_student(s2)
    temp_service.add_course(
        Course(
            course_code="CS501",
            course_name="DBMS",
            department="Computer Science & Engineering (CSE)",
            semester=5,
            credits=4,
        )
    )

    summary = temp_service.get_student_academic_summary("CS001")
    assert summary["dept_rank"] == 1
    assert summary["dept_total_students"] == 2
    assert summary["attendance_delta"] == 17.0
    assert summary["best_subject"] == ("Python", 95.0)
    assert summary["lowest_subject"] == ("DBMS", 91.0)
    assert summary["total_semester_credits"] == 4
    assert len(summary["subject_rows"]) == 2
    assert summary["subject_rows"][0]["Grade"] == "O"

    # Verify personal CSV contains own marks and never mentions peer name
    personal_csv = temp_service.export_student_report_card_csv(s1)
    assert "Topper" in personal_csv
    assert "Python,95.0,O,Pass" in personal_csv
    assert "Peer" not in personal_csv


# ---------------------------------------------------------------------------
# 6. Streamlit UI Integration Tests (Login + Student Portal + Admin Panel)
# ---------------------------------------------------------------------------


def test_streamlit_login_student_and_admin_portals_without_exceptions() -> None:
    """
    Verify Login screen, all 4 Student Panel views, and all 6 Admin Panel views
    render cleanly via Streamlit `AppTest` with zero uncaught exceptions.
    """
    from streamlit.testing.v1 import AppTest

    app_path = str(Path(__file__).resolve().parent.parent / "app.py")
    at = AppTest.from_file(app_path, default_timeout=15)

    # 1. Portal Login screen
    at.run()
    assert not at.exception
    assert len(at.tabs) == 2

    # 2. Student Panel (4 read-only views)
    at.session_state["auth_role"] = "student"
    at.session_state["auth_student_roll"] = "CS2024001"
    at.run()
    assert not at.exception

    student_pages = [
        "🏠 My Academic Overview",
        "📝 Subject Marks & Report Card",
        "📚 My Semester Courses",
        "🪪 My Profile & Standing",
    ]
    for page_label in student_pages:
        at.sidebar.radio[0].set_value(page_label).run()
        assert not at.exception, f"Student page '{page_label}' failed: {at.exception}"

    # 3. Admin Panel (6 management views)
    at.session_state["auth_role"] = "admin"
    at.session_state["auth_admin_user"] = "admin"
    at.run()
    assert not at.exception

    admin_pages = [
        "📊 Dashboard & Analytics",
        "📋 Student Directory",
        "➕ Enroll Student",
        "✏️ Update / Marks & Attendance",
        "📚 Courses Catalog",
        "🗄️ GitHub DB & Audit Log",
    ]
    for page_label in admin_pages:
        at.sidebar.radio[0].set_value(page_label).run()
        assert not at.exception, f"Admin page '{page_label}' failed: {at.exception}"


