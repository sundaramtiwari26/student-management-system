"""
Student Management System — Dual-Portal Streamlit Application (`app.py`)
========================================================================

Paragraph Overview:
This module implements the pure-Python presentation layer (UI) of the Student
Management System using Streamlit, featuring **Role-Based Access Control (RBAC)**
with two completely distinct user interfaces:

1. **Student Portal (`role == "student"`) — Read-Only Academic Self-Service:**
   Students sign in using their Roll Number and Portal Passcode. Their UI
   exposes only their own academic data across four dedicated views:
   - `🏠 My Academic Overview`: Personal CGPA, percentage, attendance progress
     bar vs. 75% exam threshold, subject marks chart, and best/lowest subject.
   - `📝 Subject Marks & Report Card`: Subject-by-subject scores, letter grades,
     pass/distinction status, grading scale, and personal CSV report card export.
   - `📚 My Semester Courses`: Curriculum courses matching the student's own
     department and current semester plus total credit load.
   - `🪪 My Profile & Standing`: Read-only profile details and anonymized
     department rank vs. department average CGPA (no classmate PII exposed).

2. **Admin / Faculty Portal (`role == "admin"`) — Full Management Console:**
   Administrators sign in with faculty credentials and access six management
   views (`Dashboard & Analytics`, `Student Directory`, `Enroll Student`,
   `Update / Marks & Attendance`, `Courses Catalog`, and `GitHub DB & Audit Log`)
   along with GitHub Cloud DB connection controls.
"""

from __future__ import annotations

# Standard library imports for dates, JSON formatting, and OS environment lookup.
from datetime import date
import json
import os
from pathlib import Path
from typing import Dict

# Third-party pure-Python libraries for data tables and the web UI.
import pandas as pd
import streamlit as st

# Import our custom domain models, database engine, and business service layer.
from src.github_db import GitHubDatabaseError, GitHubJSONDatabase
from src.models import DEFAULT_DEPARTMENTS, VALID_STATUSES, Course, Student
from src.student_service import StudentService


# Default repository slug used as a helpful placeholder in the Admin sidebar config.
DEFAULT_GITHUB_REPO = "sundaramtiwari26/student-management-system"


def read_secret_safe(key: str, default: str = "") -> str:
    """
    Safely read a configuration value from Streamlit secrets or environment variables.

    Paragraph Explanation:
    When running locally or inside Stlite without `.streamlit/secrets.toml`,
    accessing `st.secrets` raises an exception. Wrapping the lookup in try/except
    lets the app fall back cleanly to OS environment variables and safe defaults.
    """
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        # Ignore missing secrets.toml file during local or browser execution.
        pass
    return os.getenv(key, default).strip()


def parse_marks_rows(raw_text: str) -> Dict[str, float]:
    """
    Parse multi-line `Subject: Score` text input into a validated dictionary.

    Raises:
        ValueError: If any non-empty line lacks ':' or has a non-numeric score.
    """
    marks: Dict[str, float] = {}
    for line_no, line in enumerate(raw_text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        if ":" not in stripped:
            raise ValueError(
                f"Line {line_no} ('{stripped}') must follow 'Subject Name: Marks' format."
            )
        subject_part, score_part = stripped.split(":", 1)
        subject = subject_part.strip()
        if not subject:
            raise ValueError(f"Line {line_no} is missing a subject name before ':'.")
        try:
            score = float(score_part.strip())
        except ValueError as exc:
            raise ValueError(
                f"Line {line_no} has invalid numeric marks '{score_part.strip()}'."
            ) from exc
        marks[subject] = score
    return marks


def format_marks_rows(marks: Dict[str, float]) -> str:
    """
    Format a student's `{subject: score}` dict back into editable `Subject: Score` lines.
    """
    return "\n".join(f"{subject}: {score}" for subject, score in marks.items())


def init_service() -> tuple[GitHubJSONDatabase, StudentService]:
    """
    Construct the `GitHubJSONDatabase` and `StudentService` using session/env config.
    """
    data_dir = Path(__file__).resolve().parent / "data"

    repo_val = st.session_state.get("cfg_repo", read_secret_safe("GITHUB_REPO", DEFAULT_GITHUB_REPO))
    branch_val = st.session_state.get("cfg_branch", read_secret_safe("GITHUB_BRANCH", "main"))
    token_val = st.session_state.get("cfg_token", read_secret_safe("GITHUB_TOKEN", ""))

    db = GitHubJSONDatabase(
        local_data_dir=data_dir,
        github_repo=repo_val,
        github_token=token_val,
        branch=branch_val,
    )
    return db, StudentService(db)


def logout_user() -> None:
    """
    Clear active authentication keys from `st.session_state` and return to login.
    """
    st.session_state.pop("auth_role", None)
    st.session_state.pop("auth_student_roll", None)
    st.session_state.pop("auth_admin_user", None)


# ==============================================================================
# 1. PORTAL LOGIN / ROLE SELECTION SCREEN
# ==============================================================================


def render_portal_login(service: StudentService) -> None:
    """
    Render the dual-role authentication screen (Student Portal vs. Admin Panel).

    Paragraph Explanation:
    Separating login into two dedicated tabs establishes clear role isolation:
    students log in with their Roll Number and Passcode to see only their own
    read-only academic dashboard, whereas administrators log in with faculty
    credentials to unlock institution-wide management and GitHub database tools.
    """
    st.title("🎓 Student Management System")
    st.caption(
        "Pure Python • Streamlit • GitHub JSON Database — Select your portal below to continue."
    )

    students = service.list_students()

    col_left, col_center, col_right = st.columns([0.5, 3, 0.5])
    with col_center:
        student_tab, admin_tab = st.tabs(
            ["🎓 Student Portal (View Marks & Attendance)", "🛡️ Admin / Faculty Panel"]
        )

        # ---- Student Login Tab ----
        with student_tab:
            st.subheader("Student Academic Login")
            st.write(
                "View your attendance percentage, CGPA, subject-wise marks, "
                "report card, and semester courses."
            )

            with st.form("student_login_form"):
                roll_input = st.text_input(
                    "Roll Number",
                    placeholder="e.g., CS2024001 or IT2024003",
                )
                passcode_input = st.text_input(
                    "Student Passcode",
                    type="password",
                    placeholder="Default demo passcode: 1234",
                )
                student_submit = st.form_submit_button("🔓 Open Student Portal", type="primary")

            if student_submit:
                matched = service.authenticate_student(roll_input, passcode_input)
                if matched is not None:
                    st.session_state["auth_role"] = "student"
                    st.session_state["auth_student_roll"] = matched.roll_no
                    st.rerun()
                else:
                    st.error("Invalid Roll Number or Passcode. (Demo passcode is `1234`.)")

            # Quick Demo Student Sign-In helper for faculty viva & instant preview.
            if students:
                with st.expander("⚡ Quick Demo Student Preview (For Evaluation / Viva)", expanded=True):
                    demo_roll = st.selectbox(
                        "Pick a sample student to preview Student UI:",
                        options=[s.roll_no for s in students],
                        format_func=lambda r: next(
                            f"{s.roll_no} — {s.name} (Att: {s.attendance}%, GPA: {s.gpa})"
                            for s in students
                            if s.roll_no == r
                        ),
                    )
                    if st.button("Enter Student Portal as Selected Demo Student", width="stretch"):
                        st.session_state["auth_role"] = "student"
                        st.session_state["auth_student_roll"] = demo_roll
                        st.rerun()

        # ---- Admin / Faculty Login Tab ----
        with admin_tab:
            st.subheader("Administrator / Faculty Login")
            st.write(
                "Manage enrollments, update subject marks & attendance, add courses, "
                "and inspect the GitHub JSON database."
            )

            expected_user = read_secret_safe("ADMIN_USERNAME", "admin")
            expected_pass = read_secret_safe("ADMIN_PASSWORD", "admin123")

            with st.form("admin_login_form"):
                admin_user = st.text_input("Admin Username", placeholder="admin")
                admin_pass = st.text_input(
                    "Admin Password",
                    type="password",
                    placeholder="Default demo password: admin123",
                )
                admin_submit = st.form_submit_button("🛡️ Open Admin Panel", type="primary")

            if admin_submit:
                if service.authenticate_admin(admin_user, admin_pass, expected_user, expected_pass):
                    st.session_state["auth_role"] = "admin"
                    st.session_state["auth_admin_user"] = admin_user.strip() or expected_user
                    st.rerun()
                else:
                    st.error("Invalid Admin username or password.")

            if expected_pass == "admin123":
                with st.expander("⚡ Quick Demo Admin Login (Default Credentials)", expanded=False):
                    st.caption("Default demo credentials: Username `admin` | Password `admin123`")
                    if st.button("Enter Admin Panel (Demo)", width="stretch"):
                        st.session_state["auth_role"] = "admin"
                        st.session_state["auth_admin_user"] = expected_user
                        st.rerun()


# ==============================================================================
# 2. STUDENT PORTAL UI (STRICTLY READ-ONLY PERSONAL ACADEMIC PORTAL)
# ==============================================================================


def render_student_sidebar(student: Student) -> str:
    """
    Render the Student-only sidebar with personal identity card and read-only views.
    """
    st.sidebar.title("🎓 Student Portal")
    st.sidebar.caption("Read-Only Academic Self-Service")

    # Compact student identity card inside sidebar.
    st.sidebar.info(
        f"**{student.name}**\n\n"
        f"Roll No: `{student.roll_no}`\n\n"
        f"Dept: {student.department}\n\n"
        f"Semester: **{student.semester}** | Status: `{student.status}`"
    )

    st.sidebar.divider()

    page = st.sidebar.radio(
        "My Academics",
        options=[
            "🏠 My Academic Overview",
            "📝 Subject Marks & Report Card",
            "📚 My Semester Courses",
            "🪪 My Profile & Standing",
        ],
    )

    st.sidebar.divider()
    if st.sidebar.button("🚪 Sign Out / Switch Role", width="stretch"):
        logout_user()
        st.rerun()

    return page


def render_student_overview(summary: Dict) -> None:
    """
    Student View 1: Personal CGPA, Percentage, Attendance Threshold Bar, and Marks Chart.
    """
    student: Student = summary["student"]
    att_delta: float = summary["attendance_delta"]

    st.title(f"👋 Welcome, {student.name}")
    st.caption(
        f"Roll Number: `{student.roll_no}` • {student.department} • Semester {student.semester}"
    )

    # Row of 4 personal academic KPI cards.
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("My CGPA (10.0)", f"{student.gpa:.2f}", help="Calculated as Percentage / 9.5 (capped at 10.0)")
    k2.metric("Overall Percentage", f"{student.percentage:.1f}%", f"Grade: {student.grade}")
    k3.metric(
        "My Attendance",
        f"{student.attendance:.1f}%",
        f"{att_delta:+.1f}% vs 75% min",
        delta_color="normal" if att_delta >= 0 else "inverse",
    )
    k4.metric(
        "Exam Eligibility",
        "Eligible ✅" if student.is_exam_eligible() else "Warning ⚠️",
        "Meets >= 75% rule" if student.is_exam_eligible() else "Below 75% rule",
        delta_color="normal" if student.is_exam_eligible() else "inverse",
    )

    st.divider()

    # Attendance Progress Tracker section.
    st.subheader("📅 Attendance Tracker (75% Minimum Requirement)")
    st.progress(min(1.0, max(0.0, student.attendance / 100.0)))
    if student.is_exam_eligible():
        st.success(
            f"Your attendance is **{student.attendance:.1f}%** — you are **{att_delta:.1f}%** "
            "above the 75.0% minimum required to sit for semester examinations."
        )
    else:
        st.error(
            f"Attendance Alert: Your attendance is **{student.attendance:.1f}%**, which is "
            f"**{abs(att_delta):.1f}%** below the 75.0% university requirement. Please contact your faculty advisor."
        )

    st.divider()

    # Subject-wise marks bar chart and strongest/focus highlights.
    col_chart, col_highlights = st.columns([1.6, 1])

    with col_chart:
        st.subheader("📊 Subject-Wise Marks Breakdown")
        if student.marks:
            marks_df = pd.DataFrame(
                {
                    "Subject": list(student.marks.keys()),
                    "Marks (/100)": list(student.marks.values()),
                }
            ).set_index("Subject")
            st.bar_chart(marks_df, color="#2563EB")
        else:
            st.info("Your subject marks have not been published yet.")

    with col_highlights:
        st.subheader("🏅 Subject Highlights")
        best = summary["best_subject"]
        lowest = summary["lowest_subject"]
        if best and lowest:
            st.success(f"**Top Scoring Subject:**\n\n{best[0]} — **{best[1]:.1f} / 100**")
            if lowest[1] < 60:
                st.warning(f"**Needs Focus:**\n\n{lowest[0]} — **{lowest[1]:.1f} / 100**")
            else:
                st.info(f"**Lowest Subject Score:**\n\n{lowest[0]} — **{lowest[1]:.1f} / 100**")
        st.metric(
            "Department Standing",
            f"#{summary['dept_rank']} of {summary['dept_total_students']}",
            f"Dept Avg CGPA: {summary['dept_avg_gpa']:.2f}",
        )


def render_student_report_card(service: StudentService, summary: Dict) -> None:
    """
    Student View 2: Subject-Wise Marks Table, Letter Grades, and Downloadable Report Card.
    """
    student: Student = summary["student"]
    subject_rows = summary["subject_rows"]

    st.title("📝 Subject Marks & Report Card")
    st.write("Detailed subject-by-subject scores, letter grades, and downloadable marksheet.")

    # Header summary strip.
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Subjects Graded", len(subject_rows))
    c2.metric("Overall Percentage", f"{student.percentage:.2f}%")
    c3.metric("CGPA", f"{student.gpa:.2f} / 10.0")
    c4.metric("Final Grade", student.grade)

    st.divider()

    if subject_rows:
        st.subheader("📋 Subject-Wise Performance")
        marks_df = pd.DataFrame(subject_rows)
        st.dataframe(marks_df, width="stretch", hide_index=True)

        csv_data = service.export_student_report_card_csv(student)
        st.download_button(
            label="⬇️ Download My Report Card (CSV)",
            data=csv_data,
            file_name=f"{student.roll_no}_report_card.csv",
            mime="text/csv",
        )
    else:
        st.info("No subject marks are recorded for your account yet.")

    with st.expander("📖 University Grading Scale Reference"):
        scale_df = pd.DataFrame(
            [
                {"Percentage Range": "90% – 100%", "Letter Grade": "O", "Description": "Outstanding"},
                {"Percentage Range": "80% – 89.9%", "Letter Grade": "A+", "Description": "Excellent"},
                {"Percentage Range": "70% – 79.9%", "Letter Grade": "A", "Description": "Very Good"},
                {"Percentage Range": "60% – 69.9%", "Letter Grade": "B+", "Description": "Good"},
                {"Percentage Range": "50% – 59.9%", "Letter Grade": "B", "Description": "Above Average"},
                {"Percentage Range": "40% – 49.9%", "Letter Grade": "C", "Description": "Pass"},
                {"Percentage Range": "Below 40%", "Letter Grade": "F", "Description": "Fail"},
            ]
        )
        st.dataframe(scale_df, width="stretch", hide_index=True)


def render_student_courses(summary: Dict) -> None:
    """
    Student View 3: Current Semester Courses & Department Curriculum.
    """
    student: Student = summary["student"]
    sem_courses = summary["semester_courses"]
    all_dept_courses = summary["all_dept_courses"]

    st.title("📚 My Semester Courses")
    st.write(
        f"Courses registered for **{student.department}** — **Semester {student.semester}**."
    )

    m1, m2 = st.columns(2)
    m1.metric("Current Semester Courses", len(sem_courses))
    m2.metric("Semester Credit Load", summary["total_semester_credits"])

    st.divider()
    st.subheader(f"Semester {student.semester} Subjects")
    if sem_courses:
        sem_df = pd.DataFrame(
            [
                {
                    "Course Code": c.course_code,
                    "Course Name": c.course_name,
                    "Credits": c.credits,
                }
                for c in sem_courses
            ]
        )
        st.dataframe(sem_df, width="stretch", hide_index=True)
    else:
        st.info(
            f"No catalog courses listed specifically for Semester {student.semester} in {student.department} yet."
        )

    st.divider()
    st.subheader(f"All Catalog Courses in {student.department}")
    if all_dept_courses:
        all_df = pd.DataFrame(
            [
                {
                    "Course Code": c.course_code,
                    "Course Name": c.course_name,
                    "Semester": c.semester,
                    "Credits": c.credits,
                }
                for c in all_dept_courses
            ]
        )
        st.dataframe(all_df, width="stretch", hide_index=True)
    else:
        st.info("No department courses found in catalog.")


def render_student_profile_and_standing(summary: Dict) -> None:
    """
    Student View 4: Personal Profile (Read-Only) and Anonymized Department Comparison.
    """
    student: Student = summary["student"]

    st.title("🪪 My Profile & Academic Standing")
    st.caption(
        "This view is read-only. To request corrections to your contact details, "
        "marks, or attendance, please contact the Department Admin."
    )

    col_profile, col_standing = st.columns([1.2, 1])

    with col_profile:
        st.subheader("Personal Details")
        st.markdown(f"**Full Name:** {student.name}")
        st.markdown(f"**Roll Number:** `{student.roll_no}`")
        st.markdown(f"**Department:** {student.department}")
        st.markdown(f"**Current Semester:** {student.semester}")
        st.markdown(f"**Enrollment Status:** `{student.status}`")
        st.markdown(f"**Email:** {student.email}")
        st.markdown(f"**Phone:** {student.phone}")
        if student.dob:
            st.markdown(f"**Date of Birth:** {student.dob}")
        if student.address:
            st.markdown(f"**Address:** {student.address}")
        st.caption(f"Last Updated (UTC): `{student.updated_at}`")

    with col_standing:
        st.subheader("Department Comparison (Anonymized)")
        gpa_diff = round(student.gpa - summary["dept_avg_gpa"], 2)
        st.metric(
            "My Rank in Department",
            f"#{summary['dept_rank']} of {summary['dept_total_students']}",
        )
        st.metric(
            "My CGPA vs. Department Average",
            f"{student.gpa:.2f}",
            f"{gpa_diff:+.2f} vs Dept Avg ({summary['dept_avg_gpa']:.2f})",
        )
        compare_df = pd.DataFrame(
            {
                "Metric": ["My CGPA", "Department Avg CGPA"],
                "GPA": [student.gpa, summary["dept_avg_gpa"]],
            }
        ).set_index("Metric")
        st.bar_chart(compare_df, color="#10B981")


def render_student_portal(service: StudentService, roll_no: str) -> None:
    """
    Main dispatcher for the Student Panel.
    """
    try:
        summary = service.get_student_academic_summary(roll_no)
    except KeyError:
        st.error("Your student record is no longer available. Please sign in again.")
        logout_user()
        return

    student: Student = summary["student"]
    selected_page = render_student_sidebar(student)

    if selected_page == "🏠 My Academic Overview":
        render_student_overview(summary)
    elif selected_page == "📝 Subject Marks & Report Card":
        render_student_report_card(service, summary)
    elif selected_page == "📚 My Semester Courses":
        render_student_courses(summary)
    elif selected_page == "🪪 My Profile & Standing":
        render_student_profile_and_standing(summary)


# ==============================================================================
# 3. ADMIN / FACULTY PANEL UI (FULL CRUD, ANALYTICS & GITHUB DB CONTROLS)
# ==============================================================================


def render_admin_sidebar(db: GitHubJSONDatabase) -> str:
    """
    Render the Admin navigation sidebar, database mode badge, and GitHub DB settings.
    """
    st.sidebar.title("🛡️ Admin Control Panel")
    admin_user = st.session_state.get("auth_admin_user", "admin")
    st.sidebar.caption(f"Signed in as `{admin_user}` • Full CRUD Access")

    # Display active storage backend clearly for live demos and evaluation.
    if db.is_github_configured:
        st.sidebar.success(f"DB Mode: **GitHub Cloud API**\n\n`{db.github_repo}`")
    else:
        st.sidebar.info("DB Mode: **Local JSON (`data/`)**\n\nGit-synced repository storage")

    st.sidebar.divider()

    # Admin-only full management navigation.
    page = st.sidebar.radio(
        "Admin Navigation",
        options=[
            "📊 Dashboard & Analytics",
            "📋 Student Directory",
            "➕ Enroll Student",
            "✏️ Update / Marks & Attendance",
            "📚 Courses Catalog",
            "🗄️ GitHub DB & Audit Log",
        ],
    )

    st.sidebar.divider()

    # Optional GitHub Cloud DB credentials panel for switching to live API commits.
    with st.sidebar.expander("⚙️ GitHub DB Connection", expanded=False):
        repo_input = st.text_input(
            "GitHub Repo (owner/repo)",
            value=st.session_state.get("cfg_repo", read_secret_safe("GITHUB_REPO", DEFAULT_GITHUB_REPO)),
            help="Repository containing the data/*.json database files.",
        )
        branch_input = st.text_input(
            "Branch",
            value=st.session_state.get("cfg_branch", read_secret_safe("GITHUB_BRANCH", "main")),
        )
        token_input = st.text_input(
            "GitHub Token (PAT)",
            value=st.session_state.get("cfg_token", read_secret_safe("GITHUB_TOKEN", "")),
            type="password",
            help="Leave blank to run using local data/*.json files.",
        )

        col_apply, col_test = st.columns(2)
        if col_apply.button("Apply", width="stretch"):
            st.session_state["cfg_repo"] = repo_input.strip()
            st.session_state["cfg_branch"] = branch_input.strip() or "main"
            st.session_state["cfg_token"] = token_input.strip()
            st.rerun()

        if col_test.button("Test API", width="stretch"):
            probe_db = GitHubJSONDatabase(
                github_repo=repo_input.strip(),
                github_token=token_input.strip(),
                branch=branch_input.strip() or "main",
            )
            ok, msg = probe_db.test_github_connection()
            if ok:
                st.success(msg)
            else:
                st.warning(msg)

    st.sidebar.divider()
    if st.sidebar.button("🚪 Sign Out / Switch Role", width="stretch"):
        logout_user()
        st.rerun()

    return page


def render_dashboard(service: StudentService) -> None:
    """
    Admin View 1: Institution-Wide Academic KPIs, Department Charts, & Attendance Alerts.
    """
    st.title("📊 Academic Dashboard & Analytics")
    st.write(
        "Institution-wide overview of enrolled students, GPA performance, attendance "
        "eligibility, and department distribution."
    )

    metrics = service.compute_dashboard_metrics()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Students", metrics["total_students"])
    c2.metric("Active Enrollment", metrics["active_students"])
    c3.metric("Average GPA (10.0)", f"{metrics['avg_gpa']:.2f}")
    c4.metric("Average Attendance", f"{metrics['avg_attendance']:.1f}%")

    st.divider()

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.subheader("Students by Department")
        if metrics["department_counts"]:
            dept_df = pd.DataFrame(
                {
                    "Department": list(metrics["department_counts"].keys()),
                    "Students": list(metrics["department_counts"].values()),
                }
            ).set_index("Department")
            st.bar_chart(dept_df, color="#2563EB")
        else:
            st.info("No student records available yet.")

    with chart_col2:
        st.subheader("Average GPA by Department")
        if metrics["department_avg_gpa"]:
            gpa_df = pd.DataFrame(
                {
                    "Department": list(metrics["department_avg_gpa"].keys()),
                    "Average GPA": list(metrics["department_avg_gpa"].values()),
                }
            ).set_index("Department")
            st.bar_chart(gpa_df, color="#0EA5E9")
        else:
            st.info("Add subject marks to compute department GPA averages.")

    st.divider()

    bottom_col1, bottom_col2 = st.columns(2)

    with bottom_col1:
        st.subheader("Grade Distribution")
        if metrics["grade_distribution"]:
            grade_order = ["O", "A+", "A", "B+", "B", "C", "F", "N/A"]
            ordered_grades = {
                g: metrics["grade_distribution"][g]
                for g in grade_order
                if g in metrics["grade_distribution"]
            }
            grade_df = pd.DataFrame(
                {"Grade": list(ordered_grades.keys()), "Count": list(ordered_grades.values())}
            ).set_index("Grade")
            st.bar_chart(grade_df, color="#10B981")

    with bottom_col2:
        st.subheader("⚠️ Attendance Shortage (< 75%)")
        low_att = metrics["low_attendance_students"]
        if low_att:
            st.warning(
                f"{len(low_att)} student(s) currently below the 75% minimum "
                "attendance threshold required for semester exams."
            )
            shortage_df = pd.DataFrame(
                [
                    {
                        "Roll No": s.roll_no,
                        "Name": s.name,
                        "Department": s.department,
                        "Attendance (%)": s.attendance,
                    }
                    for s in low_att
                ]
            )
            st.dataframe(shortage_df, width="stretch", hide_index=True)
        else:
            st.success("All students meet the 75% minimum attendance requirement!")


def render_directory(service: StudentService) -> None:
    """
    Admin View 2: Searchable & Filterable Student Directory with Profile Inspector.
    """
    st.title("📋 Student Directory")
    st.write("Search, filter, inspect individual report cards, and export CSV records.")

    all_students = service.list_students()
    departments_present = sorted({s.department for s in all_students})

    f1, f2, f3, f4 = st.columns([2, 1.5, 1, 1])
    search_query = f1.text_input("Search", placeholder="Roll No, Name, or Email...")
    dept_filter = f2.selectbox("Department", options=["All"] + departments_present)
    sem_filter = f3.selectbox("Semester", options=["All"] + [str(i) for i in range(1, 9)])
    status_filter = f4.selectbox("Status", options=["All"] + list(VALID_STATUSES))

    filtered = service.search_students(
        query=search_query,
        department=dept_filter,
        semester=sem_filter,
        status=status_filter,
    )

    st.caption(f"Showing **{len(filtered)}** of **{len(all_students)}** student records.")

    if not filtered:
        st.info("No students match your current filter criteria.")
        return

    table_rows = [
        {
            "Roll No": s.roll_no,
            "Name": s.name,
            "Department": s.department,
            "Sem": s.semester,
            "Attendance %": s.attendance,
            "Percentage %": s.percentage,
            "GPA": s.gpa,
            "Grade": s.grade,
            "Status": s.status,
            "Eligible": "✅ Yes" if s.is_exam_eligible() else "⚠️ No",
        }
        for s in filtered
    ]
    df = pd.DataFrame(table_rows)
    st.dataframe(df, width="stretch", hide_index=True)

    csv_payload = service.export_students_csv(filtered)
    st.download_button(
        label="⬇️ Export Filtered Students as CSV",
        data=csv_payload,
        file_name="students_export.csv",
        mime="text/csv",
    )

    st.divider()

    st.subheader("🪪 Student Profile & Subject Report Card")
    selected_roll = st.selectbox(
        "Select a student to inspect full profile:",
        options=[s.roll_no for s in filtered],
        format_func=lambda r: next(f"{s.roll_no} — {s.name}" for s in filtered if s.roll_no == r),
    )

    chosen = next(s for s in filtered if s.roll_no == selected_roll)

    info_col, marks_col = st.columns([1.2, 1])
    with info_col:
        st.markdown(f"**Full Name:** {chosen.name}")
        st.markdown(f"**Roll Number:** `{chosen.roll_no}`")
        st.markdown(f"**Department:** {chosen.department}")
        st.markdown(f"**Semester:** {chosen.semester} | **Status:** `{chosen.status}`")
        st.markdown(f"**Email:** {chosen.email}")
        st.markdown(f"**Phone:** {chosen.phone}")
        if chosen.dob:
            st.markdown(f"**Date of Birth:** {chosen.dob}")
        if chosen.address:
            st.markdown(f"**Address:** {chosen.address}")
        eligibility_txt = "Eligible (>= 75%)" if chosen.is_exam_eligible() else "Detained / Warning (< 75%)"
        st.markdown(f"**Attendance:** {chosen.attendance}% — *{eligibility_txt}*")

    with marks_col:
        st.markdown(f"**Overall:** `{chosen.percentage}%` | **GPA:** `{chosen.gpa}/10` | **Grade:** `{chosen.grade}`")
        if chosen.marks:
            marks_df = pd.DataFrame(
                [
                    {"Subject": subj, "Marks (/100)": score}
                    for subj, score in chosen.marks.items()
                ]
            )
            st.dataframe(marks_df, width="stretch", hide_index=True)
        else:
            st.info("No subject marks recorded yet.")


def render_enroll_student(service: StudentService) -> None:
    """
    Admin View 3: New Student Admission & Enrollment Form (with Student Passcode).
    """
    st.title("➕ Enroll New Student")
    st.write(
        "Register a new student record. Percentage, 10-point GPA, and Letter Grade "
        "are computed automatically from subject marks and committed to the database."
    )

    with st.form("enroll_student_form", clear_on_submit=False):
        col1, col2 = st.columns(2)
        roll_no = col1.text_input("Roll Number *", placeholder="e.g., CS2025009")
        name = col2.text_input("Full Name *", placeholder="e.g., Diya Verma")

        col3, col4 = st.columns(2)
        email = col3.text_input("Email Address *", placeholder="e.g., diya.verma@college.edu")
        phone = col4.text_input("Phone Number *", placeholder="e.g., 9876543219")

        col5, col6, col7 = st.columns([2, 1, 1])
        department = col5.selectbox("Department *", options=list(DEFAULT_DEPARTMENTS))
        semester = col6.number_input("Semester *", min_value=1, max_value=8, value=1, step=1)
        status = col7.selectbox("Status", options=list(VALID_STATUSES), index=0)

        col8, col9, col10, col11 = st.columns([1.2, 1, 1.3, 1])
        attendance = col8.slider("Attendance (%)", min_value=0.0, max_value=100.0, value=90.0, step=0.5)
        dob_value = col9.date_input("Date of Birth", value=date(2005, 1, 15))
        address = col10.text_input("City / Address", placeholder="e.g., Lucknow, UP")
        passcode = col11.text_input("Student Portal Passcode *", value="1234", help="Min 4 characters")

        default_marks_text = (
            "Data Structures: 85\n"
            "Database Systems: 88\n"
            "Python Programming: 92\n"
            "Operating Systems: 84"
        )
        marks_text = st.text_area(
            "Subject Marks (one per line as `Subject: Score`)",
            value=default_marks_text,
            height=120,
        )

        submitted = st.form_submit_button("✅ Enroll Student", type="primary")

    if submitted:
        try:
            parsed_marks = parse_marks_rows(marks_text)
            new_student = Student(
                roll_no=roll_no,
                name=name,
                email=email,
                phone=phone,
                department=department,
                semester=int(semester),
                attendance=float(attendance),
                marks=parsed_marks,
                status=status,
                dob=dob_value.isoformat(),
                address=address.strip(),
                passcode=passcode,
            )
            result_msg = service.add_student(new_student)
            st.success(
                f"Enrolled **{new_student.name}** (`{new_student.roll_no}`) — "
                f"GPA: **{new_student.gpa}**, Grade: **{new_student.grade}**. ({result_msg})"
            )
        except (ValueError, GitHubDatabaseError) as exc:
            st.error(f"Could not enroll student: {exc}")


def render_update_student(service: StudentService) -> None:
    """
    Admin View 4: Update Student Profile, Marks & Attendance, Passcode, or Delete Record.
    """
    st.title("✏️ Update Student, Marks & Attendance")
    st.write("Select an existing student to edit profile details, update marks, or remove their record.")

    students = service.list_students()
    if not students:
        st.info("No students found in the database. Enroll a student first.")
        return

    selected_roll = st.selectbox(
        "Choose Student by Roll Number",
        options=[s.roll_no for s in students],
        format_func=lambda r: next(f"{s.roll_no} — {s.name} ({s.department})" for s in students if s.roll_no == r),
    )

    current = next(s for s in students if s.roll_no == selected_roll)

    tab_edit, tab_delete = st.tabs(["📝 Edit Profile & Marks", "🗑️ Delete Student"])

    with tab_edit:
        with st.form(f"edit_form_{current.roll_no}"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Full Name", value=current.name)
            email = c2.text_input("Email", value=current.email)

            c3, c4, c5 = st.columns([1.2, 2, 1])
            phone = c3.text_input("Phone", value=current.phone)
            dept_options = list(DEFAULT_DEPARTMENTS)
            if current.department not in dept_options:
                dept_options.append(current.department)
            department = c4.selectbox(
                "Department",
                options=dept_options,
                index=dept_options.index(current.department),
            )
            semester = c5.number_input(
                "Semester", min_value=1, max_value=8, value=int(current.semester), step=1
            )

            c6, c7, c8, c9 = st.columns([1.2, 1, 1.2, 1])
            attendance = c6.slider(
                "Attendance (%)",
                min_value=0.0,
                max_value=100.0,
                value=float(current.attendance),
                step=0.5,
            )
            status = c7.selectbox(
                "Enrollment Status",
                options=list(VALID_STATUSES),
                index=list(VALID_STATUSES).index(current.status),
            )
            address = c8.text_input("City / Address", value=current.address)
            passcode = c9.text_input("Portal Passcode", value=current.passcode)

            marks_text = st.text_area(
                "Subject Marks (`Subject: Score` per line)",
                value=format_marks_rows(current.marks),
                height=130,
            )

            save_clicked = st.form_submit_button("💾 Save Changes", type="primary")

        if save_clicked:
            try:
                parsed_marks = parse_marks_rows(marks_text)
                updated = Student(
                    roll_no=current.roll_no,
                    name=name,
                    email=email,
                    phone=phone,
                    department=department,
                    semester=int(semester),
                    attendance=float(attendance),
                    marks=parsed_marks,
                    status=status,
                    dob=current.dob,
                    address=address.strip(),
                    passcode=passcode,
                    created_at=current.created_at,
                )
                msg = service.update_student(updated)
                st.success(
                    f"Updated **{updated.name}** (`{updated.roll_no}`) — "
                    f"New GPA: **{updated.gpa}**, Grade: **{updated.grade}**. ({msg})"
                )
            except (ValueError, KeyError, GitHubDatabaseError) as exc:
                st.error(f"Update failed: {exc}")

    with tab_delete:
        st.warning(
            f"You are about to permanently delete **{current.name}** (`{current.roll_no}`). "
            "This action removes the record from `students.json` and logs the deletion."
        )
        confirm_text = st.text_input(
            f"Type `{current.roll_no}` to confirm deletion:",
            key=f"confirm_del_{current.roll_no}",
        )
        if st.button("🗑️ Confirm Delete Student", type="secondary"):
            if confirm_text.strip().upper() != current.roll_no:
                st.error(f"Confirmation text did not match '{current.roll_no}'.")
            else:
                try:
                    msg = service.delete_student(current.roll_no)
                    st.success(f"Deleted `{current.roll_no}`. ({msg})")
                    st.rerun()
                except (KeyError, GitHubDatabaseError) as exc:
                    st.error(f"Deletion failed: {exc}")


def render_courses(service: StudentService) -> None:
    """
    Admin View 5: Department Courses Catalog Viewer & Creation Form.
    """
    st.title("📚 Courses Catalog")
    st.write("Browse academic subjects stored in `data/courses.json` or register a new course.")

    courses = service.list_courses()
    if courses:
        courses_df = pd.DataFrame(
            [
                {
                    "Course Code": c.course_code,
                    "Course Name": c.course_name,
                    "Department": c.department,
                    "Semester": c.semester,
                    "Credits": c.credits,
                }
                for c in courses
            ]
        )
        st.dataframe(courses_df, width="stretch", hide_index=True)
    else:
        st.info("No courses defined yet.")

    st.divider()
    st.subheader("➕ Add New Course")
    with st.form("add_course_form"):
        c1, c2 = st.columns(2)
        code = c1.text_input("Course Code *", placeholder="e.g., CS504")
        cname = c2.text_input("Course Name *", placeholder="e.g., Computer Networks")

        c3, c4, c5 = st.columns([2, 1, 1])
        dept = c3.selectbox("Department", options=list(DEFAULT_DEPARTMENTS))
        sem = c4.number_input("Semester", min_value=1, max_value=8, value=5, step=1)
        credits = c5.number_input("Credits", min_value=1, max_value=6, value=4, step=1)

        submitted = st.form_submit_button("Add Course", type="primary")

    if submitted:
        try:
            course = Course(
                course_code=code,
                course_name=cname,
                department=dept,
                semester=int(sem),
                credits=int(credits),
            )
            msg = service.add_course(course)
            st.success(f"Added course `{course.course_code}` ({course.course_name}). {msg}")
        except (ValueError, GitHubDatabaseError) as exc:
            st.error(f"Could not add course: {exc}")


def render_github_db_and_audit(db: GitHubJSONDatabase, service: StudentService) -> None:
    """
    Admin View 6: GitHub Database Inspector, Commit History, & Audit Log.
    """
    st.title("🗄️ GitHub Database & Audit Trail")
    st.write(
        "Inspect the JSON tables stored in the repository, view CRUD audit logs, "
        "and verify live GitHub REST API connectivity."
    )

    col_status, col_actions = st.columns([2, 1])
    with col_status:
        st.markdown(f"**Active Backend:** `{db.active_mode}`")
        st.markdown(f"**Target Repository:** `{db.github_repo or 'Not set'}` (branch `{db.branch}`)")
        st.markdown(f"**Local Mirror Directory:** `{db.local_data_dir}`")

    with col_actions:
        if st.button("🔌 Test GitHub API Connection", width="stretch"):
            ok, msg = db.test_github_connection()
            if ok:
                st.success(msg)
            else:
                st.warning(msg)

    st.divider()

    st.subheader("📜 CRUD Audit Log (`data/audit_log.json`)")
    logs = service.list_audit_logs(limit=30)
    if logs:
        logs_df = pd.DataFrame(
            [
                {
                    "Timestamp (UTC)": entry.timestamp,
                    "Action": entry.action,
                    "Roll / Code": entry.roll_no,
                    "Details": entry.details,
                    "Backend": entry.backend,
                }
                for entry in logs
            ]
        )
        st.dataframe(logs_df, width="stretch", hide_index=True)
    else:
        st.info("No audit entries recorded yet.")

    st.divider()

    st.subheader("🌿 Recent GitHub Database Commits")
    commits = db.fetch_recent_commits(limit=8)
    if commits:
        st.dataframe(pd.DataFrame(commits), width="stretch", hide_index=True)
    else:
        st.info(
            "No remote GitHub commits fetched yet (either the repository has not been "
            "pushed or GitHub API rate/network access is unavailable)."
        )

    st.divider()

    st.subheader("🔍 Raw JSON Table Inspector")
    table_choice = st.selectbox(
        "Choose JSON table to inspect",
        options=["students.json", "courses.json", "audit_log.json"],
    )
    raw_json = db.read_table(table_choice, default=[])
    st.code(json.dumps(raw_json, indent=2), language="json")


def render_admin_portal(db: GitHubJSONDatabase, service: StudentService) -> None:
    """
    Main dispatcher for the Admin / Faculty Control Panel.
    """
    selected_page = render_admin_sidebar(db)

    if selected_page == "📊 Dashboard & Analytics":
        render_dashboard(service)
    elif selected_page == "📋 Student Directory":
        render_directory(service)
    elif selected_page == "➕ Enroll Student":
        render_enroll_student(service)
    elif selected_page == "✏️ Update / Marks & Attendance":
        render_update_student(service)
    elif selected_page == "📚 Courses Catalog":
        render_courses(service)
    elif selected_page == "🗄️ GitHub DB & Audit Log":
        render_github_db_and_audit(db, service)


# ==============================================================================
# 4. APPLICATION ENTRY POINT
# ==============================================================================


def main() -> None:
    """
    Configure the Streamlit page and route based on authenticated role (`student` vs `admin`).
    """
    # Must be the very first Streamlit command called in the script.
    st.set_page_config(
        page_title="Student Management System | Student & Admin Portals",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    db, service = init_service()
    role = st.session_state.get("auth_role")

    if role == "student":
        roll_no = st.session_state.get("auth_student_roll", "")
        render_student_portal(service, roll_no)
    elif role == "admin":
        render_admin_portal(db, service)
    else:
        render_portal_login(service)


# Execute `main()` when run via `streamlit run app.py` or Stlite in the browser.
if __name__ == "__main__":
    main()
