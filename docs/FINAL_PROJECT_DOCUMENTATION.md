# Final Project Documentation

## 1. Project Title

**Classroom Finder System**

## 2. Project Overview

The Classroom Finder System is a web-based academic schedule management platform developed using Flask and MySQL. It is designed to reduce the difficulty of finding classroom availability and accessing university class routines.

Traditional routine files are often published as PDF or spreadsheet documents. Students and teachers must manually inspect those files, and finding a currently free room can require checking several routine pages.

The system solves this by converting routine documents into structured database records. Once an administrator reviews and publishes the parsed routine, the same data is reused for personalized routines, public searches, and classroom availability.

## 3. Problem Statement

Students and teachers commonly face several problems:

- Routine files may be large and difficult to search.
- Different departments may use different routine layouts.
- Students must repeatedly locate their batch and section.
- Teachers must manually identify all classes assigned to them.
- Free classroom identification requires checking overlapping routine information.
- Routine changes are difficult to manage when the data exists only in static documents.
- Administrators need a controlled review process before parsed schedule data becomes live.

## 4. Project Objectives

The main objectives are:

1. Convert uploaded routine files into structured schedule records.
2. Allow administrators to review and correct parsed information.
3. Publish validated routine records to the live system.
4. Give students a personalized routine based on department, batch, and section.
5. Give teachers a personalized routine based on faculty identity.
6. Allow users to find available classrooms.
7. Provide a public routine search without exposing student private information.
8. Provide role-based administrative tools for managing academic data.
9. Allow routines to be unpublished and republished safely.

## 5. User Roles

### Administrator

The administrator manages academic data and controls the routine lifecycle.

Main functions:

- User Management
- Department Management
- Semester Management
- Faculty Management
- Classroom Management
- Teacher email reservation
- Routine upload
- Routine processing/reprocessing
- Staging review
- Row editing/deletion
- Publishing
- Unpublishing
- Republishing

### Student

Student functionality includes:

- Account registration/login
- Academic profile
- Personal routine
- Today's classes
- Weekly routine
- Classroom Finder

The student's academic identity is determined using department, batch, and section.

### Teacher

Teacher functionality includes:

- Teacher registration using an administrator-reserved email
- Automatic faculty linking
- Teacher dashboard
- Next class
- Today's classes
- Weekly personal routine
- Classroom Finder

### Public Visitor

A public visitor can:

- Search a teacher routine
- Search a student section routine

No student account identity, name, or email is required for public section-based routine search.

## 6. Functional Modules

### Authentication Module

Responsible for:

- Registration
- Login
- Logout
- Password handling
- User role management
- Account status
- Profile management

### Admin Module

Responsible for all major academic management and routine lifecycle operations.

### Parser Module

Responsible for extracting and interpreting routine files.

Important processing concepts:

- PDF extraction
- Excel extraction
- Parser routing
- Department-specific parsing
- Normalization
- Validation
- Staging

### Student Module

Generates routine information from published ClassEvent and ClassEventAudience data matching the student's academic profile.

### Teacher Module

Matches the logged-in teacher to a Faculty record and displays published class events assigned to that faculty.

### Classroom Finder

Determines whether rooms are free or occupied at a selected time and can calculate availability for different durations.

### Public Routine Search

Allows anyone to search:

- Teacher routine by teacher name / short name
- Student section routine by department / batch / section

## 7. Routine Processing Architecture

```text
Uploaded File
     |
     v
Extractor
     |
     v
Parser Router
     |
     v
Department Parser
     |
     v
Normalized Parsed Events
     |
     v
StagingRow
     |
     v
ValidationIssue
     |
     v
Admin Review
     |
     v
Publish
     |
     +--------------------+
     |                    |
     v                    v
ClassEvent        ClassEventAudience
     |                    |
     +---------+----------+
               |
       Published Schedule
               |
   +-----------+-----------+----------------+
   |                       |                |
Student Routine      Teacher Routine   Classroom Finder
   |
Public Section Search
```

## 8. Core Data Model

The system uses SQLAlchemy models. Important entities include:

- User
- Department
- Semester
- Faculty
- Course
- Classroom
- RoutineImport
- StagingRow
- ValidationIssue
- ClassEvent
- ClassEventAudience

### Data Relationship Concept

A published `ClassEvent` represents a live class schedule record.

`ClassEventAudience` describes which student department, batch, and section should see that event.

This structure allows the same class event to be reused in student views, teacher views, public search, and classroom availability logic.

## 9. Routine Lifecycle

### Upload

The administrator selects a department, semester, and routine file.

### Parse

The parser router selects the appropriate processing strategy and extracts schedule information.

### Stage

Parsed results are stored in staging rows rather than immediately going live.

### Validate

Validation checks the parsed information and records issues that require administrative attention.

### Review

The administrator can inspect the results and edit or delete incorrect staging rows.

### Publish

Valid staging data is converted into live ClassEvent and ClassEventAudience records.

### Unpublish

The system removes live event/audience records belonging to the selected routine import but keeps staging data.

### Republish

The administrator can modify staging data if necessary and publish the routine again.

## 10. Classroom Finder Logic

The Classroom Finder uses published ClassEvent data to determine room occupancy.

The user can select a date/day, time, and duration.

The system can report:

- Free room
- Occupied room
- Current class
- Next class
- Free-until information
- Availability for 30, 60, or 90 minutes

## 11. Teacher Pre-Registration Linking

Administrators can reserve an email for a faculty record before the teacher registers.

Workflow:

```text
Admin Faculty Record
      |
      v
Reserve Teacher Email
      |
      v
Teacher Registers With Same Email
      |
      v
Teacher Role Validation
      |
      v
Automatic Faculty <-> User Link
```

This reduces manual linking after registration.

## 12. Department Management

Administrators can:

- Add a department
- Edit department code/name
- Activate/deactivate a department
- Search/filter departments
- Safely delete only an unused department

Inactive departments are prevented from being selected for new routine uploads and new student registrations.

## 13. Semester Management

Administrators can:

- Add/edit semesters
- Set the active semester
- Keep only one semester active
- View routine/event usage
- Safely delete unused semesters

The active semester is used as the primary semester for routine-facing features.

## 14. User Management

Administrative user management supports:

- User list
- Search/filter
- Create
- Edit
- Role changes
- Enable/disable
- Password reset
- Student academic fields
- Teacher/faculty relationship visibility

Safety rules prevent an administrator from accidentally removing their own administrative access through normal management operations.

## 15. Public Search Privacy Design

The public student routine search is section-based instead of student-name-based.

The public user provides:

- Department
- Batch
- Section

This makes the academic timetable useful without exposing:

- Student names
- Student email addresses
- Student account details

Teacher schedules may be searched using public academic faculty identifiers such as name or faculty short name.

## 16. Error Handling

Custom error pages are implemented for:

- 403 — Access Denied
- 404 — Page Not Found
- 500 — Internal Server Error

For a 500 error, the SQLAlchemy session is rolled back before returning the error page.

## 17. Technologies Used

- Python
- Flask
- MySQL
- SQLAlchemy
- Flask-SQLAlchemy
- Flask-Migrate
- Flask-Login
- Flask-WTF
- PyMySQL
- Jinja2
- Bootstrap
- pdfplumber
- PyMuPDF
- openpyxl
- Git

## 18. Testing Strategy

The final smoke test covers four perspectives:

### Visitor

- Home
- Public teacher routine
- Public student routine
- Login
- Registration

### Student

- Login
- Profile
- Dashboard
- Personal routine
- Classroom Finder

### Teacher

- Teacher account linking
- Dashboard
- Next class
- Weekly routine
- Classroom Finder

### Administrator

- User management
- Department management
- Semester management
- Faculty management
- Classroom management
- Routine upload/review/edit
- Publish
- Unpublish
- Republish

The final end-to-end routine lifecycle was confirmed working.

## 19. Security Considerations

- Authentication through Flask-Login
- Password hashing
- Role-based authorization
- CSRF-protected forms
- Disabled-account support
- Database relationship checks before deletion
- Public student privacy protection
- No passwords should be committed to Git
- `.env` should remain ignored

## 20. Current Limitation

**Conflict detection is intentionally excluded from the final project scope.**

Other limitations:

- New document layouts can require parser modification.
- Routine accuracy depends on successful document extraction.
- The development environment uses local MySQL/XAMPP.
- Production deployment requires production-grade server configuration.

## 21. Future Improvements

Possible future work:

- Automatic conflict detection
- Notifications for routine changes
- Calendar export
- Room booking workflow
- Admin analytics
- API endpoints
- Mobile application
- Production deployment
- More department-specific parsers
- Automated parser regression tests

## 22. Conclusion

The Classroom Finder System provides a complete routine-management workflow rather than only a static timetable viewer.

A routine can be uploaded, parsed, validated, reviewed, published, consumed by multiple user-facing features, unpublished, corrected, and republished.

The final system provides useful functionality for public visitors, students, teachers, and administrators while keeping the schedule data centralized in one database.
