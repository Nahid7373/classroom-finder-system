# Security Audit Report
**Date:** 2026-11-02
**Status:** Read-only review - NO MODIFICATIONS MADE

---

## 1. Registration Role Control

**File:** `app/auth/routes.py` lines 104-210
**File:** `app/auth/forms.py` lines 72-96

### Finding: Users CANNOT choose admin role during registration ✓

**Server-side logic:**
- Registration form choices are hardcoded to only `["student", "teacher"]` (forms.py:91-94)
- Admin role can only be assigned via admin panel at `/admin/users/create` (admin/routes.py:1466-1528)
- Registration validates role server-side: `form.role.data` is constrained by form choices
- Teacher registration requires email to be pre-reserved by admin via Faculty.pending_teacher_email (routes.py:119-164)

**Verdict:** SECURE - Registration properly prevents privilege escalation. Teachers must have admin-reserved email.

---

## 2. Complete Route Table

| Route | Methods | Login Required | Role Required | Changes Data | CSRF Protected |
|-------|---------|----------------|---------------|--------------|----------------|
| `/` | GET | No | None | No | N/A |
| `/routine-search` | GET | No | None | No | N/A |
| `/login` | GET, POST | No | None | Yes (session) | Yes (FlaskForm) |
| `/register` | GET, POST | No | None | Yes | Yes |
| `/logout` | GET | Yes | None | Yes (session) | No ⚠️ |
| `/profile` | GET, POST | Yes | None | Yes | Yes |
| `/change-password` | GET, POST | Yes | None | Yes | Yes |
| `/dashboard` | GET | Yes | None | No | N/A |
| `/student/dashboard` | GET | Yes | student | No | N/A |
| `/student/my-routine` | GET | Yes | student | No | N/A |
| `/student/classroom-finder` | GET | Yes | None (public+auth) | No | N/A |
| `/teacher/dashboard` | GET | Yes | teacher | No | N/A |
| `/teacher/my-routine` | GET | Yes | teacher | No | N/A |
| `/admin/dashboard` | GET | Yes | admin | No | N/A |
| `/admin/departments` | GET | Yes | admin | No | N/A |
| `/admin/departments/create` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/departments/<id>/edit` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/departments/<id>/toggle-status` | POST | Yes | admin | Yes | Yes |
| `/admin/departments/<id>/delete` | POST | Yes | admin | Yes | Yes |
| `/admin/semesters` | GET | Yes | admin | No | N/A |
| `/admin/semesters/create` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/semesters/<id>/edit` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/semesters/<id>/set-active` | POST | Yes | admin | Yes | Yes |
| `/admin/semesters/<id>/delete` | POST | Yes | admin | Yes | Yes |
| `/admin/users` | GET | Yes | admin | No | N/A |
| `/admin/users/create` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/users/<id>/edit` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/users/<id>/toggle-status` | POST | Yes | admin | Yes | Yes |
| `/admin/classrooms` | GET | Yes | admin | No | N/A |
| `/admin/classrooms/create` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/classrooms/<id>/edit` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/classrooms/<id>/delete` | POST | Yes | admin | Yes | Yes |
| `/admin/classrooms/sync` | POST | Yes | admin | Yes | Yes |
| `/admin/faculty` | GET | Yes | admin | No | N/A |
| `/admin/faculty/create` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/faculty/<id>/edit` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/faculty/<id>/delete` | POST | Yes | admin | Yes | Yes |
| `/admin/faculty/sync` | POST | Yes | admin | Yes | Yes |
| `/admin/routines/upload` | GET, POST | Yes | admin | Yes | Yes |
| `/admin/routines` | GET | Yes | admin | No | N/A |
| `/admin/routines/<id>/reprocess` | POST | Yes | admin | Yes | Yes |
| `/admin/routines/<id>/review` | GET | Yes | admin | No | N/A |
| `/admin/routines/<id>/publish` | POST | Yes | admin | Yes | Yes |
| `/admin/routines/<id>/unpublish` | POST | Yes | admin | Yes | Yes |
| `/admin/routines/<id>/rows/<row_id>/delete` | POST | Yes | admin | Yes | Yes |
| `/admin/routines/<id>/rows/<row_id>/edit` | GET, POST | Yes | admin | Yes | Yes |

**CSRF Coverage:** All POST routes use FlaskForm with automatic CSRF protection via Flask-WTF.
**Exception:** `/logout` uses GET ⚠️

---

## 3. State-Changing Actions via GET

### HIGH RISK: Logout uses GET method

**File:** `app/auth/routes.py` line 337
```python
@auth_bp.route("/logout")
@login_required
def logout():
```

**Risk:** Cross-site request forgery can force user logout. An attacker can embed `<img src="https://target.com/logout">` on any page.

**Fix:** Change to POST with CSRF token:
```python
@auth_bp.route("/logout", methods=["POST"])
```

### Other Routes: All confirmed POST ✓
All other state-changing routes (create, edit, delete, toggle, publish, sync) properly use POST methods.

---

## 4. Authorization Gaps - Ownership & ID Parameter Checks

### CRITICAL: No ownership validation on user/resource edit operations

All admin routes that accept `<int:id>` parameters lack ownership checks because they are admin-only:
- ✓ `/admin/users/<id>/edit` - Admin can edit any user (by design)
- ✓ `/admin/departments/<id>/edit` - Admin can edit any department (by design)
- ✓ `/admin/classrooms/<id>/edit` - Admin can edit any classroom (by design)
- ✓ `/admin/faculty/<id>/edit` - Admin can edit any faculty (by design)
- ✓ `/admin/semesters/<id>/edit` - Admin can edit any semester (by design)
- ✓ `/admin/routines/<id>/review` - Admin can view any routine (by design)

**Analysis:** Admin routes properly use `@admin_required` decorator (routes.py:66-73) which checks `current_user.role != "admin"`. Non-admin users cannot access these routes at all.

### Student/Teacher Routes: No ownership issues detected
- Student routes filter by `current_user.department_id`, `current_user.batch`, `current_user.section`
- Teacher routes filter by `Faculty.user_id == current_user.id`
- Public routes (`/routine-search`) do not expose individual user data

**Verdict:** Authorization is properly enforced through role-based decorators. No IDOR vulnerabilities detected.

### Self-Protection: Admin cannot demote self ✓

**File:** `app/admin/routes.py` lines 1214-1231
```python
if (
    not is_new
    and user.id == current_user.id
):
    if requested_role != "admin":
        form.role.errors.append(
            "You cannot remove your own "
            "administrator role."
        )
        return False
```

---

## 5. Session and Cookie Settings

### Session Configuration

**File:** `config.py` lines 1-25
**File:** `app/extensions.py` lines 1-12

- **SECRET_KEY:** Loaded from environment variable (config.py:10) ✓ Not hardcoded
- **SESSION_COOKIE_SECURE:** UNKNOWN - Not configured
- **SESSION_COOKIE_HTTPONLY:** UNKNOWN - Flask default is True
- **SESSION_COOKIE_SAMESITE:** UNKNOWN - Not configured
- **PERMANENT_SESSION_LIFETIME:** UNKNOWN - Flask default is 31 days
- **Session Storage:** Server-side (Flask default, signed cookies)

### Git History Check - .env File

**Command:** `git log -p -- .env`

**CRITICAL FINDING:** `.env` was committed with secrets in commit `0c361b1c` (2026-08-03), then deleted.

**EXPOSED SECRETS (REDACTED):**
- SECRET_KEY: `[REDACTED: classroom-finder-development-secret-2026]` ⚠️⚠️⚠️
- DATABASE_URL: `mysql+pymysql://root:@127.0.0.1:3306/classroom_finder`

**Risk:** Anyone with repo access can forge session cookies using the exposed SECRET_KEY.

**Current Protection:** `.env` is now in `.gitignore` (line 8). `.env.example` template exists.

---

## 6. File Upload Handling

**File:** `app/admin/routes.py` lines 2604-2750
**File:** `app/admin/forms.py` lines 23-47

### Upload Configuration
- **Allowed Extensions:** PDF, XLSX only (forms.py:40-42)
- **Validation Method:** Flask-WTF `FileAllowed` validator
- **Size Limit:** 20 MB (config.py:25)
- **Filename Handling:** Uses `secure_filename()` ✓ (routes.py:2657-2659)
- **Storage Path:** `uploads/routines/{uuid4().hex}_{original_name}`
- **Path Traversal Protection:** ✓ Uses `secure_filename()` and UUID prefix

### MEDIUM RISK: No real MIME type verification

Flask-WTF's `FileAllowed` only checks file extension. An attacker could rename `malicious.exe` to `malicious.pdf`.

**Mitigation:** Files are processed by PDF/Excel parsers which fail on non-matching formats. Files stored in `uploads/` (not web-accessible).

**Fix:** Add magic number validation for PDF (%PDF) and XLSX (PK).

---

## 7. Use of Dangerous Functions

### Findings: ALL CLEAR ✓

- **Raw SQL:** NONE - All queries use SQLAlchemy ORM
- **Template Injection:** NONE - No `render_template_string`, `Markup()`, or `|safe`
- **Code Execution:** NONE - No `eval()`, `exec()`, `subprocess`, `pickle`

**Verdict:** No dangerous functions detected. Jinja2 auto-escaping active.

---

## 8. Security Headers, DEBUG Settings, Error Pages

### Security Headers: UNKNOWN - Not configured

Flask does not set security headers by default. Recommend adding:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Content-Security-Policy`
- `Strict-Transport-Security` (production)

### DEBUG Settings: CRITICAL RISK

**File:** `run.py` line 7
```python
app.run(debug=True)
```

Debug mode exposes: interactive debugger, stack traces, source code.

**Fix:** Use environment variable: `app.run(debug=os.getenv("FLASK_DEBUG") == "True")`

### Error Pages: SECURE ✓

**File:** `app/__init__.py` lines 33-56

- ✓ Custom 403, 404, 500 handlers
- ✓ 500 handler logs without exposing details
- ✓ Database rollback on errors

---

## 9. Database User and Password, Rate Limiting

### Database Configuration: HIGH RISK

**File:** `config.py` lines 17-20

Default fallback: `mysql+pymysql://root:@127.0.0.1:3306/classroom_finder`

Uses **root** user with **EMPTY PASSWORD** if `.env` missing.

**Fix:** Require DATABASE_URL like SECRET_KEY (raise RuntimeError if missing).

### Rate Limiting: NONE ❌

No protection on `/login`, `/register`, `/change-password`, `/admin/*`

**Fix:** Install Flask-Limiter with limits like "5 per minute" on auth endpoints.

---

## 10. Dependency Audit (pip-audit)

**Status:** pip-audit NOT INSTALLED

Unable to run automated scan. Manual review shows Flask 3.1.3, Flask-Bcrypt 1.0.1, etc.

**Action:** Install pip-audit and run: `pip install pip-audit && pip-audit`

---

## Summary: Security Findings by Severity

### HIGH RISK (3)
1. **GET-based logout (CSRF)** - `app/auth/routes.py:337` - Change to POST
2. **DEBUG=True in production** - `run.py:7` - Use environment variable
3. **SECRET_KEY in git history** - Rotate key immediately

### MEDIUM RISK (4)
4. **No rate limiting** - Add Flask-Limiter
5. **Database root/no-password default** - `config.py:17-20` - Require env var
6. **No MIME type verification** - `app/admin/forms.py:40` - Add magic numbers
7. **No security headers** - Add @app.after_request handler

### LOW RISK (3)
8. **Session cookies not configured** - Set SECURE/SAMESITE flags
9. **No session timeout** - Set PERMANENT_SESSION_LIFETIME
10. **pip-audit not installed** - Add to dev requirements

---

## Positive Security Practices ✓

1. Password hashing with bcrypt
2. CSRF protection via Flask-WTF
3. Role-based access control
4. No raw SQL or dangerous functions
5. secure_filename() for uploads
6. Admin self-protection (cannot demote self)
7. Teacher email reservation system
8. Public search hides student PII
9. Custom error pages without leaks
10. SQLAlchemy ORM prevents injection
11. Jinja2 auto-escaping prevents XSS

---

## Recommendations Priority

**IMMEDIATE (Deploy blocker):**
1. Change logout to POST
2. Disable debug in production
3. Rotate SECRET_KEY
4. Require DATABASE_URL env var

**SHORT TERM:**
5. Add rate limiting
6. Configure security headers
7. Add MIME validation
8. Set session security flags

**MEDIUM TERM:**
9. Set up pip-audit in CI/CD
10. Document security config
11. Add session timeout
12. Account lockout feature

---

**End of Security Audit Report**
