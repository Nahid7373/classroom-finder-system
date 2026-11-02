import base64
import binascii
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from flask import current_app
from pywebpush import WebPushException, webpush
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    ClassEvent,
    ClassEventAudience,
    Faculty,
    NotificationPreference,
    PushSubscription,
    ReminderDelivery,
    RoutineImport,
    Semester,
    User,
)
from app.time_utils import campus_now


LEAD_MINUTES = (5, 10, 15, 30)
MAX_SUBSCRIPTIONS_PER_USER = 10
MAX_ENDPOINT_LENGTH = 2048
MAX_RETRY_DELAY = timedelta(minutes=5)
MAX_ATTEMPTS = 3
RETRY_DELAY = timedelta(minutes=2)
EARLY_WINDOW = timedelta(minutes=1)
LATE_WINDOW = timedelta(minutes=5)
BASE64URL_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")
DAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


def is_supported_push_endpoint(endpoint: str) -> bool:
    if not isinstance(endpoint, str) or len(endpoint) > MAX_ENDPOINT_LENGTH:
        return False

    try:
        parsed = urlsplit(endpoint)
        hostname = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError:
        return False

    if (
        parsed.scheme != "https"
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
    ):
        return False

    return (
        hostname == "fcm.googleapis.com"
        or hostname == "push.services.mozilla.com"
        or hostname.endswith(".push.services.mozilla.com")
        or hostname.endswith(".push.apple.com")
        or hostname.endswith(".notify.windows.com")
    )


def parse_push_subscription(payload):
    if not isinstance(payload, dict):
        raise ValueError("A browser subscription is required.")

    endpoint = payload.get("endpoint")
    keys = payload.get("keys")
    if not isinstance(endpoint, str) or not is_supported_push_endpoint(
        endpoint
    ):
        raise ValueError("The browser push endpoint is not supported.")
    if not isinstance(keys, dict):
        raise ValueError("The browser subscription keys are missing.")

    p256dh = keys.get("p256dh")
    auth = keys.get("auth")
    if not _is_valid_key(p256dh, expected_length=65):
        raise ValueError("The browser public key is invalid.")
    if not _is_valid_key(auth, expected_length=16):
        raise ValueError("The browser authentication key is invalid.")

    return {
        "endpoint": endpoint,
        "endpoint_hash": hashlib.sha256(
            endpoint.encode("utf-8")
        ).hexdigest(),
        "p256dh": p256dh,
        "auth": auth,
    }


def _is_valid_key(value, expected_length: int) -> bool:
    if (
        not isinstance(value, str)
        or not value
        or not BASE64URL_PATTERN.fullmatch(value)
    ):
        return False

    try:
        decoded = base64.urlsafe_b64decode(
            value + "=" * (-len(value) % 4)
        )
    except (ValueError, binascii.Error):
        return False

    if len(decoded) != expected_length:
        return False

    return expected_length != 65 or decoded[0] == 4


def is_valid_vapid_public_key(value: str) -> bool:
    return _is_valid_key(value, expected_length=65)


def is_push_configured() -> bool:
    public_key = current_app.config.get("VAPID_PUBLIC_KEY")
    private_key = current_app.config.get("VAPID_PRIVATE_KEY")
    subject = current_app.config.get("VAPID_SUBJECT") or ""
    return bool(
        is_valid_vapid_public_key(public_key)
        and private_key
        and Path(private_key).is_file()
        and subject.startswith("mailto:")
        and "replace-with" not in subject.lower()
    )


def _published_semester():
    active_semester = (
        Semester.query
        .filter_by(is_active=True)
        .order_by(Semester.id.desc())
        .first()
    )
    if active_semester is not None:
        return active_semester

    return (
        db.session.query(Semester)
        .join(ClassEvent, ClassEvent.semester_id == Semester.id)
        .join(
            RoutineImport,
            RoutineImport.id == ClassEvent.routine_import_id,
        )
        .filter(RoutineImport.status == "published")
        .order_by(Semester.id.desc())
        .first()
    )


def _due_occurrences(
    now_value: datetime,
    lead_minutes: int,
    semester_id: int,
):
    fire_start = now_value - LATE_WINDOW
    fire_end = now_value + EARLY_WINDOW
    class_start = fire_start + timedelta(minutes=lead_minutes)
    class_end = fire_end + timedelta(minutes=lead_minutes)
    occurrences = []

    current_date = class_start.date()
    while current_date <= class_end.date():
        if current_date == class_start.date():
            earliest_time = class_start.time()
        else:
            earliest_time = time.min

        if current_date == class_end.date():
            latest_time = class_end.time()
        else:
            latest_time = time.max

        day_name = DAYS[current_date.weekday()]
        events = (
            ClassEvent.query
            .join(
                RoutineImport,
                RoutineImport.id == ClassEvent.routine_import_id,
            )
            .filter(
                RoutineImport.status == "published",
                ClassEvent.semester_id == semester_id,
                ClassEvent.day_of_week == day_name,
                ClassEvent.start_time >= earliest_time,
                ClassEvent.start_time <= latest_time,
            )
            .order_by(ClassEvent.start_time)
            .all()
        )

        for event in events:
            starts_at = datetime.combine(
                current_date,
                event.start_time,
            )
            fires_at = starts_at - timedelta(minutes=lead_minutes)
            if (
                starts_at > now_value
                and fire_start <= fires_at <= fire_end
            ):
                occurrences.append((event, current_date))

        current_date += timedelta(days=1)

    return occurrences


def _student_key(user):
    return (
        user.department_id,
        _normalize(user.batch),
        _normalize(user.section),
    )


def _normalize(value) -> str:
    return " ".join(str(value or "").strip().upper().split())


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _configured_push_settings():
    settings = {
        "public_key": current_app.config.get("VAPID_PUBLIC_KEY"),
        "private_key": current_app.config.get("VAPID_PRIVATE_KEY"),
        "subject": current_app.config.get("VAPID_SUBJECT"),
    }
    if not is_push_configured():
        raise RuntimeError(
            "Browser reminders require a valid VAPID public key, a private "
            "key file, and a real VAPID_SUBJECT mailto address."
        )
    return settings


def dispatch_due_reminders(now_value=None):
    push_settings = _configured_push_settings()
    now_value = now_value or campus_now()
    utc_now = _utc_now_naive()
    counts = {
        "delivered": 0,
        "expired": 0,
        "failed": 0,
        "skipped": 0,
    }

    preferences_and_users = (
        db.session.query(NotificationPreference, User)
        .join(User, User.id == NotificationPreference.user_id)
        .filter(
            NotificationPreference.enabled.is_(True),
            User.is_enabled.is_(True),
            User.role.in_(("student", "teacher")),
        )
        .all()
    )
    if not preferences_and_users:
        return counts

    semester = _published_semester()
    if semester is None:
        return counts

    preference_by_user_id = {
        user.id: preference
        for preference, user in preferences_and_users
    }
    user_by_id = {
        user.id: user
        for _, user in preferences_and_users
    }
    users_by_lead = {}
    students_by_audience = {}
    for preference, user in preferences_and_users:
        users_by_lead.setdefault(
            preference.lead_minutes,
            [],
        ).append(user)
        if user.role == "student":
            students_by_audience.setdefault(
                _student_key(user),
                [],
            ).append(user.id)

    user_ids = list(preference_by_user_id)
    faculties = (
        Faculty.query
        .filter(Faculty.user_id.in_(user_ids))
        .all()
    )
    teacher_by_faculty_id = {
        faculty.id: faculty.user_id
        for faculty in faculties
        if faculty.user_id is not None
    }
    teacher_by_short_name = {}
    for faculty in faculties:
        if faculty.user_id is not None:
            teacher_by_short_name.setdefault(
                _normalize(faculty.short_name),
                set(),
            ).add(faculty.user_id)

    subscriptions_by_user = {}
    subscriptions = (
        PushSubscription.query
        .filter(PushSubscription.user_id.in_(user_ids))
        .all()
    )
    for subscription in subscriptions:
        subscriptions_by_user.setdefault(
            subscription.user_id,
            [],
        ).append(subscription)

    for lead_minutes in users_by_lead:
        occurrences = _due_occurrences(
            now_value,
            lead_minutes,
            semester.id,
        )
        event_ids = [event.id for event, _ in occurrences]
        audiences_by_event = {}
        if event_ids:
            audiences = (
                ClassEventAudience.query
                .filter(ClassEventAudience.class_event_id.in_(event_ids))
                .all()
            )
            for audience in audiences:
                audiences_by_event.setdefault(
                    audience.class_event_id,
                    [],
                ).append(audience)

        for event, class_date in occurrences:
            recipient_ids = set()
            teacher_user_id = teacher_by_faculty_id.get(
                event.faculty_id
            )
            if teacher_user_id is not None:
                preference = preference_by_user_id.get(teacher_user_id)
                if (
                    preference is not None
                    and preference.lead_minutes == lead_minutes
                ):
                    recipient_ids.add(teacher_user_id)
            elif event.faculty_id is None:
                for teacher_user_id in teacher_by_short_name.get(
                    _normalize(event.faculty_raw),
                    set(),
                ):
                    preference = preference_by_user_id.get(
                        teacher_user_id
                    )
                    if (
                        preference is not None
                        and preference.lead_minutes == lead_minutes
                    ):
                        recipient_ids.add(teacher_user_id)

            for audience in audiences_by_event.get(event.id, []):
                recipient_ids.update(
                    students_by_audience.get(
                        (
                            audience.student_department_id,
                            _normalize(audience.batch),
                            _normalize(audience.section),
                        ),
                        [],
                    )
                )

            for user_id in recipient_ids:
                preference = preference_by_user_id[user_id]
                if preference.lead_minutes != lead_minutes:
                    continue
                for subscription in subscriptions_by_user.get(
                    user_id,
                    [],
                ):
                    result = _send_reminder(
                        subscription,
                        user_by_id[user_id].role,
                        event,
                        class_date,
                        push_settings,
                        utc_now,
                    )
                    counts[result] += 1

    return counts


def _send_reminder(
    subscription: PushSubscription,
    user_role: str,
    event: ClassEvent,
    class_date: date,
    push_settings,
    utc_now: datetime,
) -> str:
    delivery = (
        ReminderDelivery.query
        .filter_by(
            push_subscription_id=subscription.id,
            class_event_id=event.id,
            class_date=class_date,
        )
        .with_for_update()
        .first()
    )

    if delivery is not None:
        if delivery.status == "delivered":
            return "skipped"
        if delivery.status == "sending":
            last_attempt = delivery.last_attempt_at
            if (
                last_attempt is not None
                and last_attempt > utc_now - MAX_RETRY_DELAY
            ):
                return "skipped"
        if (
            delivery.attempts >= MAX_ATTEMPTS
            or (
                delivery.next_attempt_at is not None
                and delivery.next_attempt_at > utc_now
            )
        ):
            return "skipped"
        delivery.status = "sending"
        delivery.attempts += 1
        delivery.last_attempt_at = utc_now
        delivery.next_attempt_at = None
    else:
        delivery = ReminderDelivery(
            push_subscription_id=subscription.id,
            class_event_id=event.id,
            class_date=class_date,
            status="sending",
            attempts=1,
            last_attempt_at=utc_now,
        )
        db.session.add(delivery)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return "skipped"

    if not is_supported_push_endpoint(subscription.endpoint):
        db.session.delete(delivery)
        db.session.delete(subscription)
        db.session.commit()
        return "expired"

    destination = (
        "/student/my-routine"
        if user_role == "student"
        else "/teacher/my-routine"
    )
    message = json.dumps(
        {
            "title": "Class starts soon",
            "body": (
                "Your next scheduled class is coming up. "
                "Open your routine for details."
            ),
            "url": destination,
        }
    )

    try:
        webpush(
            subscription_info={
                "endpoint": subscription.endpoint,
                "keys": {
                    "p256dh": subscription.p256dh,
                    "auth": subscription.auth,
                },
            },
            data=message,
            vapid_private_key=push_settings["private_key"],
            vapid_claims={"sub": push_settings["subject"]},
            ttl=600,
            timeout=10,
        )
    except WebPushException as error:
        status_code = getattr(error, "status_code", None)
        response = getattr(error, "response", None)
        if response is not None:
            status_code = getattr(response, "status_code", status_code)

        if status_code in (404, 410):
            db.session.delete(delivery)
            db.session.delete(subscription)
            db.session.commit()
            return "expired"

        delivery.status = "failed"
        if delivery.attempts < MAX_ATTEMPTS:
            delivery.next_attempt_at = (
                utc_now + RETRY_DELAY
            )
        db.session.commit()
        current_app.logger.warning(
            "Web push delivery failed with status %s.",
            status_code,
        )
        return "failed"

    delivery.status = "delivered"
    delivery.delivered_at = _utc_now_naive()
    db.session.commit()
    return "delivered"
