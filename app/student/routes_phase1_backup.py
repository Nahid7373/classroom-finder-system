from datetime import datetime
from functools import wraps

from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import (
    ClassEvent,
    ClassEventAudience,
    Classroom,
    Department,
    RoutineImport,
    Semester,
)


student_bp = Blueprint(
    "student",
    __name__,
    url_prefix="/student",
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


def student_required(view_function):
    @wraps(view_function)
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "student":
            abort(403)

        return view_function(*args, **kwargs)

    return wrapped_view


def normalize_text(value):
    if value is None:
        return ""

    return " ".join(
        str(value).strip().upper().split()
    )


def normalize_room(value):
    return normalize_text(value).replace(
        " ",
        "",
    )


def parse_time_value(value):
    cleaned_value = str(value or "").strip()

    if not cleaned_value:
        return None

    try:
        return datetime.strptime(
            cleaned_value,
            "%H:%M",
        ).time()

    except ValueError:
        return None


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


@student_bp.route("/dashboard")
@student_required
def dashboard():
    return render_template(
        "student/dashboard.html"
    )


@student_bp.route("/classroom-finder")
@student_required
def classroom_finder():
    departments = (
        Department.query
        .order_by(
            Department.department_name
        )
        .all()
    )

    classrooms = (
        Classroom.query
        .order_by(Classroom.room_no)
        .all()
    )

    department_by_id = {
        department.id: department
        for department in departments
    }

    classroom_by_id = {
        classroom.id: classroom
        for classroom in classrooms
    }

    semester = get_search_semester()

    selected_day = str(
        request.args.get("day", "")
    ).strip()

    selected_time_raw = str(
        request.args.get("time", "")
    ).strip()

    selected_department_id = request.args.get(
        "department_id",
        type=int,
    )

    selected_batch = str(
        request.args.get("batch", "")
    ).strip()

    selected_section = str(
        request.args.get("section", "")
    ).strip()

    selected_room_type = str(
        request.args.get("room_type", "")
    ).strip().lower()

    search_submitted = (
        request.args.get("search") == "1"
    )

    search_error = None
    available_rooms = []
    occupied_results = []
    matching_class_results = []
    occupied_room_count = 0

    if search_submitted:
        selected_time = parse_time_value(
            selected_time_raw
        )

        if semester is None:
            search_error = (
                "No active or published semester "
                "was found."
            )

        elif selected_day not in DAYS:
            search_error = (
                "Please select a valid day."
            )

        elif selected_time is None:
            search_error = (
                "Please select a valid time."
            )

        else:
            ongoing_events = (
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
                    ClassEvent.day_of_week
                    == selected_day,
                    ClassEvent.start_time
                    <= selected_time,
                    ClassEvent.end_time
                    > selected_time,
                )
                .order_by(
                    ClassEvent.start_time,
                    ClassEvent.end_time,
                    ClassEvent.room_raw,
                    ClassEvent.course_raw,
                )
                .all()
            )

            event_ids = [
                event.id
                for event in ongoing_events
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

                for audience in audiences:
                    audiences_by_event.setdefault(
                        audience.class_event_id,
                        [],
                    ).append(audience)

            occupied_room_keys = set()

            for event in ongoing_events:
                classroom = classroom_by_id.get(
                    event.classroom_id
                )

                room_name = (
                    classroom.room_no
                    if classroom is not None
                    else event.room_raw
                )

                room_key = normalize_room(
                    room_name
                )

                if room_key:
                    occupied_room_keys.add(
                        room_key
                    )

                audience_items = []

                for audience in (
                    audiences_by_event.get(
                        event.id,
                        [],
                    )
                ):
                    audience_department = (
                        department_by_id.get(
                            audience
                            .student_department_id
                        )
                    )

                    audience_items.append(
                        {
                            "department_id": (
                                audience
                                .student_department_id
                            ),
                            "department_code": (
                                audience_department
                                .department_code
                                if audience_department
                                else "Unknown"
                            ),
                            "batch": audience.batch,
                            "section": audience.section,
                        }
                    )

                occupied_results.append(
                    {
                        "event": event,
                        "classroom": classroom,
                        "room_name": (
                            room_name or "Unassigned"
                        ),
                        "audiences": audience_items,
                    }
                )

            occupied_room_count = len(
                occupied_room_keys
            )

            available_rooms = [
                classroom
                for classroom in classrooms
                if (
                    normalize_room(
                        classroom.room_no
                    )
                    not in occupied_room_keys
                )
                and (
                    not selected_room_type
                    or classroom.room_type
                    == selected_room_type
                )
            ]

            def audience_matches(result):
                if (
                    not selected_department_id
                    and not selected_batch
                    and not selected_section
                ):
                    return True

                for audience in result[
                    "audiences"
                ]:
                    if (
                        selected_department_id
                        and audience[
                            "department_id"
                        ]
                        != selected_department_id
                    ):
                        continue

                    if (
                        selected_batch
                        and normalize_text(
                            audience["batch"]
                        )
                        != normalize_text(
                            selected_batch
                        )
                    ):
                        continue

                    if (
                        selected_section
                        and normalize_text(
                            audience["section"]
                        )
                        != normalize_text(
                            selected_section
                        )
                    ):
                        continue

                    return True

                return False

            matching_class_results = [
                result
                for result in occupied_results
                if audience_matches(result)
                and (
                    not selected_room_type
                    or (
                        result["classroom"]
                        is not None
                        and result[
                            "classroom"
                        ].room_type
                        == selected_room_type
                    )
                )
            ]

    return render_template(
        "student/classroom_finder.html",
        days=DAYS,
        departments=departments,
        semester=semester,
        classrooms=classrooms,
        search_submitted=search_submitted,
        search_error=search_error,
        selected_day=selected_day,
        selected_time=selected_time_raw,
        selected_department_id=(
            selected_department_id
        ),
        selected_batch=selected_batch,
        selected_section=selected_section,
        selected_room_type=(
            selected_room_type
        ),
        available_rooms=available_rooms,
        occupied_results=occupied_results,
        matching_class_results=(
            matching_class_results
        ),
        occupied_room_count=(
            occupied_room_count
        ),
    )