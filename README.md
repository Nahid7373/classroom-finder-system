# Classroom Finder System

A Flask-based academic routine and classroom management system for students, teachers, administrators, and public visitors.

The system converts uploaded university routine files into structured schedule data, allows administrators to review and publish the parsed routine, provides personalized student and teacher schedules, finds available classrooms, and supports public routine searching.

## Project Status

**Final demo-ready build**

The following major flows have been implemented and tested:

- Public teacher routine search
- Public student section routine search
- Student dashboard and personal routine
- Teacher dashboard and personal routine
- Classroom availability finder
- User management
- Department management
- Semester management
- Faculty management
- Classroom management
- Routine upload, parsing, review, edit, publish, unpublish, and republish
- Teacher pre-registration email linking
- Role-based access control
- Custom 403, 404, and 500 pages
- Responsive navbar and UI cleanup

> Conflict detection is intentionally outside the final project scope.

## Team

- Nahid — Lead Developer / Core Backend
- Tahmid — Database & Admin System
- Sadaf — Student & Teacher Modules
- Tushit — Public Search, UI, Testing & Documentation

Detailed responsibility breakdown is available in `docs/TEAM_CONTRIBUTION.md`.

## Main Features

### Public Visitors

Visitors do not need an account to:

- Search a teacher routine by teacher name or faculty short name
- Search a student section routine by department, batch, and section
- View published weekly schedule information

Public search does **not** expose individual student names, emails, or private account information.

### Students

Students can:

- Register and log in
- Maintain department, batch, and section information
- View a personalized weekly routine
- View today's routine
- Check class times, teachers, rooms, and class type
- Use Classroom Finder to locate free or occupied classrooms
- Check room availability for 30, 60, or 90 minutes
- See next-class / free-until information
- Opt in to browser reminders before scheduled classes

### Teachers

Teachers can:

- Register with an email reserved by an administrator
- Be automatically linked to the correct faculty record
- View a teacher dashboard
- View today's classes
- View next class
- View a personalized weekly routine
- See student department/batch/section information for classes
- Use Classroom Finder
- Opt in to browser reminders before scheduled classes

### Administrators

Administrators can:

- Manage users
- Create/edit/enable/disable user accounts
- Reset user passwords
- Manage departments
- Enable/disable departments
- Manage semesters
- Set exactly one active semester
- Manage faculty
- Reserve teacher registration emails
- Link teachers to faculty records
- Manage classrooms
- Upload routine files
- Reprocess routine files
- Review parsed staging rows
- Edit/delete staging rows
- Publish routines
- Unpublish routines
- Republish routines
- Keep published routine data synchronized with student, teacher, public, and classroom views

## Routine Processing Workflow

```text
Routine File
    |
    v
PDF / Excel Extractor
    |
    v
Parser Router
    |
    v
Department Parser
    |
    v
Staging Rows
    |
    v
Validation
    |
    v
Admin Review / Edit
    |
    v
Publish
    |
    +--> ClassEvent
    |
    +--> ClassEventAudience
    |
    +--> Student Routine
    +--> Teacher Routine
    +--> Public Routine Search
    +--> Classroom Finder
```

Unpublishing removes the live schedule records while preserving staging data, which allows the administrator to review, edit, and publish the routine again.

## Supported Routine Processing

The project contains extraction/parsing support for PDF and Excel-style routine input and department-specific routine processing. The final project work includes parsers for multiple departments, including:

- CSE
- SWE
- EEE
- DSC
- English
- Law
- Economics

Routine formats can differ between departments, so department-specific parser logic is used where necessary.

## Technology Stack

### Backend

- Python
- Flask
- Flask-SQLAlchemy
- Flask-Migrate
- Flask-Login
- Flask-WTF
- pywebpush for browser class reminders
- PyMySQL

### Database

- MySQL

### Routine Processing

- pdfplumber / PDF extraction utilities
- PyMuPDF
- openpyxl
- Department-specific parsers
- Validation and staging services

### Frontend

- HTML
- CSS
- Bootstrap 5
- Bootstrap Icons
- Jinja2 templates

### Development Tools

- VS Code
- Git
- XAMPP / MySQL
- PowerShell

## Project Structure

```text
classroom-finder-system/
|
|-- app/
|   |-- admin/
|   |-- auth/
|   |-- main/
|   |-- models/
|   |-- parsers/
|   |-- student/
|   |-- teacher/
|   |-- templates/
|   |-- __init__.py
|   `-- extensions.py
|
|-- migrations/
|-- docs/
|-- config.py
|-- create_admin.py
|-- requirements.txt
|-- run.py
|-- .env
`-- README.md
```

## Local Setup - Windows / PowerShell

### 1. Start MySQL

Open XAMPP and start **MySQL**.

### 2. Create the database

From phpMyAdmin or MySQL:

```sql
CREATE DATABASE classroom_finder
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
```

### 3. Create and activate a virtual environment

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
pip install -r requirements.txt
```

### 5. Create `.env`

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set a private random development key and the connection URL
for your local MySQL database. Generate a key with:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

`SECRET_KEY` and `DATABASE_URL` are required; the application no longer
provides a default key or database account. Keep `.env` private and out of
version control. For production settings and deployment requirements, see
[SECURITY_CONFIGURATION.md](./SECURITY_CONFIGURATION.md).

### 6. Apply database migrations

```powershell
flask --app run.py db upgrade
```

### 7. Create the first administrator

```powershell
python create_admin.py
```

Enter the requested admin name, email, and password.

### 8. Start the application

```powershell
flask --app run.py run --debug
```

or:

```powershell
python run.py
```

Then open:

```text
http://127.0.0.1:5000/
```

## Important Routes

```text
/                       Home
/routine-search         Public routine search
/login                  Login
/register               Registration

/student/dashboard      Student dashboard
/student/my-routine     Student weekly routine
/student/classroom-finder
                        Classroom finder
/notifications          Class reminder settings

/teacher/dashboard      Teacher dashboard
/teacher/my-routine     Teacher weekly routine

/admin/dashboard        Admin dashboard
/admin/users            User management
/admin/departments      Department management
/admin/semesters        Semester management
/admin/faculty          Faculty management
/admin/classrooms       Classroom management
/admin/routines         Routine imports
```

Route names may evolve during future development; use `flask --app run.py routes` to print the exact current route table.

## Browser Class Reminders

Students and teachers can opt in from **Class reminders** in their account menu.
They choose a lead time of 5, 10, 15, or 30 minutes. Reminders use the published
routine and the configured campus timezone (`Asia/Dhaka` by default). Push
messages avoid including course, room, or other schedule details on a lock screen.

Browser push requires HTTPS in production; localhost is suitable for development.
Generate a VAPID key pair once after installing the project dependencies:

```powershell
python scripts/generate_vapid_keys.py
```

The script writes the private key under the ignored `instance` directory and
prints the public key. Keep the private key out of source control. Configure
these values in the deployment environment (use the actual absolute private-key
path and a real maintainer contact):

```env
APP_TIMEZONE=Asia/Dhaka
VAPID_PUBLIC_KEY=<generated-public-key>
VAPID_PRIVATE_KEY=<absolute-path-to-vapid_private.pem>
VAPID_SUBJECT=mailto:<maintainer-email>
```

Apply the database migration after deploying the code:

```powershell
flask --app run.py db upgrade
```

Run one scheduler instance once per minute using the host's cron or scheduled
task service:

```text
flask --app run.py dispatch-class-reminders
```

Do not run the scheduler as an in-process web-server timer. Reminders are
retried during the five minutes after their scheduled send time; longer
scheduler outages may cause them to be skipped. Reminders for classes that
have already started are not sent.

## Security and Reliability

Implemented safeguards include:

- Password hashing
- Flask-Login authentication
- Role-based route protection
- CSRF protection through Flask-WTF forms
- CSRF validation for browser reminder actions
- Allowlisted push-service endpoints and duplicate-delivery records
- Disabled-account support
- Safe delete rules for referenced academic data
- Active semester control
- Teacher email reservation/linking
- Database rollback on unhandled 500 errors
- Custom 403 / 404 / 500 pages
- Public search designed not to expose individual student identities

## Final Tested Routine Lifecycle

```text
Upload
  -> Parse
  -> Review
  -> Edit / Delete staging row if required
  -> Publish
  -> Verify Student Routine
  -> Verify Teacher Routine
  -> Verify Public Routine Search
  -> Verify Classroom Finder
  -> Unpublish
  -> Verify live data disappears
  -> Republish
  -> Verify live data returns
```

This full routine lifecycle was tested successfully before final documentation.

## Known Scope / Limitations

- Conflict detection is intentionally excluded from the final scope.
- Routine parsing depends on the structure/layout of the uploaded department routine.
- New routine formats may require parser updates.
- The application currently targets the university/classroom use case rather than a general-purpose scheduling platform.
- Local development uses Flask's development server; production deployment should use an appropriate production WSGI server and secure environment configuration.

## Documentation

- `docs/FINAL_PROJECT_DOCUMENTATION.md` — detailed project documentation
- `docs/DEMO_GUIDE.md` — final presentation/demo flow
- `docs/FINAL_TEST_CHECKLIST.md` — pre-demo checklist
- `docs/TEAM_CONTRIBUTION.md` — contribution breakdown without percentages
- `docs/FINAL_GIT_CHECKLIST.md` — final repository cleanup and commit procedure

## Final Demo Recommendation

Use three prepared accounts:

- Admin demo account
- Student demo account with a published routine
- Teacher demo account linked to a faculty record

Do **not** put demo passwords in Git.

Before presenting:

```powershell
git status
flask --app run.py db upgrade
flask --app run.py routes
flask --app run.py run
```

Make sure MySQL is already running and keep one known-good routine published.

---

**Classroom Finder System — Final Project Build**
