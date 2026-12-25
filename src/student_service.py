"""
Student Management Business Logic & Service Layer (`src/student_service.py`)
============================================================================

Paragraph Overview:
This module acts as the controller/service layer between the Streamlit user
interface (`app.py`) and the GitHub JSON database engine (`src/github_db.py`).
By placing all CRUD operations, search/filtering, duplicate roll-number checks,
attendance eligibility audits, analytics aggregations, and CSV exports inside
`StudentService`, the application remains modular, easy to unit-test with
`pytest`, and straightforward to explain during a college project viva.

Every mutating operation (add, update, update marks/attendance, delete, add
course) automatically updates timestamps, writes the updated JSON table with a
meaningful Git commit message, and appends a structured `AuditEntry` to
`data/audit_log.json`.
"""

from __future__ import annotations

# Standard library imports for CSV formatting, I/O buffer, and type hints.
import csv
import io
from typing import Any, Dict, List, Optional

# Import domain models and the GitHub JSON database engine.
from src.github_db import GitHubJSONDatabase
from src.models import AuditEntry, Course, Student, calculate_subject_grade, utc_now_iso


class StudentService:
    """
    High-level service coordinating all Student, Course, and Audit operations.

    Paragraph Explanation:
    `StudentService` receives a `GitHubJSONDatabase` instance via dependency
    injection. Because storage is injected rather than hardcoded, unit tests
    can supply a temporary directory or mocked GitHub client while production
    runs directly against `data/` and the GitHub REST API.
    """

    STUDENTS_FILE = "students.json"
    COURSES_FILE = "courses.json"
    AUDIT_FILE = "audit_log.json"

    def __init__(self, db: GitHubJSONDatabase) -> None:
        """
        Bind the service to a configured `GitHubJSONDatabase` backend.
        """
        self.db = db

    # ------------------------------------------------------------------
    # Student CRUD Operations
    # ------------------------------------------------------------------

    def list_students(self) -> List[Student]:
        """
        Load all students from `students.json`, sorted ascending by Roll Number.
        """
        raw_records = self.db.read_table(self.STUDENTS_FILE, default=[])
        students = [Student.from_dict(item) for item in raw_records]
        # Sort consistently by roll number for predictable table display.
        students.sort(key=lambda s: s.roll_no)
        return students

    def get_student(self, roll_no: str) -> Optional[Student]:
        """
        Look up a single student by unique Roll Number (case-insensitive).

        Returns:
            `Student` if found, otherwise `None`.
        """
        target = roll_no.strip().upper()
        for student in self.list_students():
            if student.roll_no == target:
                return student
        return None

    def add_student(self, student: Student) -> str:
        """
        Register a new student after verifying Roll Number uniqueness.

        Parameters:
            student: Validated `Student` instance to insert.

        Returns:
            str: Persistence confirmation message (local path or GitHub commit SHA).

        Raises:
            ValueError: If a student with the same `roll_no` already exists.
        """
        students = self.list_students()
        # Enforce primary key uniqueness on roll_no.
        if any(existing.roll_no == student.roll_no for existing in students):
            raise ValueError(f"A student with Roll Number '{student.roll_no}' already exists.")

        # Set fresh creation and modification timestamps.
        now = utc_now_iso()
        student.created_at = now
        student.updated_at = now
        students.append(student)

        # Persist updated list to GitHub / local JSON with a clear commit message.
        commit_msg = f"feat(db): enroll student {student.roll_no} ({student.name})"
        write_status = self.db.write_table(
            self.STUDENTS_FILE,
            [s.to_dict() for s in students],
            commit_message=commit_msg,
        )

        # Record the enrollment in audit_log.json.
        self._append_audit(
            action="CREATE",
            roll_no=student.roll_no,
            details=f"Enrolled {student.name} in {student.department} (Sem {student.semester}).",
        )
        return write_status

    def update_student(self, updated_student: Student) -> str:
        """
        Replace an existing student record matched by `roll_no`.

        Parameters:
            updated_student: `Student` dataclass with updated fields.

        Returns:
            str: Persistence confirmation message.

        Raises:
            KeyError: If no student matches `updated_student.roll_no`.
        """
        students = self.list_students()
        found_index: Optional[int] = None

        for idx, existing in enumerate(students):
            if existing.roll_no == updated_student.roll_no:
                found_index = idx
                # Preserve original creation timestamp while updating modified time.
                updated_student.created_at = existing.created_at
                break

        if found_index is None:
            raise KeyError(f"Student '{updated_student.roll_no}' not found.")

        updated_student.updated_at = utc_now_iso()
        updated_student.recalculate_performance()
        students[found_index] = updated_student

        commit_msg = f"update(db): modify record for {updated_student.roll_no}"
        write_status = self.db.write_table(
            self.STUDENTS_FILE,
            [s.to_dict() for s in students],
            commit_message=commit_msg,
        )

        self._append_audit(
            action="UPDATE",
            roll_no=updated_student.roll_no,
            details=(
                f"Updated {updated_student.name} | GPA: {updated_student.gpa} "
                f"| Attendance: {updated_student.attendance}% | Status: {updated_student.status}"
            ),
        )
        return write_status

    def update_marks_and_attendance(
        self,
        roll_no: str,
        marks: Dict[str, float],
        attendance: float,
    ) -> str:
        """
        Convenience method to update only a student's marks and attendance.
        """
        student = self.get_student(roll_no)
        if student is None:
            raise KeyError(f"Student '{roll_no}' not found.")

        # Apply updated marks & attendance, then validate and recompute GPA/grade.
        student.marks = {str(k).strip(): float(v) for k, v in marks.items() if str(k).strip()}
        student.attendance = float(attendance)
        student.validate()
        student.recalculate_performance()

        return self.update_student(student)

    def delete_student(self, roll_no: str) -> str:
        """
        Remove a student record permanently by Roll Number.

        Raises:
            KeyError: If no student exists with `roll_no`.
        """
        target = roll_no.strip().upper()
        students = self.list_students()
        remaining = [s for s in students if s.roll_no != target]

        if len(remaining) == len(students):
            raise KeyError(f"Student '{target}' not found.")

        deleted_student = next(s for s in students if s.roll_no == target)

        commit_msg = f"delete(db): remove student {target} ({deleted_student.name})"
        write_status = self.db.write_table(
            self.STUDENTS_FILE,
            [s.to_dict() for s in remaining],
            commit_message=commit_msg,
        )

        self._append_audit(
            action="DELETE",
            roll_no=target,
            details=f"Removed student {deleted_student.name} ({deleted_student.department}).",
        )
        return write_status

    # ------------------------------------------------------------------
    # Search, Filtering & Analytics
    # ------------------------------------------------------------------

    def search_students(
        self,
        query: str = "",
        department: str = "All",
        semester: str = "All",
        status: str = "All",
    ) -> List[Student]:
        """
        Filter students by free-text query (roll, name, email) and dropdown criteria.
        """
        q = query.strip().lower()
        results: List[Student] = []

        for s in self.list_students():
            # Apply department filter if not set to "All".
            if department != "All" and s.department != department:
                continue
            # Apply semester filter (convert integer semester to string for comparison).
            if semester != "All" and str(s.semester) != str(semester):
                continue
            # Apply enrollment status filter.
            if status != "All" and s.status != status:
                continue
            # Apply case-insensitive substring match across roll_no, name, and email.
            if q and not (
                q in s.roll_no.lower()
                or q in s.name.lower()
                or q in s.email.lower()
                or q in s.department.lower()
            ):
                continue
            results.append(s)

        return results

    def compute_dashboard_metrics(self) -> Dict[str, Any]:
        """
        Aggregate key academic KPIs and breakdowns for the Dashboard view.

        Returns:
            Dict containing total count, active count, average GPA, average
            attendance, low-attendance students (<75%), department counts,
            and grade distribution.
        """
        students = self.list_students()
        total = len(students)

        if total == 0:
            return {
                "total_students": 0,
                "active_students": 0,
                "avg_gpa": 0.0,
                "avg_attendance": 0.0,
                "eligible_count": 0,
                "low_attendance_students": [],
                "department_counts": {},
                "department_avg_gpa": {},
                "grade_distribution": {},
            }

        active_students = sum(1 for s in students if s.status == "Active")
        # Include only students who have graded marks when computing average GPA.
        graded = [s for s in students if s.marks]
        avg_gpa = round(sum(s.gpa for s in graded) / len(graded), 2) if graded else 0.0
        avg_attendance = round(sum(s.attendance for s in students) / total, 2)

        low_attendance = [s for s in students if not s.is_exam_eligible(75.0)]
        eligible_count = total - len(low_attendance)

        # Group counts and GPA sums by department.
        dept_counts: Dict[str, int] = {}
        dept_gpa_lists: Dict[str, List[float]] = {}
        grade_dist: Dict[str, int] = {}

        for s in students:
            dept_counts[s.department] = dept_counts.get(s.department, 0) + 1
            if s.marks:
                dept_gpa_lists.setdefault(s.department, []).append(s.gpa)
            grade_dist[s.grade] = grade_dist.get(s.grade, 0) + 1

        dept_avg_gpa = {
            dept: round(sum(vals) / len(vals), 2)
            for dept, vals in dept_gpa_lists.items()
        }

        return {
            "total_students": total,
            "active_students": active_students,
            "avg_gpa": avg_gpa,
            "avg_attendance": avg_attendance,
            "eligible_count": eligible_count,
            "low_attendance_students": low_attendance,
            "department_counts": dept_counts,
            "department_avg_gpa": dept_avg_gpa,
            "grade_distribution": grade_dist,
        }

    def export_students_csv(self, students: Optional[List[Student]] = None) -> str:
        """
        Convert a list of `Student` objects into a downloadable CSV string.
        """
        records = students if students is not None else self.list_students()
        buffer = io.StringIO()
        writer = csv.writer(buffer)

        # Write the CSV header row.
        writer.writerow(
            [
                "Roll No",
                "Name",
                "Email",
                "Phone",
                "Department",
                "Semester",
                "Attendance (%)",
                "Percentage (%)",
                "GPA",
                "Grade",
                "Status",
                "Exam Eligible (>=75%)",
            ]
        )

        # Write each student as one CSV row.
        for s in records:
            writer.writerow(
                [
                    s.roll_no,
                    s.name,
                    s.email,
                    s.phone,
                    s.department,
                    s.semester,
                    s.attendance,
                    s.percentage,
                    s.gpa,
                    s.grade,
                    s.status,
                    "Yes" if s.is_exam_eligible() else "No",
                ]
            )

        return buffer.getvalue()

    # ------------------------------------------------------------------
    # Course Catalog Operations
    # ------------------------------------------------------------------

    def list_courses(self) -> List[Course]:
        """
        Load all courses from `courses.json`, sorted by department and semester.
        """
        raw = self.db.read_table(self.COURSES_FILE, default=[])
        courses = [Course.from_dict(c) for c in raw]
        courses.sort(key=lambda c: (c.department, c.semester, c.course_code))
        return courses

    def add_course(self, course: Course) -> str:
        """
        Add a new subject/course to `courses.json`, checking duplicate codes.
        """
        courses = self.list_courses()
        if any(c.course_code == course.course_code for c in courses):
            raise ValueError(f"Course code '{course.course_code}' already exists.")
        courses.append(course)
        status = self.db.write_table(
            self.COURSES_FILE,
            [c.to_dict() for c in courses],
            commit_message=f"feat(courses): add {course.course_code} - {course.course_name}",
        )
        self._append_audit(
            action="COURSE_ADD",
            roll_no=course.course_code,
            details=f"Added course {course.course_name} ({course.department}, Sem {course.semester}).",
        )
        return status

    # ------------------------------------------------------------------
    # Audit Log Operations
    # ------------------------------------------------------------------

    def list_audit_logs(self, limit: int = 50) -> List[AuditEntry]:
        """
        Return the most recent database audit log entries (newest first).
        """
        raw = self.db.read_table(self.AUDIT_FILE, default=[])
        entries = [AuditEntry.from_dict(item) for item in raw]
        # Reverse so the most recent actions appear at the top of the UI feed.
        return list(reversed(entries))[:limit]

    def _append_audit(self, action: str, roll_no: str, details: str) -> None:
        """
        Append a new `AuditEntry` to `audit_log.json`, keeping the latest 200 entries.
        """
        raw = self.db.read_table(self.AUDIT_FILE, default=[])
        entry = AuditEntry(
            timestamp=utc_now_iso(),
            action=action,
            roll_no=roll_no,
            details=details,
            backend="github" if self.db.is_github_configured else "local",
        )
        raw.append(entry.to_dict())
        # Cap log file size at 200 entries to prevent unbounded growth in JSON.
        trimmed = raw[-200:]
        self.db.write_table(
            self.AUDIT_FILE,
            trimmed,
            commit_message=f"chore(audit): {action} {roll_no}",
        )

    # ------------------------------------------------------------------
    # Portal Authentication & Read-Only Student Academic Summary
    # ------------------------------------------------------------------

    def authenticate_student(self, roll_no: str, passcode: str) -> Optional[Student]:
        """
        Verify a student's Roll Number and Portal Passcode for Student Panel login.

        Returns the matched `Student` object if credentials match, or `None`.
        """
        student = self.get_student(roll_no)
        if student is None:
            return None
        if student.passcode == passcode.strip():
            return student
        return None

    @staticmethod
    def authenticate_admin(
        username: str,
        password: str,
        expected_username: str = "admin",
        expected_password: str = "admin123",
    ) -> bool:
        """
        Verify Administrator/Faculty portal credentials.
        """
        return (
            username.strip().lower() == expected_username.strip().lower()
            and password == expected_password
        )

    def get_student_academic_summary(self, roll_no: str) -> Dict[str, Any]:
        """
        Build a privacy-preserving, read-only academic summary for one student.

        Paragraph Explanation:
        When a student logs into the Student Panel, they must only inspect their
        own attendance, CGPA/GPA, subject-wise marks, enrolled semester courses,
        and anonymized department standing (without leaking any classmate's
        personal details). This method computes subject grades, strongest/weakest
        subjects, attendance buffer/deficit against the 75% exam rule, and the
        student's rank within their department.

        Raises:
            KeyError: If `roll_no` does not exist.
        """
        student = self.get_student(roll_no)
        if student is None:
            raise KeyError(f"Student '{roll_no}' not found.")

        # Build subject-by-subject breakdown with letter grades and status remarks.
        subject_rows: List[Dict[str, Any]] = []
        for subject, score in student.marks.items():
            sub_grade = calculate_subject_grade(score)
            if score >= 85:
                remark = "Distinction"
            elif score >= 40:
                remark = "Pass"
            else:
                remark = "Needs Improvement"
            subject_rows.append(
                {
                    "Subject": subject,
                    "Marks (/100)": round(score, 2),
                    "Grade": sub_grade,
                    "Status": "Pass" if score >= 40 else "Fail",
                    "Remark": remark,
                }
            )

        best_subject = (
            max(student.marks.items(), key=lambda item: item[1])
            if student.marks
            else None
        )
        lowest_subject = (
            min(student.marks.items(), key=lambda item: item[1])
            if student.marks
            else None
        )

        # Calculate attendance margin relative to the 75% university minimum.
        attendance_delta = round(student.attendance - 75.0, 2)

        # Compute anonymized standing among peers in the same department.
        dept_peers = [
            s for s in self.list_students() if s.department == student.department
        ]
        dept_peers_sorted = sorted(
            dept_peers, key=lambda s: (s.gpa, s.percentage), reverse=True
        )
        dept_rank = next(
            (idx + 1 for idx, s in enumerate(dept_peers_sorted) if s.roll_no == student.roll_no),
            1,
        )
        graded_peers = [s.gpa for s in dept_peers if s.marks]
        dept_avg_gpa = (
            round(sum(graded_peers) / len(graded_peers), 2) if graded_peers else 0.0
        )

        # Filter courses matching the student's department and current semester.
        all_dept_courses = [
            c for c in self.list_courses() if c.department == student.department
        ]
        semester_courses = [
            c for c in all_dept_courses if c.semester == student.semester
        ]
        total_semester_credits = sum(c.credits for c in semester_courses)

        return {
            "student": student,
            "subject_rows": subject_rows,
            "best_subject": best_subject,
            "lowest_subject": lowest_subject,
            "attendance_delta": attendance_delta,
            "dept_rank": dept_rank,
            "dept_total_students": len(dept_peers),
            "dept_avg_gpa": dept_avg_gpa,
            "semester_courses": semester_courses,
            "all_dept_courses": all_dept_courses,
            "total_semester_credits": total_semester_credits,
        }

    @staticmethod
    def export_student_report_card_csv(student: Student) -> str:
        """
        Export a single student's personal subject-wise report card as CSV text.
        """
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["Roll No", student.roll_no])
        writer.writerow(["Name", student.name])
        writer.writerow(["Department", student.department])
        writer.writerow(["Semester", student.semester])
        writer.writerow(["Attendance (%)", student.attendance])
        writer.writerow(["Exam Eligible (>=75%)", "Yes" if student.is_exam_eligible() else "No"])
        writer.writerow(["Overall Percentage (%)", student.percentage])
        writer.writerow(["CGPA (10.0)", student.gpa])
        writer.writerow(["Overall Grade", student.grade])
        writer.writerow([])
        writer.writerow(["Subject", "Marks (/100)", "Grade", "Result"])
        for subject, score in student.marks.items():
            writer.writerow(
                [
                    subject,
                    round(score, 2),
                    calculate_subject_grade(score),
                    "Pass" if score >= 40 else "Fail",
                ]
            )
        return buffer.getvalue()

