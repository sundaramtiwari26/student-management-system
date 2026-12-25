# 🎓 Student Management System (Pure Python + GitHub JSON Database)

A complete **College Minor Project** built using **100% Python** (**Streamlit** + **Requests** + **Pandas**) with **GitHub Repository as a Cloud JSON Database** (GitHub REST v3 Contents API) and **hosted live directly on GitHub Pages** via Stlite WebAssembly.

- **🌐 Live Web App (GitHub Pages):** https://sundaramtiwari26.github.io/student-management-system/
- **🎓 Student Portal Demo Login:** Any seeded Roll No (e.g., `CS2024001`, `IT2024003`) + Passcode `1234`
- **🛡️ Admin Panel Demo Login:** Username `admin` + Password `admin123`

---

## ✨ Key Features (Role-Based Dual UI)

- **Pure Python Stack:** Built exclusively in Python using Streamlit—zero HTML, CSS, or JavaScript app code.
- **GitHub as Database & Hosting:**
  - **GitHub Pages Hosting (`index.html`):** Runs Python + Streamlit directly in the browser via `@stlite/browser`.
  - **GitHub Cloud DB Mode:** Reads and commits JSON records (`data/students.json`, `data/courses.json`, `data/audit_log.json`) directly to GitHub via HTTPS REST API with Base64 encoding and SHA optimistic concurrency control.
  - **Local JSON Fallback Mode:** Works out of the box offline or during college viva demos without requiring a token.

### 🎓 Student Portal (Read-Only Personal Academic Self-Service)
1. **🏠 My Academic Overview:** Personal CGPA (10.0), overall percentage & letter grade, attendance progress bar vs. 75% minimum exam rule, subject-wise marks bar chart, and strongest/focus subject highlights.
2. **📝 Subject Marks & Report Card:** Subject-by-subject marks, per-subject letter grade (`O`–`F`), pass/distinction status, grading scale reference, and personal CSV report card download.
3. **📚 My Semester Courses:** Filtered list of courses matching the student's own department and current semester plus total credit load.
4. **🪪 My Profile & Standing:** Read-only personal details and anonymized department rank vs. department average CGPA (zero classmate PII exposed).

### 🛡️ Admin / Faculty Panel (Full Management Console)
1. **📊 Dashboard & Analytics:** Institution-wide KPIs, department & GPA bar charts, grade distribution, and `< 75%` attendance shortage alerts.
2. **📋 Student Directory:** Search by Roll No/Name/Email, filter by Department/Semester/Status, inspect any student's report card, and export CSV reports.
3. **➕ Enroll Student:** Validated admission form (email/phone regex, semester 1–8, student passcode) with automatic Percentage, 10-point GPA, and Letter Grade calculation.
4. **✏️ Update / Marks & Attendance:** Edit student profiles, update subject marks/attendance/passcode, or safely delete records with Roll No confirmation.
5. **📚 Courses Catalog:** View and register department/semester courses in `data/courses.json`.
6. **🗄️ GitHub DB & Audit Log:** Test GitHub API connectivity, inspect live Git commit history for `data/`, view the CRUD audit trail, and inspect raw JSON tables.

---

## 🗂️ Project Structure

```text
student-management-system/
├── index.html                          # GitHub Pages Stlite entrypoint (runs app.py in browser)
├── .nojekyll                           # Ensures GitHub Pages serves src/__init__.py
├── app.py                              # Dual-role Streamlit web application (Student + Admin UIs)
├── requirements.txt                    # Python dependencies
├── .streamlit/
│   ├── config.toml                     # Clean academic UI theme
│   └── secrets.toml.example            # Template for GitHub Cloud DB & Admin secrets
├── data/
│   ├── students.json                   # Student records JSON table (seeded)
│   ├── courses.json                    # Course catalog JSON table (seeded)
│   └── audit_log.json                  # CRUD activity audit log
├── src/
│   ├── __init__.py
│   ├── models.py                       # Dataclasses, regex validation, GPA & subject grade engine
│   ├── github_db.py                    # Dual-mode GitHub Contents API + Local JSON DB
│   └── student_service.py              # CRUD, role auth, student summary, search, KPIs, CSV
├── tests/
│   └── test_student_system.py          # 11 automated pytest + Streamlit AppTest tests
└── docs/
    ├── MINOR_PROJECT_REPORT.md         # Complete 16-section Minor Project Report
    └── CODE_REVIEW_AND_VIVA_GUIDE.md   # Paragraph & line-by-line review + Viva Q&A
```

---

## 🚀 Running Locally

1. **Clone the repository:**
   ```bash
   git clone https://github.com/sundaramtiwari26/student-management-system.git
   cd student-management-system
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Streamlit app (Local JSON DB mode by default):**
   ```bash
   streamlit run app.py
   ```

4. **(Optional) Enable Live GitHub Cloud DB Commits:**
   Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and add a GitHub Personal Access Token (`contents: write` permission), or enter your token in the sidebar under **⚙️ GitHub DB Connection**.

---

## ☁️ Free Hosting from GitHub (Streamlit Community Cloud)

1. Push this repository to GitHub (`sundaramtiwari26/student-management-system`).
2. Visit [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **New app** → select repository `sundaramtiwari26/student-management-system`, branch `main`, main file `app.py`.
4. Under **Advanced settings → Secrets**, paste:
   ```toml
   GITHUB_REPO = "sundaramtiwari26/student-management-system"
   GITHUB_BRANCH = "main"
   GITHUB_TOKEN = "your_github_personal_access_token"
   ```
5. Click **Deploy** to publish your live web app URL directly from GitHub.

---

## 🧪 Running Automated Tests

```bash
python3 -m pytest -v
```

All 9 unit, mocked GitHub API, and Streamlit `AppTest` UI integration tests pass out of the box.
