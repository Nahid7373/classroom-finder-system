# Team Contribution

## Nahid — Lead Developer / Core Backend

Main responsibilities:

- Overall system architecture and Flask project structure
- Blueprint integration
- Routine PDF/Excel processing workflow
- Parser router
- Multi-department parsing
- Staging-row generation
- Validation workflow
- Routine review backend logic
- Routine publishing
- ClassEvent generation
- ClassEventAudience generation
- Routine reprocessing
- Unpublish / republish lifecycle
- Integration between schedule features
- Major backend debugging

### Viva Focus

Explain the complete routine flow:

```text
Upload -> Extract -> Parse -> Stage -> Validate -> Review -> Publish
       -> Student/Teacher/Public/Classroom views
       -> Unpublish -> Republish
```

---

## Tahmid — Database & Admin System

Main responsibilities:

- Database design
- SQLAlchemy relationships
- MySQL integration
- Flask-Migrate
- Admin dashboard
- User Management
- Department Management
- Semester Management
- Faculty Management
- Classroom Management
- Automatic faculty/classroom synchronization
- Teacher pre-registration email reservation
- Automatic teacher/faculty linking
- Role and admin restrictions
- Safe delete rules

### Viva Focus

Explain database relationships and how administrators manage users, departments, semesters, faculty, classrooms, and routine imports.

---

## Sadaf — Student & Teacher Modules

Main responsibilities:

- Student dashboard
- Student academic profile
- Student personal routine
- Today/weekly routine
- Teacher dashboard
- Teacher personal routine
- Teacher next-class logic
- Ongoing/upcoming/finished status
- Teacher/faculty account integration
- Classroom Finder
- Free/occupied room calculation
- 30/60/90-minute availability
- Next-class / free-until display

### Viva Focus

Explain how a logged-in student or teacher is matched with the correct published schedule and how classroom availability is calculated.

---

## Tushit — Public Search, UI, Testing & Documentation

Main responsibilities:

- Public Routine Search
- Teacher routine search
- Student section routine search
- Home page UI
- Navbar cleanup
- Responsive Bootstrap interface
- Search/filter UI
- 403 / 404 / 500 error pages
- Functional testing
- Role-based testing
- Final smoke testing
- README/documentation
- Demo preparation

### Viva Focus

Explain public search, responsive UI, privacy of student search, testing strategy, access control, and error handling.

---

## Recommended Presentation Order

```text
Nahid
-> Introduction
-> Architecture
-> Routine parser and lifecycle

Tahmid
-> Database
-> Admin management

Sadaf
-> Student
-> Teacher
-> Classroom Finder

Tushit
-> Public search
-> UI/testing/error handling
-> Conclusion
```
