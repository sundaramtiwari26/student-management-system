# MINOR PROJECT REPORT
# STUDENT MANAGEMENT SYSTEM USING PYTHON & GITHUB JSON DATABASE

---

## 1. COVER PAGE

**A Minor Project Report**
**On**
**STUDENT MANAGEMENT SYSTEM**
*(Pure Python Web Application with GitHub Repository as Cloud JSON Database)*

Submitted in partial fulfillment of the requirements for the award of the degree of
**Bachelor of Technology / Bachelor of Computer Applications**
in **Computer Science & Engineering / Information Technology**

**Submitted By:**
- **Name:** Sundaram Tiwari
- **Roll Number:** `_____________________`
- **Semester / Year:** `_____________________`

**Under the Guidance of:**
- **Project Guide:** `_____________________`
- **Department:** Computer Science & Engineering
- **Institution:** `_____________________`
- **Academic Session:** 2026–2027

---

## 2. CERTIFICATE

This is to certify that the Minor Project entitled **"Student Management System"** is a bonafide record of independent work carried out by **Sundaram Tiwari** under my supervision and guidance during the academic session **2026–2027** in partial fulfillment of the requirements for the Minor Project submission.

The source code, database design, and documentation presented in this report are authentic and have been tested for correctness.

| | |
|---|---|
| **Signature of Project Guide** | **Signature of Head of Department** |
| Name: `_____________________` | Name: `_____________________` |
| Date: `_____________________` | Date: `_____________________` |

---

## 3. DECLARATION

I hereby declare that the Minor Project work entitled **"Student Management System (Pure Python + GitHub JSON Database)"** submitted to the Department of Computer Science & Engineering is a record of original work carried out by me. All design diagrams, Python source code modules, test cases, and results presented in this report are genuine and have not been submitted previously to any other university or institution for the award of any degree or diploma.

**Place:** `_____________________`
**Date:** `_____________________`
**Signature of Student:** Sundaram Tiwari

---

## 4. ACKNOWLEDGEMENT

I express my sincere gratitude to my project guide and the Head of the Department of Computer Science & Engineering for their continuous support, encouragement, and constructive feedback throughout the development of this Minor Project. I also thank our faculty members and lab instructors for providing the guidance needed to design, implement, and test this Python-based web application, as well as my peers for their helpful suggestions during code review and validation.

---

## 5. ABSTRACT

Managing student academic records, attendance eligibility, subject-wise marks, and course catalogs manually or across disconnected spreadsheets is error-prone and difficult to audit. This Minor Project presents a **Student Management System** engineered entirely in **Python** using **Streamlit** for the interactive web interface and a **GitHub Repository as a Cloud JSON Database** via the GitHub REST v3 Contents API.

Instead of relying on heavy external database servers, the system stores normalized JSON tables (`students.json`, `courses.json`, and `audit_log.json`) directly inside a version-controlled GitHub repository. Every Create, Update, or Delete operation produces a traceable Git commit with SHA-based optimistic concurrency control, while automatically mirroring locally for offline reliability. The application supports student enrollment with strict input validation, automatic percentage/GPA/letter-grade computation, attendance shortage alerts (<75%), multi-criteria search, CSV export, and real-time analytics—making it lightweight, cost-free to host on Streamlit Community Cloud, and transparent for academic evaluation.

---

## 6. INTRODUCTION

Educational institutions generate continuous academic data each semester: student admissions, department transfers, attendance percentages, internal/external subject marks, and grade reports. Traditional paper registers and standalone Excel workbooks suffer from duplicate entries, manual grade-calculation errors, lack of version history, and poor searchability.

The **Student Management System** solves these challenges using a modern, pure-Python architecture:
- **Frontend & Server Logic (100% Python):** Built with Streamlit (`app.py`), providing a responsive multi-page dashboard without writing separate HTML, CSS, or JavaScript files.
- **GitHub-Backed Persistence (`src/github_db.py`):** Uses GitHub's Contents REST API (`GET` and `PUT`) so data is stored transparently as readable JSON inside a GitHub repository, complete with commit-level auditability and zero database hosting cost.
- **Automated Academic Computation (`src/models.py`):** Automatically computes average percentage, 10-point GPA (`percentage / 9.5`), letter grade (`O` to `F`), and examination eligibility (`>= 75%` attendance).

---

## 7. OBJECTIVES

The primary objectives of this project are:
1. To design and implement a **100% Python** Student Management System with a clean, user-friendly web interface.
2. To utilize a **GitHub Repository as a lightweight, version-controlled JSON database** via the GitHub REST API, with automatic local JSON fallback for offline demos.
3. To automate **GPA, percentage, and letter-grade computation** from subject-wise marks, eliminating manual calculation mistakes.
4. To enforce **data integrity** through Roll Number uniqueness, email/phone regex validation, and semester/marks range checks.
5. To flag students below the **75% minimum attendance threshold** via real-time dashboard alerts.
6. To provide **search, filtering, CSV report export, course catalog management, and a full CRUD audit log**.
7. To verify reliability with automated `pytest` unit and Streamlit UI integration tests.

---

## 8. HARDWARE AND SOFTWARE REQUIREMENTS

### 8.1 Hardware Requirements (Minimum)
| Component | Specification |
|---|---|
| **Processor** | Intel Core i3 / AMD Ryzen 3 or higher (1.8 GHz+) |
| **RAM** | 4 GB minimum (8 GB recommended) |
| **Storage** | 500 MB free disk space |
| **Network** | Internet connection (for GitHub Cloud DB sync & Streamlit Cloud hosting) |

### 8.2 Software Requirements
| Component | Specification |
|---|---|
| **Operating System** | Windows 10/11, Linux (Ubuntu 22.04/24.04), or macOS |
| **Programming Language** | Python 3.12+ |
| **Web Framework** | Streamlit (`>= 1.50.0`) |
| **HTTP Client** | Requests (`>= 2.32.0`) |
| **Data Processing** | Pandas (`>= 2.2.0`) |
| **Testing Framework** | Pytest (`>= 8.3.0`) |
| **Database & Hosting** | GitHub Repository (`sundaramtiwari26/student-management-system`) + Streamlit Community Cloud |

---

## 9. SYSTEM ANALYSIS

### 9.1 Existing System & Limitations
- Manual registers or isolated spreadsheets make searching across departments and semesters slow.
- Grade and GPA calculations are often performed manually, introducing human error.
- There is no automatic audit trail showing *who* modified a student's marks or *when* a record was deleted.
- Setting up traditional SQL servers (MySQL/PostgreSQL) adds deployment cost and maintenance overhead for a small college department.

### 9.2 Proposed System & Advantages
- **Zero-Cost Cloud Storage & Hosting:** GitHub hosts both the source code and the JSON database (`data/*.json`), and Streamlit Community Cloud deploys directly from GitHub.
- **Built-in Version History:** Every database write in Cloud Mode creates a Git commit with a descriptive message and SHA hash.
- **Dual-Mode Resilience:** Automatically works offline using local JSON files if no GitHub token is configured.
- **Automated Validation & Analytics:** Prevents bad emails/phones/marks and provides instant department-level KPIs.

### 9.3 Feasibility Study
- **Technical Feasibility:** Python 3.12, Streamlit, and GitHub REST v3 API are mature, well-documented, and platform-independent.
- **Economic Feasibility:** 100% open-source libraries and free GitHub/Streamlit Community Cloud tiers mean zero financial cost.
- **Operational Feasibility:** Simple sidebar navigation requires no technical training for faculty or administrative staff.

---

## 10. SYSTEM DESIGN

The application follows a **four-layer modular architecture**:

```mermaid
flowchart TB
    User["Faculty / Admin User (Browser)"]
    UI["Presentation Layer: app.py (Streamlit 6-Page UI)"]
    Service["Business Logic Layer: src/student_service.py (CRUD, Search, Analytics, CSV, Audit)"]
    Models["Domain Layer: src/models.py (Student, Course, AuditEntry, GPA & Validation)"]
    DB["Persistence Layer: src/github_db.py (Dual-Mode JSON Storage)"]
    GitHub["GitHub Cloud DB (REST v3 Contents API: data/*.json)"]
    Local["Local Mirror Storage (data/students.json, courses.json, audit_log.json)"]

    User <--> UI
    UI <--> Service
    Service --> Models
    Service <--> DB
    DB <--> GitHub
    DB <--> Local
```

### Module Breakdown
1. `src/models.py`: Defines `Student`, `Course`, `AuditEntry`, input validation rules, and `calculate_academic_metrics()`.
2. `src/github_db.py`: Implements `GitHubJSONDatabase` for Base64-encoded REST API `GET`/`PUT` with SHA concurrency checks and atomic local disk writes.
3. `src/student_service.py`: Implements `StudentService` for CRUD operations, multi-filter search, dashboard metrics aggregation, CSV export, and audit logging.
4. `app.py`: Renders the 6 Streamlit pages (`Dashboard & Analytics`, `Student Directory`, `Enroll Student`, `Update / Marks & Attendance`, `Courses Catalog`, `GitHub DB & Audit Log`).

---

## 11. DFD AND ER DIAGRAM

### 11.1 Level 0 Data Flow Diagram (Context Diagram)

```mermaid
flowchart LR
    Admin["Administrator / Faculty"]
    SMS(("0.0 Student Management System"))
    GH[("GitHub Repository JSON Database")]

    Admin -->|"Student Details, Marks, Attendance, Search Query"| SMS
    SMS -->|"KPI Dashboard, Report Cards, Alerts, CSV Export"| Admin
    SMS <-->|"JSON Read / Commit (GET / PUT via REST API)"| GH
```

### 11.2 Level 1 Data Flow Diagram

```mermaid
flowchart TD
    Admin["Administrator / Faculty"]
    P1(("1.0 Enroll & Validate Student"))
    P2(("2.0 Search & View Directory"))
    P3(("3.0 Update Marks & Attendance"))
    P4(("4.0 Analytics & Eligibility Engine"))
    P5(("5.0 Course & Audit Manager"))

    D1[("D1: students.json")]
    D2[("D2: courses.json")]
    D3[("D3: audit_log.json")]

    Admin -->|"New Student Form"| P1
    P1 -->|"Validated Record"| D1
    P1 -->|"CREATE Log"| D3

    Admin -->|"Query & Filters"| P2
    D1 -->|"Matching Records"| P2
    P2 -->|"Table / Profile / CSV"| Admin

    Admin -->|"Updated Marks / Attendance"| P3
    P3 -->|"Recalculated GPA & Grade"| D1
    P3 -->|"UPDATE / DELETE Log"| D3

    D1 -->|"All Student Metrics"| P4
    P4 -->|"KPIs, Charts, <75% Alerts"| Admin

    Admin -->|"Course Entry / Audit View"| P5
    P5 <--> D2
    P5 <--> D3
```

### 11.3 Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    DEPARTMENT ||--o{ COURSE : offers
    DEPARTMENT ||--o{ STUDENT : enrolls
    STUDENT ||--o{ AUDIT_LOG : tracked_by

    DEPARTMENT {
        string department_name PK
    }

    STUDENT {
        string roll_no PK
        string name
        string email
        string phone
        string department FK
        int semester
        float attendance
        json marks
        string status
        string dob
        string address
        float percentage
        float gpa
        string grade
        string created_at
        string updated_at
    }

    COURSE {
        string course_code PK
        string course_name
        string department FK
        int semester
        int credits
    }

    AUDIT_LOG {
        string timestamp
        string action
        string roll_no FK
        string details
        string backend
    }
```

---

## 12. DATABASE DESIGN

All persistent records are stored as human-readable JSON arrays in the `data/` directory of the GitHub repository (`sundaramtiwari26/student-management-system`).

### 12.1 Table 1: `data/students.json` (Data Dictionary)
| Field | Data Type | Constraint / Validation | Description |
|---|---|---|---|
| `roll_no` | String | Primary Key, Unique, Uppercase, len >= 3 | Unique student roll number (e.g., `CS2024001`) |
| `name` | String | Required, len >= 2 | Student full name |
| `email` | String | Valid email regex, lowercase | Student email address |
| `phone` | String | 10-digit regex | Contact mobile number |
| `department` | String | Required | Academic department |
| `semester` | Integer | Range `1` to `8` | Current semester |
| `attendance` | Float | Range `0.0` to `100.0` | Attendance percentage (`< 75%` triggers alert) |
| `marks` | Object (`dict`) | `{subject: score (0–100)}` | Subject-wise examination scores |
| `status` | String | Enum (`Active`, `Graduated`, `On Leave`, `Suspended`) | Enrollment status |
| `dob` | String | ISO Date (`YYYY-MM-DD`) | Date of birth |
| `address` | String | Optional | City / residential address |
| `percentage` | Float | Derived | Average percentage across subjects |
| `gpa` | Float | Derived (`0.0`–`10.0`) | Computed 10-point GPA (`percentage / 9.5`) |
| `grade` | String | Derived (`O`, `A+`, `A`, `B+`, `B`, `C`, `F`, `N/A`) | Letter grade |
| `created_at` | String | ISO-8601 UTC | Creation timestamp |
| `updated_at` | String | ISO-8601 UTC | Last update timestamp |

### 12.2 Table 2: `data/courses.json`
| Field | Data Type | Constraint | Description |
|---|---|---|---|
| `course_code` | String | Primary Key, Uppercase | Unique course identifier (e.g., `CS501`) |
| `course_name` | String | Required | Subject title |
| `department` | String | Required | Offering department |
| `semester` | Integer | Range `1` to `8` | Target semester |
| `credits` | Integer | Range `1` to `6` | Academic credit weight |

### 12.3 Table 3: `data/audit_log.json`
| Field | Data Type | Description |
|---|---|---|
| `timestamp` | String | UTC ISO-8601 timestamp of operation |
| `action` | String | `SEED`, `CREATE`, `UPDATE`, `DELETE`, `COURSE_ADD` |
| `roll_no` | String | Affected Student Roll No or Course Code |
| `details` | String | Summary of the change |
| `backend` | String | `github` (Cloud REST API) or `local` |

---

## 13. SOURCE CODE

The complete, thoroughly commented source code resides in the GitHub repository:
- [`src/models.py`](../src/models.py) — Domain dataclasses (`Student`, `Course`, `AuditEntry`), regex validators, and `calculate_academic_metrics()`.
- [`src/github_db.py`](../src/github_db.py) — `GitHubJSONDatabase` implementing Base64 GitHub Contents API `GET`/`PUT` with SHA concurrency checks and atomic local fallback.
- [`src/student_service.py`](../src/student_service.py) — `StudentService` orchestrating CRUD, duplicate protection, multi-filter search, dashboard KPIs, CSV export, and audit logging.
- [`app.py`](../app.py) — Pure-Python Streamlit 6-page web interface.
- [`tests/test_student_system.py`](../tests/test_student_system.py) — Automated `pytest` and Streamlit `AppTest` verification suite.

*(See [`docs/CODE_REVIEW_AND_VIVA_GUIDE.md`](CODE_REVIEW_AND_VIVA_GUIDE.md) for the complete paragraph-by-paragraph and line-by-line review.)*

---

## 14. OUTPUT SCREENSHOTS

The application is live on GitHub Pages (`https://sundaramtiwari26.github.io/student-management-system/`) and runnable locally via `streamlit run app.py`:

### 14.1 Portal Login Screen
- Role-based two-tab gateway separating **🎓 Student Portal** (Roll Number + Passcode + Quick Demo Preview) from **🛡️ Admin / Faculty Panel** (Username + Password).

### 14.2 Student Portal Views (Read-Only Personal UI)
1. **🏠 My Academic Overview:** Personal CGPA, overall percentage & letter grade, attendance progress bar vs. 75% minimum exam rule, subject-wise marks bar chart, and strongest/lowest subject highlights.
2. **📝 Subject Marks & Report Card:** Subject-by-subject scores, per-subject letter grade (`O`–`F`), pass/distinction status, grading scale reference, and personal CSV report card download.
3. **📚 My Semester Courses:** Filtered curriculum courses for the student's own department and semester plus credit load.
4. **🪪 My Profile & Standing:** Read-only profile card and anonymized department rank vs. department average CGPA.

### 14.3 Admin / Faculty Panel Views (Management UI)
1. **📊 Dashboard & Analytics:** KPIs (**Total Students: `8`**, **Active Enrollment: `6`**, **Average GPA: `8.70`**, **Average Attendance: `85.1%`**), 3 department/grade charts, and **⚠️ Attendance Shortage (< 75%)** warning table (`IT2024003` Rohan Patel — `71.0%`, `ME2024006` Sneha Joshi — `68.5%`).
2. **📋 Student Directory:** Searchable & filterable student table, CSV export, and full profile inspector.
3. **➕ Enroll Student** & **✏️ Update / Marks & Attendance:** Validated enrollment/editing forms (including Student Portal passcode management) and two-step Roll No deletion confirmation.
4. **📚 Courses Catalog** & **🗄️ GitHub DB & Audit Log:** Course management, GitHub REST API connection tester, audit trail, Git commit history, and raw JSON inspector.

*(Note: When submitting your printed/PDF report, insert captured screenshots from the live GitHub Pages app or `streamlit run app.py` into this section.)*

---

## 15. TESTING

### 15.1 Test Cases Summary
| Test ID | Test Case Name | Scope / What Was Verified | Expected Result | Status |
|---|---|---|---|---|
| `TC-01` | `test_calculate_academic_metrics_grades` | Percentage, 10-pt GPA cap, and `O`/`A+`/`F` grade thresholds | Accurate metrics computed | **PASSED** |
| `TC-02` | `test_calculate_academic_metrics_empty_and_invalid` | Empty marks dict and out-of-range scores (`-5`, `105`) | Returns `(0, 0, 'N/A')` / raises `ValueError` | **PASSED** |
| `TC-03` | `test_student_validation_rejects_bad_email_phone_semester` | Invalid email, short phone, semester `12` | Raises descriptive `ValueError` | **PASSED** |
| `TC-04` | `test_add_get_update_delete_student_lifecycle` | Full CRUD, duplicate Roll No check, `<75%` eligibility, audit log order | CRUD + `DELETE, UPDATE, CREATE` logged | **PASSED** |
| `TC-05` | `test_search_dashboard_and_csv_export` | Substring search, KPI aggregation, attendance shortage list, CSV output | Accurate search, KPIs, and CSV headers/rows | **PASSED** |
| `TC-06` | `test_courses_catalog_add_and_duplicate_check` | Adding course & rejecting duplicate course code | Saved uppercase code; duplicate rejected | **PASSED** |
| `TC-07` | `test_github_cloud_db_read_and_write_via_mocked_api` | Mocked GitHub API `GET`/`PUT`, Base64 decode/encode, SHA header, local mirror | Read & committed with blob `sha` | **PASSED** |
| `TC-08` | `test_github_cloud_db_handles_http_error` | HTTP `401 Unauthorized` response from GitHub API | Raises `GitHubDatabaseError` | **PASSED** |
| `TC-09` | `test_student_and_admin_authentication` | Student Roll No + Passcode & Admin credential authentication | Valid logins pass; invalid fail | **PASSED** |
| `TC-10` | `test_student_academic_summary_and_report_card` | Student-only summary, dept rank, semester courses, privacy-safe CSV | Accurate summary; zero peer leakage | **PASSED** |
| `TC-11` | `test_streamlit_login_student_and_admin_portals_without_exceptions` | Headless `AppTest` across Login, 4 Student views, and 6 Admin views | Zero Python exceptions on all 11 screens | **PASSED** |

### 15.2 Automated `pytest` Execution Output
```text
============================= test session starts ==============================
platform linux -- Python 3.12.16, pytest-9.2.0, pluggy-1.7.0 -- /opt/pyenv/versions/3.12.16/bin/python3
rootdir: /home/antigravity/sundaramtiwari26/student-management-system
collecting ... collected 11 items

tests/test_student_system.py::test_calculate_academic_metrics_grades PASSED [  9%]
tests/test_student_system.py::test_calculate_academic_metrics_empty_and_invalid PASSED [ 18%]
tests/test_student_system.py::test_student_validation_rejects_bad_email_phone_semester PASSED [ 27%]
tests/test_student_system.py::test_add_get_update_delete_student_lifecycle PASSED [ 36%]
tests/test_student_system.py::test_search_dashboard_and_csv_export PASSED [ 45%]
tests/test_student_system.py::test_courses_catalog_add_and_duplicate_check PASSED [ 54%]
tests/test_student_system.py::test_github_cloud_db_read_and_write_via_mocked_api PASSED [ 63%]
tests/test_student_system.py::test_github_cloud_db_handles_http_error PASSED [ 72%]
tests/test_student_system.py::test_student_and_admin_authentication PASSED [ 81%]
tests/test_student_system.py::test_student_academic_summary_and_report_card PASSED [ 90%]
tests/test_student_system.py::test_streamlit_login_student_and_admin_portals_without_exceptions PASSED [100%]

============================== 11 passed in 4.64s ===============================
```

---

## 16. CONCLUSION

The **Student Management System** successfully demonstrates how a complete, role-separated academic management application can be built using **only Python** and **GitHub** for both cloud database persistence and live web hosting (GitHub Pages via Stlite WebAssembly). By separating a read-only **Student Portal** (for viewing attendance, CGPA, subject-wise marks, courses, and standing) from a full-control **Admin / Faculty Panel**, backed by strict `@dataclass` validation and 11 passing automated tests, the project meets all functional and academic requirements of a college Minor Project.

### Future Scope
- Password hashing (PBKDF2/SHA-256) and student self-service passcode reset.
- Automated PDF transcript/marksheet generation using pure-Python libraries (`reportlab` or `fpdf2`).
- Bulk CSV/Excel student import for rapid semester onboarding.
