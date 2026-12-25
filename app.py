"""
Student Management System — Main Streamlit Web Application (`app.py`)
===================================================================

Paragraph Overview:
This module serves as the pure-Python presentation layer (UI) of the Student
Management System, built using Streamlit. It connects directly to the
`StudentService` controller (`src/student_service.py`), which in turn persists
records to a GitHub repository via `GitHubJSONDatabase` (`src/github_db.py`).

Because Streamlit renders standard Python widgets directly into an interactive
web interface, zero HTML, CSS, or JavaScript files are required—keeping the
entire codebase 100% Python. The application is organized into six dedicated
views selectable from the sidebar:
1. Dashboard & Analytics: Real-time KPIs, department distribution, GPA charts,
   and low-attendance (<75%) exam eligibility alerts.
2. Student Directory: Search, multi-criteria filtering, detailed student profile
   inspector, and one-click CSV report download.
3. Enroll Student: Validated admission form supporting up to 5 subject scores
   with automatic Percentage, 10-point GPA, and Letter Grade calculation.
4. Update / Marks & Attendance: Edit student details, update subject marks or
   attendance, or safely delete a student record with confirmation.
5. Courses Catalog: View and add department-wise semester courses.
6. GitHub DB & Audit Log: Inspect live GitHub Cloud DB connection status,
   recent Git commits, raw JSON tables, and the full CRUD audit trail.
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


# Default repository slug used as a helpful placeholder in the sidebar config.
DEFAULT_GITHUB_REPO = "sundaramtiwari26/student-management-system"


def read_secret_safe(key: str, default: str = "") -> str:
    """
    Safely read a configuration value from Streamlit secrets or environment variables.

    Paragraph Explanation:
    When running locally without `.streamlit/secrets.toml`, accessing `st.secrets`
    raises a `StreamlitSecretNotFoundError` (or `FileNotFoundError`). Wrapping
    that lookup inside a try/except block allows the app to fall back smoothly
    to OS environment variables (`os.getenv`) and finally to a safe default.
    """
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        # Ignore missing secrets.toml file during local execution.
        pass
    return os.getenv(key, default).strip()


def parse_marks_rows(raw_text: str) -> Dict[str, float]:
    """
    Parse multi-line `Subject: Score` text input into a validated dictionary.

    Example input:
        Data Structures: 88
        Operating Systems: 91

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
    Construct the `GitHubJSONDatabase` and `StudentService` using sidebar/env config.

    Paragraph Explanation:
    Session state stores any GitHub repo/token entered interactively in the
    sidebar during the session. If empty, values default to `st.secrets` or
    environment variables (`GITHUB_REPO`, `GITHUB_TOKEN`, `GITHUB_BRANCH`).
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


def render_sidebar(db: GitHubJSONDatabase) -> str:
    """
    Render the navigation sidebar, database mode badge, and GitHub DB settings.

    Returns:
        str: The currently selected page label.
    """
    st.sidebar.title("🎓 Student Management")
    st.sidebar.caption("Pure Python • Streamlit • GitHub JSON DB")

    # Display active storage backend clearly for live demos and evaluation.
    if db.is_github_configured:
        st.sidebar.success(f"DB Mode: **GitHub Cloud API**\n\n`{db.github_repo}`")
    else:
        st.sidebar.info("DB Mode: **Local JSON (`data/`)**\n\nGit-synced repository storage")

    st.sidebar.divider()

    # Primary page selector.
    page = st.sidebar.radio(
        "Navigation",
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

    return page


def render_dashboard(service: StudentService) -> None:
    """
    Render Page 1: Academic KPIs, Department Charts, and Attendance Alerts.
    """
    st.title("📊 Academic Dashboard & Analytics")
    st.write(
        "Real-time overview of enrolled students, GPA performance, attendance "
        "eligibility, and department distribution."
    )

    metrics = service.compute_dashboard_metrics()

    # Row of 4 headline KPI metric cards.
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Students", metrics["total_students"])
    c2.metric("Active Enrollment", metrics["active_students"])
    c3.metric("Average GPA (10.0)", f"{metrics['avg_gpa']:.2f}")
    c4.metric("Average Attendance", f"{metrics['avg_attendance']:.1f}%")

    st.divider()

    # Two-column visual charts using native Streamlit bar charts.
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

    # Grade distribution and exam attendance eligibility side by side.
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
    Render Page 2: Searchable & Filterable Student Directory with Profile Inspector.
    """
    st.title("📋 Student Directory")
    st.write("Search, filter, inspect individual report cards, and export CSV records.")

    all_students = service.list_students()
    departments_present = sorted({s.department for s in all_students})

    # Search & filter toolbar.
    f1, f2, f3, f4 = st.columns([2, 1.5, 1, 1])
    search_query = f1.text_input(
        "Search",
        placeholder="Roll No, Name, or Email...",
    )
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

    # Build clean DataFrame for tabular presentation.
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

    # CSV download button for filtered students.
    csv_payload = service.export_students_csv(filtered)
    st.download_button(
        label="⬇️ Export Filtered Students as CSV",
        data=csv_payload,
        file_name="students_export.csv",
        mime="text/csv",
    )

    st.divider()

    # Detailed Student Profile & Report Card Inspector.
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
    Render Page 3: New Student Admission & Enrollment Form.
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

        col8, col9, col10 = st.columns([1, 1, 1.5])
        attendance = col8.slider("Attendance (%)", min_value=0.0, max_value=100.0, value=90.0, step=0.5)
        dob_value = col9.date_input("Date of Birth", value=date(2005, 1, 15))
        address = col10.text_input("City / Address", placeholder="e.g., Lucknow, UP")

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
    Render Page 4: Update Student Profile, Marks & Attendance, or Delete Record.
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

    # Tabs separate profile editing from deletion for safety.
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

            c6, c7, c8 = st.columns(3)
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
    Render Page 5: Department Courses Catalog Viewer & Creation Form.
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
    Render Page 6: GitHub Database Inspector, Commit History, & Audit Log.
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

    # Audit log table from data/audit_log.json.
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

    # Recent GitHub commits touching data/ (fetched via GitHub REST API if repo exists).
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

    # Raw JSON inspector so evaluators can verify the exact JSON database structure.
    st.subheader("🔍 Raw JSON Table Inspector")
    table_choice = st.selectbox(
        "Choose JSON table to inspect",
        options=["students.json", "courses.json", "audit_log.json"],
    )
    raw_json = db.read_table(table_choice, default=[])
    st.code(json.dumps(raw_json, indent=2), language="json")


def main() -> None:
    """
    Application entry point configuring the page and routing to the selected view.
    """
    # Must be the very first Streamlit command called in the script.
    st.set_page_config(
        page_title="Student Management System | Python + GitHub DB",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    db, service = init_service()
    selected_page = render_sidebar(db)

    # Dispatch to the chosen page handler.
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


# Execute `main()` when run via `streamlit run app.py`.
if __name__ == "__main__":
    main()
