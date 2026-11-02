import base64
from datetime import datetime, time
import hashlib
from pathlib import Path
import json
import re
import runpy
import sys

import pytest
from cryptography.hazmat.primitives import serialization

from app import create_app
from app.extensions import db
from app.models import (
    ClassEvent,
    ClassEventAudience,
    Department,
    Faculty,
    NotificationPreference,
    PushSubscription,
    ReminderDelivery,
    RoutineImport,
    Semester,
    User,
)
from app.notifications.service import (
    _due_occurrences,
    is_supported_push_endpoint,
    parse_push_subscription,
)
from app.notifications import service as notification_service
from app.time_utils import campus_now
from config import Config


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(
        Config,
        "SQLALCHEMY_DATABASE_URI",
        "sqlite://",
    )
    application = create_app()
    application.config.update(
        TESTING=True,
        VAPID_PUBLIC_KEY="",
        VAPID_PRIVATE_KEY="",
        VAPID_SUBJECT="",
    )

    with application.app_context():
        db.create_all()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


def _encoded(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _add_student():
    department = Department(
        department_code="CSE",
        department_name="Computer Science",
    )
    user = User(
        full_name="Test Student",
        email="student@example.test",
        password_hash="not-used",
        role="student",
        batch="65",
        section="A",
    )
    db.session.add_all([department, user])
    db.session.flush()
    user.department_id = department.id
    db.session.commit()
    return user


def test_push_endpoints_are_restricted_to_known_https_services():
    assert is_supported_push_endpoint(
        "https://fcm.googleapis.com/fcm/send/example"
    )
    assert is_supported_push_endpoint(
        "https://updates.push.services.mozilla.com/push/example"
    )
    assert not is_supported_push_endpoint(
        "http://fcm.googleapis.com/fcm/send/example"
    )
    assert not is_supported_push_endpoint(
        "https://example.test/push"
    )
    assert not is_supported_push_endpoint(
        "https://fcm.googleapis.com.example.test/push"
    )


def test_parse_subscription_checks_keys_and_hashes_endpoint():
    endpoint = "https://fcm.googleapis.com/fcm/send/example"
    subscription = parse_push_subscription(
        {
            "endpoint": endpoint,
            "keys": {
                "p256dh": _encoded(b"\x04" + b"k" * 64),
                "auth": _encoded(b"a" * 16),
            },
        }
    )

    assert subscription["endpoint"] == endpoint
    assert len(subscription["endpoint_hash"]) == 64

    with pytest.raises(ValueError, match="public key"):
        parse_push_subscription(
            {
                "endpoint": endpoint,
                "keys": {
                    "p256dh": _encoded(b"short"),
                    "auth": _encoded(b"a" * 16),
                },
            }
        )


def test_campus_clock_resolves_configured_timezone_on_windows(app):
    with app.app_context():
        app.config["APP_TIMEZONE"] = "Asia/Dhaka"
        now_value = campus_now()

    assert now_value.tzinfo is None
    assert now_value.hour in range(24)


def test_vapid_generator_writes_private_key_and_prints_public_key(
    tmp_path,
    monkeypatch,
    capsys,
):
    private_key_path = tmp_path / "vapid_private.pem"
    script_path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "generate_vapid_keys.py"
    )
    generator = runpy.run_path(str(script_path))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "generate_vapid_keys.py",
            "--output",
            str(private_key_path),
        ],
    )

    generator["main"]()

    private_key = serialization.load_pem_private_key(
        private_key_path.read_bytes(),
        password=None,
    )
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    assert f"VAPID_PUBLIC_KEY={_encoded(public_key)}" in capsys.readouterr().out


def test_due_occurrences_include_only_timely_published_classes(app):
    with app.app_context():
        admin = User(
            full_name="Admin",
            email="admin@example.test",
            password_hash="not-used",
            role="admin",
        )
        department = Department(
            department_code="CSE",
            department_name="Computer Science",
        )
        semester = Semester(
            semester_name="Spring",
            is_active=True,
        )
        db.session.add_all([admin, department, semester])
        db.session.flush()

        routine_import = RoutineImport(
            department_id=department.id,
            semester_id=semester.id,
            uploaded_by=admin.id,
            file_name="routine.pdf",
            file_type="pdf",
            status="published",
        )
        db.session.add(routine_import)
        db.session.flush()

        due_event = ClassEvent(
            routine_import_id=routine_import.id,
            semester_id=semester.id,
            source_department_id=department.id,
            day_of_week="Monday",
            start_time=time(9, 55),
            end_time=time(10, 40),
            class_type="theory",
        )
        too_early_event = ClassEvent(
            routine_import_id=routine_import.id,
            semester_id=semester.id,
            source_department_id=department.id,
            day_of_week="Monday",
            start_time=time(9, 57),
            end_time=time(10, 40),
            class_type="theory",
        )
        db.session.add_all([due_event, too_early_event])
        db.session.commit()

        occurrences = _due_occurrences(
            datetime(2026, 3, 16, 9, 40),
            15,
            semester.id,
        )

        assert [(event.id, class_date) for event, class_date in occurrences] == [
            (due_event.id, datetime(2026, 3, 16).date())
        ]


def test_subscription_endpoint_requires_csrf_and_supports_opt_out(
    app,
    tmp_path,
):
    with app.app_context():
        user = _add_student()
        user_id = user.id

    private_key_path = tmp_path / "vapid_private.pem"
    private_key_path.write_text("test-only key", encoding="ascii")
    app.config.update(
        VAPID_PUBLIC_KEY=_encoded(b"\x04" + b"k" * 64),
        VAPID_PRIVATE_KEY=str(private_key_path),
        VAPID_SUBJECT="mailto:maintainer@example.test",
    )
    client = app.test_client()
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True

    response = client.get("/notifications")
    assert response.status_code == 200
    csrf_match = re.search(
        r'name="csrf_token" type="hidden" value="([^"]+)"',
        response.get_data(as_text=True),
    )
    assert csrf_match is not None
    csrf_token = csrf_match.group(1)

    endpoint = "https://fcm.googleapis.com/fcm/send/test-device"
    payload = {
        "subscription": {
            "endpoint": endpoint,
            "keys": {
                "p256dh": _encoded(b"\x04" + b"k" * 64),
                "auth": _encoded(b"a" * 16),
            },
        },
        "lead_minutes": 15,
    }

    response = client.post(
        "/notifications/subscriptions",
        json=payload,
    )
    assert response.status_code == 400

    response = client.post(
        "/notifications/subscriptions",
        json=payload,
        headers={"X-CSRFToken": csrf_token},
    )
    assert response.status_code == 200

    with app.app_context():
        preference = db.session.get(
            NotificationPreference,
            user_id,
        )
        assert preference.enabled is True
        assert preference.lead_minutes == 15
        assert PushSubscription.query.filter_by(
            user_id=user_id
        ).count() == 1

    response = client.post(
        "/notifications/disable",
        json={},
        headers={"X-CSRFToken": csrf_token},
    )
    assert response.status_code == 200

    with app.app_context():
        preference = db.session.get(
            NotificationPreference,
            user_id,
        )
        assert preference.enabled is False
        assert PushSubscription.query.filter_by(
            user_id=user_id
        ).count() == 0


def test_dispatch_sends_once_to_matching_student_and_linked_teacher(
    app,
    monkeypatch,
    tmp_path,
):
    sent = []

    def fake_webpush(**kwargs):
        sent.append(kwargs)
        return "sent"

    monkeypatch.setattr(
        notification_service,
        "webpush",
        fake_webpush,
    )
    private_key_path = tmp_path / "vapid_private.pem"
    private_key_path.write_text("test-only key", encoding="ascii")
    app.config.update(
        VAPID_PUBLIC_KEY=_encoded(b"\x04" + b"k" * 64),
        VAPID_PRIVATE_KEY=str(private_key_path),
        VAPID_SUBJECT="mailto:maintainer@example.test",
    )

    with app.app_context():
        matching_student = _add_student()
        department = db.session.get(
            Department,
            matching_student.department_id,
        )
        other_student = User(
            full_name="Other Student",
            email="other@example.test",
            password_hash="not-used",
            role="student",
            department_id=department.id,
            batch="66",
            section="B",
        )
        admin = User(
            full_name="Admin",
            email="admin@example.test",
            password_hash="not-used",
            role="admin",
        )
        teacher = User(
            full_name="Test Teacher",
            email="teacher@example.test",
            password_hash="not-used",
            role="teacher",
        )
        semester = Semester(
            semester_name="Spring",
            is_active=True,
        )
        db.session.add_all([other_student, admin, semester, teacher])
        db.session.flush()
        faculty = Faculty(
            department_id=department.id,
            user_id=teacher.id,
            short_name="T1",
        )
        db.session.add(faculty)
        db.session.flush()
        routine_import = RoutineImport(
            department_id=department.id,
            semester_id=semester.id,
            uploaded_by=admin.id,
            file_name="routine.pdf",
            file_type="pdf",
            status="published",
        )
        db.session.add(routine_import)
        db.session.flush()
        event = ClassEvent(
            routine_import_id=routine_import.id,
            semester_id=semester.id,
            source_department_id=department.id,
            faculty_id=faculty.id,
            day_of_week="Monday",
            start_time=time(9, 55),
            end_time=time(10, 40),
            class_type="theory",
            course_raw="CSE 101",
        )
        db.session.add(event)
        db.session.flush()
        db.session.add(
            ClassEventAudience(
                class_event_id=event.id,
                student_department_id=department.id,
                batch="65",
                section="A",
            )
        )

        for user in (
            matching_student,
            other_student,
            teacher,
        ):
            db.session.add(
                NotificationPreference(
                    user_id=user.id,
                    enabled=True,
                    lead_minutes=15,
                )
            )
            endpoint = (
                "https://fcm.googleapis.com/fcm/send/"
                f"device-{user.id}"
            )
            db.session.add(
                PushSubscription(
                    user_id=user.id,
                    endpoint=endpoint,
                    endpoint_hash=hashlib.sha256(
                        endpoint.encode("utf-8")
                    ).hexdigest(),
                    p256dh=_encoded(b"\x04" + b"k" * 64),
                    auth=_encoded(b"a" * 16),
                )
            )
        db.session.commit()

        counts = notification_service.dispatch_due_reminders(
            now_value=datetime(2026, 3, 16, 9, 40)
        )

        assert counts["delivered"] == 2
        assert len(sent) == 2
        destinations = {
            json.loads(push["data"])["url"]
            for push in sent
        }
        assert destinations == {
            "/student/my-routine",
            "/teacher/my-routine",
        }
        assert ReminderDelivery.query.filter_by(
            status="delivered"
        ).count() == 2

        repeated_counts = notification_service.dispatch_due_reminders(
            now_value=datetime(2026, 3, 16, 9, 40)
        )

        assert repeated_counts["skipped"] == 2
        assert len(sent) == 2
