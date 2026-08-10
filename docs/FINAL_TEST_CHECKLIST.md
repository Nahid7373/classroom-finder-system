# Final Test Checklist

Use this once before submission and once before the live presentation.

## Environment

- [ ] XAMPP MySQL starts successfully
- [ ] Virtual environment activates
- [ ] `pip` dependencies are installed
- [ ] `.env` exists locally
- [ ] `.env` is ignored by Git
- [ ] `flask --app run.py db upgrade` completes
- [ ] Application starts without traceback
- [ ] Home page opens

## Public Visitor

- [ ] Home page works
- [ ] Logged-out public search panel is visible
- [ ] Teacher routine search works
- [ ] Teacher short-name search works
- [ ] Student section routine search works
- [ ] Public search shows only published routine data
- [ ] Student personal identity is not publicly exposed
- [ ] Login works
- [ ] Registration page works

## Student

- [ ] Student can log in
- [ ] Student dashboard opens
- [ ] Profile displays academic information
- [ ] Department/batch/section is correct
- [ ] My Routine opens
- [ ] Weekly classes are correct
- [ ] Today's classes are correct
- [ ] Classroom Finder opens
- [ ] Free rooms display
- [ ] Occupied rooms display
- [ ] Duration filter works
- [ ] Free-until / next-class information works

## Teacher

- [ ] Teacher can log in
- [ ] Teacher is linked to the expected faculty
- [ ] Teacher dashboard opens
- [ ] Next class displays correctly
- [ ] Today's classes display correctly
- [ ] My Routine opens
- [ ] Weekly classes are correct
- [ ] Student audience/batch/section information displays
- [ ] Classroom Finder works

## Admin

- [ ] Admin dashboard opens
- [ ] User Management opens
- [ ] User search/filter works
- [ ] Add/edit user works
- [ ] Enable/disable user works
- [ ] Department Management opens
- [ ] Add/edit department works
- [ ] Department active/inactive works
- [ ] Semester Management opens
- [ ] Add/edit semester works
- [ ] Set Active works
- [ ] Faculty Management opens
- [ ] Teacher email reservation works
- [ ] Faculty/user link works
- [ ] Classroom Management opens
- [ ] Routine Imports opens

## Routine Lifecycle

- [ ] Upload known-good routine
- [ ] Parser completes
- [ ] Staging rows are created
- [ ] Review page opens
- [ ] Validation messages are understandable
- [ ] Edit staging row works
- [ ] Delete staging row works
- [ ] Reprocess works
- [ ] Publish works
- [ ] Student routine updates
- [ ] Teacher routine updates
- [ ] Public search updates
- [ ] Classroom Finder updates
- [ ] Unpublish works
- [ ] Live events disappear
- [ ] Staging rows remain
- [ ] Republish works
- [ ] Live events return

## Error Handling

- [ ] Invalid route shows custom 404
- [ ] Unauthorized role shows custom 403
- [ ] 500 handler is registered
- [ ] Database session rollback is present in 500 handler

## UI

- [ ] Navbar works on desktop
- [ ] Navbar collapses on smaller screen
- [ ] Logged-in home does not show “Search without logging in” card
- [ ] Logged-out home does show public-search information
- [ ] Admin Manage dropdown works
- [ ] Flash messages display correctly
- [ ] Tables are usable on small screens
- [ ] Buttons and forms are readable

## Git / Submission

- [ ] `git status` reviewed
- [ ] `.env` is not staged
- [ ] `venv/` is not staged
- [ ] `uploads/` is not staged
- [ ] Backup/test-only files are not staged
- [ ] README is present
- [ ] `docs/` is present
- [ ] Latest migrations are committed
- [ ] Final commit created
- [ ] Working tree is clean
- [ ] Repository backup exists
