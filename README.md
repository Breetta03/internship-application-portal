# Internship Application Portal

A comprehensive web application designed in Flask to connect students looking for internship opportunities with system administrators. Featuring custom role-based dashboards, secure PDF resume uploading, real-time application status tracking, and automated administrator email alerts.

---

## Features

### 🎓 Student Role
* **Registration & Login**: Secure signup with form validation.
* **Explore Postings**: Search internships by keywords or filter by categories.
* **Easy Application**: Submit PDF resumes for review.
* **Track Submissions**: View application statuses (Applied, Under Review, Accepted, Rejected) in real-time.

### 🛡️ Admin Role
* **Pre-seeded Admin User**: Log in directly to view statistics.
* **Manage Categories & Job Postings**: Add, rename, or delete internship domains and specific postings.
* **Applicant Log**: Central pipeline tracking showing applicant emails, positions, and dates.
* **Secure Resume Fetch**: Download candidate resume PDFs safely from a guarded backend route.
* **Pipeline Status Controller**: Change candidate status instantly with status-updating forms.

### 📧 Automated Email Alerts
* When a student submits a resume, an email is automatically sent to all admin accounts summarizing applicant and position details.
* Falls back to logging details directly into the console if credentials are not configured, preventing runtime crashes.

### 🔒 Security Implementations
* **Password Hashing**: Secure storage via Werkzeug security hashing functions (`generate_password_hash` and `check_password_hash`).
* **Route Protection**: Custom Python decorators (`@login_required`, `@student_required`, `@admin_required`) prevent unauthorized views or state operations.
* **Secure Uploads**: Uses `secure_filename` to prevent path traversal vulnerabilities. Direct files are saved outside the static directory and served exclusively through authenticated routes.

---

## Directory Structure

```text
internship_portal/
├── app.py                     # Main Flask application, routes, and DB setup
├── requirements.txt           # Python package dependencies
├── portal.db                  # SQLite database file (created automatically on startup)
├── README.md                  # Project documentation
├── uploads/                   # Secure resume storage (created automatically)
├── static/
│   ├── css/
│   │   └── style.css          # Design system, glassmorphic styles, status colors
│   └── js/
│       └── main.js           # Client-side validation, dismiss alerts, nav helpers
└── templates/
    ├── base.html              # Core navigation layout, icons, and notifications
    ├── index.html             # Landing page
    ├── login.html             # Sign in form
    ├── register.html          # Registration form
    ├── student_dashboard.html # Job searching and history logging
    ├── student_apply.html     # Resume selector card
    ├── admin_dashboard.html   # Recruiters control panel
    ├── admin_internships.html # Domain and listing manager
    └── admin_internship_form.html # Job publication editor
```

---

## Setup & Running the Application

### 1. Prerequisites
Ensure you have Python 3.8+ installed on your computer.

### 2. Installation
Open a terminal in the project directory (`C:\Users\Home\.gemini\antigravity\scratch\internship_portal`) and run:
```bash
pip install -r requirements.txt
```

### 3. Setup Email Credentials (Optional)
By default, the application runs without SMTP configurations and logs alerts to your terminal console. To receive real emails (e.g., via Mailtrap or Gmail), configure these environment variables before running:
```powershell
# In PowerShell (Windows)
$env:MAIL_SERVER="smtp.mailtrap.io"
$env:MAIL_PORT=2525
$env:MAIL_USERNAME="your-username"
$env:MAIL_PASSWORD="your-password"
$env:MAIL_DEFAULT_SENDER="alerts@internportal.com"
```

### 4. Running the Application
Launch the Flask development server:
```bash
python app.py
```
This automatically initializes `portal.db` SQLite database, configures the tables, and seeds the system with default values.

### 5. Access the Application
Open your browser and navigate to:
* **URL**: [http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## Default Accounts for Testing

### 1. Administrator Account
Use the pre-seeded admin user to create domains and add postings first:
* **Email**: `admin@portal.com`
* **Password**: `Admin123`

### 2. Student Account
Create a new student account using the **Register** link on the home page, or log in after creating one.
