# Final Demo Guide

## Goal

Demonstrate the complete Classroom Finder System clearly without spending time on low-value setup during the presentation.

## Before Entering the Presentation Room

Do these before the demo starts:

- Start XAMPP MySQL.
- Activate the virtual environment.
- Apply migrations.
- Start Flask.
- Confirm the browser can open the home page.
- Keep one known-good routine published.
- Prepare one admin account.
- Prepare one student account whose profile matches published data.
- Prepare one teacher account already linked to a faculty record.
- Do not keep passwords in this file or in Git.
- Close unnecessary programs/tabs.
- Disable browser password popups if they may interrupt the demo.
- Keep the routine file you will demonstrate in an easy-to-find folder.

Recommended PowerShell checks:

```powershell
.\venv\Scripts\Activate.ps1
flask --app run.py db upgrade
flask --app run.py routes
flask --app run.py run
```

## Recommended Demo Order

### Part 1 - Opening / Problem

Speaker: **Nahid**

Say briefly:

> Our Classroom Finder System converts university routine documents into structured schedule data. It provides personalized routines for students and teachers, public routine search, classroom availability, and a complete admin-controlled routine publishing workflow.

Do not spend more than about 30-45 seconds on the introduction.

---

### Part 2 - Public Features

Speaker: **Tushit**

Open the home page.

Show:

1. Responsive navbar
2. Public Routine Search
3. Teacher Routine
   - Search using a known short name
   - Open the matching teacher
   - Show weekly schedule
4. Student Routine
   - Select department
   - Enter known batch and section
   - Show weekly schedule

Important point to mention:

> Public student search is section-based and does not expose student names or private account information.

Target time: 1-1.5 minutes.

---

### Part 3 - Student Features

Speaker: **Sadaf**

Login as the prepared student.

Show:

1. Student dashboard
2. Profile / academic information
3. My Routine
4. Today's classes
5. Classroom Finder
6. Choose a time/duration
7. Show free/occupied rooms
8. Show next-class or free-until information if available

Target time: 1.5 minutes.

---

### Part 4 - Teacher Features

Speaker: **Sadaf**

Login as the prepared teacher.

Show:

1. Teacher dashboard
2. Next class
3. Today's classes
4. Weekly My Routine
5. Student batch/section associated with a class
6. Classroom Finder

Mention:

> The teacher account is linked to the faculty record, so the teacher sees classes assigned to that faculty identity.

Target time: 1 minute.

---

### Part 5 - Database & Admin Management

Speaker: **Tahmid**

Login as admin.

Open the **Manage** menu.

Quickly show:

1. Users
2. Departments
3. Semesters
4. Faculty
5. Classrooms

Do not create/delete real data unnecessarily during the presentation.

Highlight:

- Enable/disable users
- Department active/inactive control
- One active semester
- Teacher reserved email
- Faculty synchronization
- Classroom management

Target time: 1.5 minutes.

---

### Part 6 - Main Technical Demo: Routine Lifecycle

Speaker: **Nahid**

This should be the strongest technical part.

Using a test routine:

```text
Upload
-> Parse
-> Review
-> Show staging rows
-> Edit one row only if useful
-> Publish
```

Then show that the routine becomes available in the live system.

If time permits:

```text
Publish
-> Unpublish
-> Status returns to Review
-> Staging rows remain
-> Republish
```

Explain:

> Staging data is separated from live ClassEvent data. This lets the administrator verify the parsed routine before publication and safely unpublish without losing the review data.

Target time: 2 minutes.

---

### Part 7 - Error Handling / Reliability

Speaker: **Tushit**

Do only one quick demonstration:

Open an invalid URL:

```text
/this-page-does-not-exist
```

Show the custom 404 page.

If a 403 demonstration is safe:

- Login as student
- Try an admin route
- Show Access Denied

Do not intentionally trigger a real 500 during the live demo.

Target time: 20-30 seconds.

---

### Part 8 - Closing

Speaker: **Tushit**

Suggested closing:

> The final system centralizes routine processing, management, searching, and classroom availability for different user roles. The full publish, unpublish, and republish lifecycle has been tested successfully.

## Best Demo Duration

Recommended total:

**7-9 minutes**

If you receive only 5 minutes, use:

```text
Public Search
-> Student Routine
-> Classroom Finder
-> Admin Routine Publish/Unpublish
-> Conclusion
```

## Demo Data Checklist

Fill these locally but do **not** commit passwords:

```text
Admin email:    ______________________
Student email:  ______________________
Teacher email:  ______________________

Student:
Department:     ______________________
Batch:          ______________________
Section:        ______________________

Teacher:
Faculty short name: __________________

Routine:
Department:     ______________________
Semester:       ______________________
File:           ______________________
```

## What Not To Do During Demo

- Do not install packages.
- Do not create the database from scratch.
- Do not run migrations that have not already been tested.
- Do not delete a real department or semester.
- Do not use an unknown routine file.
- Do not demonstrate conflict detection; it is outside scope.
- Do not expose `.env`, database credentials, or passwords.
- Do not spend time explaining every admin button.
- Do not use Flask debug traceback as part of the presentation.

## Backup Plan

If routine upload unexpectedly fails during the presentation:

1. Keep a known-good routine already published.
2. Show the existing Routine Imports page.
3. Open its Review page.
4. Explain the parsing/staging flow.
5. Demonstrate Unpublish -> Republish using that existing routine.

This still demonstrates the full architecture without relying on a fresh file upload.
