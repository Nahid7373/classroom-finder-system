# Presentation Outline

## Slide / Section 1 — Title

**Classroom Finder System**

Team:
- Nahid
- Tahmid
- Sadaf
- Tushit

## Slide / Section 2 — Problem

- Routine files are hard to search manually.
- Different departments use different layouts.
- Students and teachers repeatedly inspect static documents.
- Identifying free classrooms is time-consuming.
- Administrators need a review step before schedule data becomes live.

## Slide / Section 3 — Solution

The system:

- Parses routine files
- Stores structured schedule data
- Supports admin review/publish
- Creates personal student and teacher routines
- Finds available classrooms
- Supports public routine search

## Slide / Section 4 — Architecture

```text
Browser
  |
Flask Application
  |
  +-- Auth
  +-- Admin
  +-- Student
  +-- Teacher
  +-- Public Search
  |
Parser / Validation Layer
  |
SQLAlchemy
  |
MySQL
```

## Slide / Section 5 — Routine Processing

```text
Upload
-> Extract
-> Department Parser
-> Staging
-> Validation
-> Review
-> Publish
-> Live Features
```

## Slide / Section 6 — User Roles

- Admin
- Student
- Teacher
- Public visitor

## Slide / Section 7 — Admin Features

- User
- Department
- Semester
- Faculty
- Classroom
- Routine lifecycle

## Slide / Section 8 — Student & Teacher Features

- Dashboard
- Personal routine
- Today's classes
- Next class
- Classroom Finder

## Slide / Section 9 — Public Search

- Teacher search
- Student section search
- No student identity exposure

## Slide / Section 10 — Testing

Show the tested lifecycle:

```text
Publish -> visible everywhere
Unpublish -> disappears everywhere
Republish -> returns everywhere
```

## Slide / Section 11 — Limitations / Future Work

Current limitation:

- Conflict detection is outside final scope.

Future possibilities:

- Conflict detection
- Notifications
- Calendar export
- Room booking
- Mobile application
- Production deployment

## Slide / Section 12 — Conclusion

Centralized academic routine processing and classroom availability for visitors, students, teachers, and administrators.
