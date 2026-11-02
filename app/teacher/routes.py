from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Blueprint,
    abort,
    render_template,
)
from flask_login import (
    current_user,
    login_required,
)
from sqlalchemy import and_, or_

from app.extensions import db
from app.time_utils import campus_now
from app.models import (
    ClassEvent,
    ClassEventAudience,
    Classroom,
    Department,
    Faculty,
    RoutineImport,
    Semester,
)


teacher_bp = Blueprint(
    "teacher",
    __name__,
    url_prefix="/teacher",
)


DAYS = (
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
)


DAY_INDEX = {
    day: index
    for index, day in enumerate(DAYS)
}


def teacher_required(view_function):
    @wraps(view_function)
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "teacher":
            abort(403)

        return view_function(*args, **kwargs)

    return wrapped_view


def normalize_text(value):
    if value is None:
        return ""

    return " ".join(
        str(value).strip().upper().split()
    )


def get_search_semester():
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
        .join(
            ClassEvent,
            ClassEvent.semester_id
            == Semester.id,
        )
        .join(
            RoutineImport,
            RoutineImport.id
            == ClassEvent.routine_import_id,
        )
        .filter(
            RoutineImport.status
            == "published"
        )
        .order_by(Semester.id.desc())
        .first()
    )


def get_teacher_faculty():
    return Faculty.query.filter_by(
        user_id=current_user.id
    ).first()


def get_teacher_routine_data(faculty):
    semester = get_search_semester()

    if semester is None or faculty is None:
        return semester, []

    normalized_short_name = (
        normalize_text(
            faculty.short_name
        )
    )

    events = (
        ClassEvent.query
        .join(
            RoutineImport,
            RoutineImport.id
            == ClassEvent.routine_import_id,
        )
        .filter(
            RoutineImport.status
            == "published",
            ClassEvent.semester_id
            == semester.id,
            or_(
                ClassEvent.faculty_id
                == faculty.id,
                and_(
                    ClassEvent.faculty_id.is_(
                        None
                    ),
                    db.func.upper(
                        db.func.trim(
                            ClassEvent.faculty_raw
                        )
                    )
                    == normalized_short_name,
                ),
            ),
        )
        .order_by(
            ClassEvent.start_time,
            ClassEvent.end_time,
            ClassEvent.course_raw,
        )
        .all()
    )

    event_ids = [
        event.id
        for event in events
    ]

    audiences_by_event = {
        event_id: []
        for event_id in event_ids
    }

    if event_ids:
        audiences = (
            ClassEventAudience.query
            .filter(
                ClassEventAudience
                .class_event_id
                .in_(event_ids)
            )
            .order_by(
                ClassEventAudience
                .class_event_id,
                ClassEventAudience.batch,
                ClassEventAudience.section,
            )
            .all()
        )

        department_by_id = {
            department.id: department
            for department in (
                Department.query.all()
            )
        }

        for audience in audiences:
            department = (
                department_by_id.get(
                    audience
                    .student_department_id
                )
            )

            audiences_by_event.setdefault(
                audience.class_event_id,
                [],
            ).append(
                {
                    "department_code": (
                        department
                        .department_code
                        if department
                        else "Unknown"
                    ),
                    "batch": audience.batch,
                    "section": audience.section,
                }
            )

    classroom_by_id = {
        classroom.id: classroom
        for classroom in Classroom.query.all()
    }

    results = []

    for event in events:
        classroom = classroom_by_id.get(
            event.classroom_id
        )

        results.append(
            {
                "event": event,
                "classroom": classroom,
                "room_name": (
                    classroom.room_no
                    if classroom
                    else (
                        str(
                            event.room_raw or ""
                        ).strip()
                        or "Unassigned"
                    )
                ),
                "audiences": (
                    audiences_by_event.get(
                        event.id,
                        [],
                    )
                ),
            }
        )

    results.sort(
        key=lambda result: (
            DAY_INDEX.get(
                result["event"].day_of_week,
                99,
            ),
            result["event"].start_time,
            result["event"].end_time,
            normalize_text(
                result["event"].course_raw
            ),
        )
    )

    return semester, results


def get_next_class(results, now_value):
    if not results:
        return None

    current_day_index = DAY_INDEX.get(
        now_value.strftime("%A"),
        0,
    )

    candidates = []

    for result in results:
        event = result["event"]

        event_day_index = DAY_INDEX.get(
            event.day_of_week,
            0,
        )

        day_offset = (
            event_day_index
            - current_day_index
        ) % len(DAYS)

        event_date = (
            now_value.date()
            + timedelta(days=day_offset)
        )

        candidate_start = datetime.combine(
            event_date,
            event.start_time,
        )

        candidate_end = datetime.combine(
            event_date,
            event.end_time,
        )

        if (
            day_offset == 0
            and candidate_end <= now_value
        ):
            candidate_start += timedelta(days=7)
            candidate_end += timedelta(days=7)

        is_ongoing = (
            candidate_start <= now_value
            < candidate_end
        )

        candidate = dict(result)

        candidate.update(
            {
                "candidate_start": (
                    candidate_start
                ),
                "candidate_end": candidate_end,
                "is_ongoing": is_ongoing,
                "minutes_until": max(
                    0,
                    int(
                        (
                            candidate_start
                            - now_value
                        ).total_seconds()
                        // 60
                    ),
                ),
                "sort_time": (
                    now_value
                    if is_ongoing
                    else candidate_start
                ),
            }
        )

        candidates.append(candidate)

    candidates.sort(
        key=lambda item: (
            item["sort_time"],
            item["candidate_end"],
        )
    )

    return candidates[0]


def build_weekly_groups(
    routine_results,
    now_value,
):
    today_name = now_value.strftime("%A")
    current_time = now_value.time()

    groups = []

    for day in DAYS:
        day_results = []

        for result in routine_results:
            event = result["event"]

            if event.day_of_week != day:
                continue

            item = dict(result)

            if day != today_name:
                item["status"] = "Scheduled"
                item["badge_class"] = (
                    "text-bg-light border"
                )

            elif (
                event.start_time
                <= current_time
                < event.end_time
            ):
                item["status"] = "Ongoing"
                item["badge_class"] = (
                    "bg-success"
                )

            elif event.start_time > current_time:
                item["status"] = "Upcoming"
                item["badge_class"] = (
                    "bg-primary"
                )

            else:
                item["status"] = "Finished"
                item["badge_class"] = (
                    "bg-secondary"
                )

            day_results.append(item)

        groups.append(
            {
                "day": day,
                "is_today": (
                    day == today_name
                ),
                "results": day_results,
            }
        )

    return groups


@teacher_bp.route("/dashboard")
@teacher_required
def dashboard():
    now_value = campus_now()
    faculty = get_teacher_faculty()

    semester, routine_results = (
        get_teacher_routine_data(
            faculty
        )
    )

    next_class = get_next_class(
        routine_results,
        now_value,
    )

    today_name = now_value.strftime("%A")

    today_results = [
        result
        for result in routine_results
        if (
            result["event"].day_of_week
            == today_name
        )
    ]

    return render_template(
        "teacher/dashboard.html",
        faculty=faculty,
        semester=semester,
        next_class=next_class,
        today_results=today_results,
        today_name=today_name,
    )


@teacher_bp.route("/my-routine")
@teacher_required
def my_routine():
    now_value = campus_now()
    faculty = get_teacher_faculty()

    semester, routine_results = (
        get_teacher_routine_data(
            faculty
        )
    )

    weekly_groups = build_weekly_groups(
        routine_results,
        now_value,
    )

    next_class = get_next_class(
        routine_results,
        now_value,
    )

    department = None

    if (
        faculty is not None
        and faculty.department_id
    ):
        department = db.session.get(
            Department,
            faculty.department_id,
        )

    return render_template(
        "teacher/my_routine.html",
        faculty=faculty,
        department=department,
        semester=semester,
        weekly_groups=weekly_groups,
        routine_count=len(
            routine_results
        ),
        next_class=next_class,
    )
