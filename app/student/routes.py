from datetime import datetime, timedelta
from functools import wraps
import re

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

DURATION_CHOICES = (30, 60, 90)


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


def natural_sort_key(value):
    parts = re.split(
        r"(\d+)",
        str(value or ""),
    )

    return [
        int(part)
        if part.isdigit()
        else part.lower()
        for part in parts
    ]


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


def format_time(value):
    if value is None:
        return "—"

    return value.strftime("%I:%M %p")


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


def event_overlaps(
    event,
    selected_start,
    selected_end,
):
    return (
        event.start_time < selected_end
        and event.end_time > selected_start
    )


def event_is_ongoing(event, selected_time):
    return (
        event.start_time <= selected_time
        and event.end_time > selected_time
    )


@student_bp.route("/dashboard")
@student_required
def dashboard():
    return render_template(
        "student/dashboard.html"
    )


@student_bp.route("/classroom-finder")
@login_required
def classroom_finder():
    departments = (
        Department.query
        .order_by(
            Department.department_name
        )
        .all()
    )

    classrooms = Classroom.query.all()
    classrooms.sort(
        key=lambda classroom: natural_sort_key(
            classroom.room_no
        )
    )

    department_by_id = {
        department.id: department
        for department in departments
    }

    classroom_by_id = {
        classroom.id: classroom
        for classroom in classrooms
    }

    classroom_by_key = {
        normalize_room(classroom.room_no): classroom
        for classroom in classrooms
    }

    semester = get_search_semester()

    current_time = datetime.now()

    search_submitted = (
        request.args.get("search") == "1"
    )

    selected_day = str(
        request.args.get(
            "day",
            current_time.strftime("%A"),
        )
    ).strip()

    selected_time_raw = str(
        request.args.get(
            "time",
            current_time.strftime("%H:%M"),
        )
    ).strip()

    selected_duration = request.args.get(
        "duration",
        default=60,
        type=int,
    )

    if selected_duration not in DURATION_CHOICES:
        selected_duration = 60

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

    if selected_room_type not in {
        "",
        "regular",
        "lab",
    }:
        selected_room_type = ""

    search_error = None
    available_room_results = []
    occupied_results = []
    matching_class_results = []
    unassigned_results = []
    occupied_room_count = 0
    selected_end_time_display = ""
    selected_start_time_display = ""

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
            base_date = datetime(2000, 1, 1)
            start_datetime = datetime.combine(
                base_date.date(),
                selected_time,
            )
            end_datetime = (
                start_datetime
                + timedelta(
                    minutes=selected_duration
                )
            )

            if end_datetime.date() != base_date.date():
                search_error = (
                    "The selected duration cannot "
                    "continue into the next day."
                )

            else:
                selected_end_time = (
                    end_datetime.time()
                )

                selected_start_time_display = (
                    format_time(selected_time)
                )
                selected_end_time_display = (
                    format_time(selected_end_time)
                )

                day_events = (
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
                    for event in day_events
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

                def get_event_classroom(event):
                    classroom = classroom_by_id.get(
                        event.classroom_id
                    )

                    if classroom is not None:
                        return classroom

                    return classroom_by_key.get(
                        normalize_room(event.room_raw)
                    )

                def build_result(event):
                    classroom = get_event_classroom(
                        event
                    )

                    raw_room = str(
                        event.room_raw or ""
                    ).strip()

                    room_name = (
                        classroom.room_no
                        if classroom is not None
                        else raw_room or "Unassigned"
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

                    return {
                        "event": event,
                        "classroom": classroom,
                        "room_name": room_name,
                        "room_key": normalize_room(
                            room_name
                        ),
                        "audiences": audience_items,
                    }

                all_results = [
                    build_result(event)
                    for event in day_events
                ]

                conflicting_results = [
                    result
                    for result in all_results
                    if event_overlaps(
                        result["event"],
                        selected_time,
                        selected_end_time,
                    )
                ]

                ongoing_results = [
                    result
                    for result in all_results
                    if event_is_ongoing(
                        result["event"],
                        selected_time,
                    )
                ]

                occupied_room_keys = {
                    result["room_key"]
                    for result in conflicting_results
                    if result["classroom"] is not None
                    and result["room_key"]
                }

                occupied_room_count = len(
                    occupied_room_keys
                )

                occupied_results = [
                    result
                    for result in ongoing_results
                    if result["classroom"] is not None
                ]

                unassigned_results = [
                    result
                    for result in conflicting_results
                    if result["classroom"] is None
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
                        or result[
                            "classroom"
                        ].room_type
                        == selected_room_type
                    )
                ]

                events_by_room_key = {}

                for result in all_results:
                    if result["classroom"] is None:
                        continue

                    events_by_room_key.setdefault(
                        result["room_key"],
                        [],
                    ).append(result["event"])

                for classroom in classrooms:
                    if (
                        selected_room_type
                        and classroom.room_type
                        != selected_room_type
                    ):
                        continue

                    room_key = normalize_room(
                        classroom.room_no
                    )

                    if room_key in occupied_room_keys:
                        continue

                    next_event = None

                    for event in events_by_room_key.get(
                        room_key,
                        [],
                    ):
                        if event.start_time >= selected_end_time:
                            next_event = event
                            break

                    available_room_results.append(
                        {
                            "classroom": classroom,
                            "next_event": next_event,
                            "free_until": (
                                format_time(
                                    next_event.start_time
                                )
                                if next_event
                                else "Rest of day"
                            ),
                        }
                    )

                available_room_results.sort(
                    key=lambda result: natural_sort_key(
                        result[
                            "classroom"
                        ].room_no
                    )
                )

    return render_template(
        "student/classroom_finder.html",
        days=DAYS,
        duration_choices=DURATION_CHOICES,
        departments=departments,
        semester=semester,
        classrooms=classrooms,
        search_submitted=search_submitted,
        search_error=search_error,
        selected_day=selected_day,
        selected_time=selected_time_raw,
        selected_duration=selected_duration,
        selected_department_id=(
            selected_department_id
        ),
        selected_batch=selected_batch,
        selected_section=selected_section,
        selected_room_type=(
            selected_room_type
        ),
        selected_start_time_display=(
            selected_start_time_display
        ),
        selected_end_time_display=(
            selected_end_time_display
        ),
        available_room_results=(
            available_room_results
        ),
        occupied_results=occupied_results,
        matching_class_results=(
            matching_class_results
        ),
        unassigned_results=unassigned_results,
        occupied_room_count=(
            occupied_room_count
        ),
    )
