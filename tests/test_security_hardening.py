import io
import os
from pathlib import Path
import re
import subprocess
import sys

import fitz
from openpyxl import Workbook
import pytest

from app import create_app
from app.auth.forms import RegistrationForm
from app.extensions import db
from app.models import Department, Semester, User
from app.security.uploads import (
    routine_upload_path,
    validate_routine_file,
)
from config import Config


@pytest.fixture
def security_app(monkeypatch):
    monkeypatch.setattr(
        Config,
        "SQLALCHEMY_DATABASE_URI",
        "sqlite://",
    )
    application = create_app()
    application.config.update(TESTING=True)

    with application.app_context():
        db.create_all()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


def add_user(application, email="student@example.com"):
    with application.app_context():
        user = User(
            full_name="Security Test Student",
            email=email,
            role="student",
        )
        user.set_password("a-secure-test-password")
        db.session.add(user)
        db.session.commit()
        return user.id


def csrf_from_page(client, url="/login"):
    response = client.get(url)
    assert response.status_code == 200
    match = re.search(
        r'name="csrf_token"[^>]*value="([^"]+)"',
        response.get_data(as_text=True),
    )
    assert match is not None
    return match.group(1)


def login_client(client, user_id):
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True


def test_logout_is_post_only_and_requires_csrf(security_app):
    user_id = add_user(security_app)
    client = security_app.test_client()
    login_client(client, user_id)

    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 400

    token = csrf_from_page(client, "/student/dashboard")
    response = client.post(
        "/logout",
        headers={"X-CSRFToken": token},
    )
    assert response.status_code == 302
    assert response.location.endswith("/login")
    with client.session_transaction() as session:
        assert "_user_id" not in session


def test_login_rotates_session_and_rejects_external_next(security_app):
    user_id = add_user(security_app)
    client = security_app.test_client()
    token = csrf_from_page(
        client,
        "/login?next=%2F%2Fevil.example%2F",
    )
    with client.session_transaction() as session:
        session["pre_login_marker"] = "discard"

    response = client.post(
        "/login?next=%2F%2Fevil.example%2F",
        data={
            "email": "student@example.com",
            "password": "a-secure-test-password",
            "csrf_token": token,
        },
    )

    assert response.status_code == 302
    assert response.location.endswith("/student/dashboard")
    with client.session_transaction() as session:
        assert session.permanent
        assert "_user_id" in session
        assert "pre_login_marker" not in session

    set_cookies = response.headers.getlist("Set-Cookie")
    session_cookie = next(
        value for value in set_cookies if value.startswith("session=")
    )
    assert "HttpOnly" in session_cookie
    assert "SameSite=Lax" in session_cookie
    assert "Expires=" in session_cookie


def test_security_headers_and_nonce_protect_inline_scripts(security_app):
    response = security_app.test_client().get("/login")
    body = response.get_data(as_text=True)
    csp = response.headers["Content-Security-Policy"]
    nonce_match = re.search(r'<script nonce="([^"]+)"', body)

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert (
        response.headers["Referrer-Policy"]
        == "strict-origin-when-cross-origin"
    )
    assert "default-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert "unsafe-inline" not in csp.split("script-src", 1)[1].split(";", 1)[0]
    assert nonce_match is not None
    assert f"'nonce-{nonce_match.group(1)}'" in csp
    assert "Strict-Transport-Security" not in response.headers


def test_rate_limit_returns_a_friendly_429(security_app):
    client = security_app.test_client()
    token = csrf_from_page(client)
    responses = []
    for _ in range(11):
        responses.append(
            client.post(
                "/login",
                data={
                    "email": "unknown@example.com",
                    "password": "wrong-password",
                    "csrf_token": token,
                },
            )
        )

    assert responses[-1].status_code == 429
    assert "Too many attempts" in responses[-1].get_data(as_text=True)


def test_students_cannot_access_admin_or_teacher_dashboards(security_app):
    user_id = add_user(security_app)
    client = security_app.test_client()
    login_client(client, user_id)

    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/teacher/dashboard").status_code == 403


def test_upload_validation_checks_actual_pdf_and_xlsx_content(tmp_path):
    pdf_path = tmp_path / "routine.pdf"
    document = fitz.open()
    document.new_page()
    document.save(pdf_path)
    document.close()
    assert validate_routine_file(pdf_path) == "pdf"

    xlsx_path = tmp_path / "routine.xlsx"
    workbook = Workbook()
    workbook.active["A1"] = "Course"
    workbook.save(xlsx_path)
    assert validate_routine_file(xlsx_path) == "xlsx"

    renamed_text = tmp_path / "fake.pdf"
    renamed_text.write_text("not a PDF", encoding="ascii")
    with pytest.raises(ValueError, match="signature"):
        validate_routine_file(renamed_text)

    renamed_zip = tmp_path / "fake.xlsx"
    renamed_zip.write_bytes(b"PK\x03\x04not-an-xlsx-file")
    with pytest.raises(ValueError, match="valid XLSX"):
        validate_routine_file(renamed_zip)


def test_reprocess_paths_reject_traversal():
    with pytest.raises(ValueError, match="filename"):
        routine_upload_path("../secrets.txt")
    with pytest.raises(ValueError, match="filename"):
        routine_upload_path(r"..\secrets.txt")


def test_production_config_rejects_encoded_root_database_user():
    environment = os.environ.copy()
    environment.update(
        {
            "APP_ENV": "production",
            "SECRET_KEY": "test-production-secret-" * 2,
            "DATABASE_URL": (
                "mysql+pymysql://%72oot:password@localhost/classroom"
            ),
            "REDIS_URL": "redis://localhost:6379/0",
        }
    )
    result = subprocess.run(
        [sys.executable, "-c", "import config"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "must not use the MySQL root account" in result.stderr


def test_registration_cannot_assign_admin_role(security_app):
    with security_app.test_request_context():
        form = RegistrationForm()
        assert {value for value, _ in form.role.choices} == {
            "student",
            "teacher",
        }


def test_invalid_upload_is_rejected_before_parser_and_record_creation(
    security_app,
    monkeypatch,
    tmp_path,
):
    from app.admin import routes as admin_routes

    with security_app.app_context():
        department = Department(
            department_code="CSE",
            department_name="Computer Science",
        )
        semester = Semester(semester_name="Spring")
        admin = User(
            full_name="Test Admin",
            email="admin@example.test",
            role="admin",
            password_hash="not-used",
        )
        db.session.add_all([department, semester, admin])
        db.session.commit()
        department_id = department.id
        semester_id = semester.id
        admin_id = admin.id

    monkeypatch.setattr(
        admin_routes,
        "routine_upload_root",
        lambda: tmp_path,
    )
    monkeypatch.setattr(
        admin_routes,
        "routine_upload_path",
        lambda file_name: tmp_path / file_name,
    )
    client = security_app.test_client()
    login_client(client, admin_id)
    token = csrf_from_page(client, "/admin/routines/upload")
    response = client.post(
        "/admin/routines/upload",
        data={
            "department_id": str(department_id),
            "semester_id": str(semester_id),
            "csrf_token": token,
            "routine_file": (
                io.BytesIO(b"not a PDF"),
                "fake.pdf",
            ),
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    with security_app.app_context():
        from app.models import RoutineImport

        assert RoutineImport.query.count() == 0
    assert list(tmp_path.iterdir()) == []


def test_production_configuration_disables_debug_and_requires_redis():
    repository = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.update(
        {
            "APP_ENV": "production",
            "FLASK_DEBUG": "true",
            "SECRET_KEY": "x" * 48,
            "DATABASE_URL": (
                "mysql+pymysql://classroom_app:secret@localhost/classroom"
            ),
            "REDIS_URL": "rediss://localhost:6379/0",
        }
    )
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from config import Config; "
                "print(Config.DEBUG, Config.SESSION_COOKIE_SECURE, "
                "Config.REMEMBER_COOKIE_SECURE, "
                "Config.RATELIMIT_STORAGE_URI.startswith('rediss://'))"
            ),
        ],
        cwd=repository,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.strip() == "False True True True"
