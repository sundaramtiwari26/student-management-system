# 📖 Code Review & Viva Walkthrough Guide (Line & Paragraph Explanation)

This guide explains every Python file in the **Student Management System** paragraph by paragraph and highlights key lines so you can confidently review the codebase and answer faculty viva questions during your college submission.

---

## 1. Architecture Overview (Three-Layer Pure Python Design)

| Layer | File | Responsibility |
|---|---|---|
| **Presentation (UI)** | `app.py` | Renders the 6-page web dashboard using Streamlit widgets; handles user input and displays KPIs, charts, and tables. |
| **Business / Service** | `src/student_service.py` | Enforces unique Roll Numbers, computes dashboard analytics, filters records, exports CSV, and writes audit logs. |
| **Domain Models** | `src/models.py` | Defines `Student`, `Course`, and `AuditEntry` dataclasses, input validation regexes, and the 10-point GPA/Grade calculator. |
| **Database (Persistence)** | `src/github_db.py` | Dual-mode JSON storage engine using the **GitHub REST v3 Contents API** (cloud commits) with automatic **Local JSON** fallback. |

---

## 2. File-by-File Paragraph & Line Review

### A. `src/models.py` — Data Models, Validation & Grading Rules

- **Paragraph 1 (Imports & Constants — Lines 18–45):**
  Uses Python's built-in `dataclasses`, `datetime`, and `re` modules—no third-party dependencies. Defines compiled regex constants `EMAIL_REGEX` and `PHONE_REGEX` plus `VALID_STATUSES` and `DEFAULT_DEPARTMENTS` so validation rules live in one central place.
- **Paragraph 2 (`utc_now_iso` & `calculate_academic_metrics` — Lines 48–104):**
  `utc_now_iso()` generates consistent UTC timestamps for audit trails. `calculate_academic_metrics(marks)` takes a `{subject: score}` dictionary, checks every score is within `0–100`, calculates the arithmetic mean percentage, converts it to a 10-point GPA (`min(10.0, avg_percentage / 9.5)`), and maps it to university letter grades (`O`, `A+`, `A`, `B+`, `B`, `C`, `F`).
- **Paragraph 3 (`Student` Dataclass — Lines 107–215):**
  - `__post_init__`: Automatically strips whitespace, uppercases `roll_no`, lowercases `email`, runs `self.validate()`, and calls `self.recalculate_performance()`. This guarantees you can never instantiate an invalid or out-of-sync `Student` object.
  - `is_exam_eligible(min_attendance=75.0)`: Implements the standard college 75% attendance rule.
  - `to_dict()` / `from_dict()`: Cleanly converts between Python objects and JSON-serializable dictionaries.
- **Paragraph 4 (`Course` & `AuditEntry` — Lines 218–278):**
  `Course` validates department subjects (`semester` 1–8, `credits` 1–6). `AuditEntry` records every database mutation (`CREATE`, `UPDATE`, `DELETE`, `COURSE_ADD`).

---

### B. `src/github_db.py` — GitHub Repository as a JSON Database

- **Paragraph 1 (Dual-Mode Strategy — Class `GitHubJSONDatabase`):**
  Explains why the system supports both **GitHub Cloud DB Mode** (when `GITHUB_REPO` + `GITHUB_TOKEN` are provided) and **Local JSON DB Mode** (fallback to `data/*.json` when offline or unconfigured).
- **Paragraph 2 (Reading from GitHub — `_github_get_file`):**
  1. Sends an authenticated `GET` request to `https://api.github.com/repos/{owner}/{repo}/contents/data/{filename}?ref={branch}`.
  2. GitHub returns the file content encoded in **Base64** along with the file's Git blob **`sha`**.
  3. Decodes Base64 → UTF-8 text → `json.loads()` to return Python lists/dicts. If HTTP `404` occurs (new file), returns `([], None)`.
- **Paragraph 3 (Writing to GitHub with Optimistic Concurrency — `_github_put_file`):**
  1. Fetches the current `sha` of the remote file if not already known.
  2. Serializes the Python list/dict with `json.dumps(..., indent=2)` and encodes it to Base64.
  3. Sends an HTTP `PUT` request containing `message`, `content`, `branch`, and `sha`.
  4. **Why `sha` matters:** If another user modified `students.json` concurrently, GitHub rejects a stale `sha` with HTTP `409 Conflict`, preventing silent data loss!
- **Paragraph 4 (Atomic Local Mirroring — `_write_local_file`):**
  Writes JSON to a temporary `.tmp` file first and calls `tmp_file.replace(local_file)` so a crash mid-write never corrupts `students.json`.

---

### C. `src/student_service.py` — Controller & Business Logic

- **Paragraph 1 (`list_students` & `get_student`):**
  Reads `students.json`, hydrates `Student` objects via `Student.from_dict()`, and sorts records ascending by `roll_no`.
- **Paragraph 2 (`add_student`, `update_student`, `delete_student`):**
  - `add_student`: Rejects duplicate `roll_no` (primary key enforcement), sets `created_at`/`updated_at`, writes `students.json` with a descriptive Git commit message (`feat(db): enroll student ...`), and appends a `CREATE` entry to `audit_log.json`.
  - `update_student`: Preserves original `created_at`, recalculates GPA/grade, writes updated JSON, and logs `UPDATE`.
  - `delete_student`: Filters out the target `roll_no`, writes remaining records, and logs `DELETE`.
- **Paragraph 3 (`search_students`, `compute_dashboard_metrics`, `export_students_csv`):**
  - `search_students`: Combines free-text substring search (Roll No, Name, Email, Department) with dropdown filters (Department, Semester, Status).
  - `compute_dashboard_metrics`: Calculates total students, active students, average GPA, average attendance, low-attendance students (`<75%`), department counts, and grade distribution.
  - `export_students_csv`: Uses Python's `csv` + `io.StringIO` in memory (no temporary files needed) to produce downloadable CSV reports.

---

### D. `app.py` — Role-Based Dual-Portal Presentation Layer

- **Paragraph 1 (`read_secret_safe`, `init_service`, `render_portal_login`):**
  Safely checks `st.secrets` and environment variables (`os.getenv`), and presents a two-tab Portal Login screen separating Student login (Roll No + Passcode) from Admin/Faculty login (`admin` + password).
- **Paragraph 2 (`render_student_portal` — Read-Only Student UI):**
  Dispatches 4 student-only views (`render_student_overview`, `render_student_report_card`, `render_student_courses`, `render_student_profile_and_standing`) powered by `StudentService.get_student_academic_summary()`. Students can inspect only their own attendance vs. the 75% rule, CGPA, subject-wise marks & letter grades, semester courses, and anonymized department rank—with zero edit/delete controls or access to other students' records.
- **Paragraph 3 (`render_admin_portal` — Management UI):**
  Dispatches 6 admin views (`render_dashboard`, `render_directory`, `render_enroll_student`, `render_update_student`, `render_courses`, `render_github_db_and_audit`) plus the `⚙️ GitHub DB Connection` sidebar panel.
- **Line Highlight (`st.set_page_config`):**
  Called first inside `main()` to configure wide layout and page title, adhering to Streamlit's execution lifecycle.

---

## 3. Probable College Viva Questions & Answers

1. **Q: How can GitHub work as a database without SQL?**
   **A:** We store structured records as JSON files (`students.json`, `courses.json`, `audit_log.json`) in the `data/` directory of a GitHub repository and read/update them using GitHub's REST v3 Contents API (`GET` and `PUT`). Every write becomes a versioned Git commit.
2. **Q: How do you prevent two users from overwriting each other's edits on GitHub?**
   **A:** GitHub's Contents API uses **optimistic concurrency control** via the file's Git blob `sha`. Before committing an update (`PUT`), `src/github_db.py` sends the latest `sha`; if the remote file changed in between, GitHub rejects the stale write instead of overwriting data.
3. **Q: How are the Student Panel and Admin Panel separated?**
   **A:** Authentication sets `st.session_state["auth_role"]` (`"student"` or `"admin"`). `main()` routes `"student"` sessions strictly to `render_student_portal()` (4 read-only personal views) and `"admin"` sessions to `render_admin_portal()` (6 full CRUD & DB management views). `get_student_academic_summary()` also computes department rank and averages anonymously without returning any classmate PII.
4. **Q: How does the Python app run directly on GitHub Pages without a backend server?**
   **A:** `index.html` uses `@stlite/browser` (Pyodide WebAssembly) to run `app.py` and `src/*.py` directly inside the user's browser, with `.nojekyll` ensuring GitHub Pages serves `src/__init__.py` and `pyodide-http` patching `requests` for browser-to-GitHub REST API calls.
5. **Q: What happens if there is no internet or GitHub token during our college demo?**
   **A:** `GitHubJSONDatabase` automatically runs in **Local JSON DB Mode**, reading and writing the exact same JSON schema in the local `data/` directory so the app works reliably offline.
6. **Q: How is GPA and letter grade calculated?**
   **A:** `calculate_academic_metrics()` averages all subject marks (`0–100`), computes 10-point GPA as `min(10.0, percentage / 9.5)`, and assigns grades via `calculate_subject_grade()` from `O` (`>=90%`) down to `F` (`<40%`).
7. **Q: How did you test the project?**
   **A:** Using `pytest` (`tests/test_student_system.py`), covering validation rules, GPA math, full CRUD lifecycle, search/KPIs/CSV export, mocked GitHub REST API calls (`GET`/`PUT` + error handling), Student/Admin auth & privacy-safe summaries, and Streamlit's headless `AppTest` across the Login, 4 Student views, and 6 Admin views (11/11 tests passing).
