from datetime import datetime, timedelta
from functools import wraps
import re

from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required

from app.extensions import db
from app.time_utils import campus_now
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

DAY_INDEX = {
    day: index
    for index, day in enumerate(DAYS)
}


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


def student_profile_is_complete(user):
    return bool(
        user.department_id
        and str(user.batch or "").strip()
    )


def get_student_routine_data(user):
    semester = get_search_semester()

    if (
        semester is None
        or not student_profile_is_complete(user)
    ):
        return semester, []

    query = (
        ClassEvent.query
        .join(
            RoutineImport,
            RoutineImport.id
            == ClassEvent.routine_import_id,
        )
        .join(
            ClassEventAudience,
            ClassEventAudience.class_event_id
            == ClassEvent.id,
        )
        .filter(
            RoutineImport.status == "published",
            ClassEvent.semester_id == semester.id,
            ClassEventAudience.student_department_id
            == user.department_id,
            db.func.upper(
                db.func.trim(
                    ClassEventAudience.batch
                )
            )
            == normalize_text(user.batch),
        )
    )

    user_section = str(
        user.section or ""
    ).strip()

    query = query.filter(
        db.func.upper(
            db.func.trim(
                ClassEventAudience.section
            )
        )
        == normalize_text(user_section)
    )

    events = (
        query
        .order_by(
            ClassEvent.day_of_week,
            ClassEvent.start_time,
            ClassEvent.end_time,
            ClassEvent.course_raw,
        )
        .all()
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
                    if classroom is not None
                    else (
                        str(
                            event.room_raw or ""
                        ).strip()
                        or "Unassigned"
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


def get_next_class(routine_results, now_value):
    if not routine_results:
        return None

    current_day_index = DAY_INDEX.get(
        now_value.strftime("%A"),
        0,
    )

    candidates = []

    for result in routine_results:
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

        sort_time = (
            now_value
            if is_ongoing
            else candidate_start
        )

        minutes_until = max(
            0,
            int(
                (
                    candidate_start
                    - now_value
                ).total_seconds()
                // 60
            ),
        )

        candidate = dict(result)

        candidate.update(
            {
                "candidate_start": (
                    candidate_start
                ),
                "candidate_end": candidate_end,
                "is_ongoing": is_ongoing,
                "minutes_until": minutes_until,
                "sort_time": sort_time,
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
                item["badge_class"] = "bg-success"

            elif event.start_time > current_time:
                item["status"] = "Upcoming"
                item["badge_class"] = "bg-primary"

            else:
                item["status"] = "Finished"
                item["badge_class"] = (
                    "bg-secondary"
                )

            day_results.append(item)

        groups.append(
            {
                "day": day,
                "is_today": day == today_name,
                "results": day_results,
            }
        )

    return groups


@student_bp.route("/dashboard")
@student_required
def dashboard():
    now_value = campus_now()

    profile_complete = (
        student_profile_is_complete(
            current_user
        )
    )

    semester, routine_results = (
        get_student_routine_data(
            current_user
        )
    )

    next_class = get_next_class(
        routine_results,
        now_value,
    )

    return render_template(
        "student/dashboard.html",
        profile_complete=profile_complete,
        semester=semester,
        next_class=next_class,
    )


@student_bp.route("/my-routine")
@student_required
def my_routine():
    now_value = campus_now()

    profile_complete = (
        student_profile_is_complete(
            current_user
        )
    )

    semester, routine_results = (
        get_student_routine_data(
            current_user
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

    if current_user.department_id:
        department = db.session.get(
            Department,
            current_user.department_id,
        )

    return render_template(
        "student/my_routine.html",
        profile_complete=profile_complete,
        semester=semester,
        department=department,
        weekly_groups=weekly_groups,
        routine_count=len(routine_results),
        next_class=next_class,
        today_name=now_value.strftime("%A"),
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

    if "department_id" in request.args:
        selected_department_id = request.args.get(
            "department_id",
            type=int,
        )

    elif current_user.role == "student":
        selected_department_id = (
            current_user.department_id
        )

    else:
        selected_department_id = None

    if "batch" in request.args:
        selected_batch = str(
            request.args.get("batch", "")
        ).strip()

    elif current_user.role == "student":
        selected_batch = str(
            current_user.batch or ""
        ).strip()

    else:
        selected_batch = ""

    if "section" in request.args:
        selected_section = str(
            request.args.get("section", "")
        ).strip()

    elif current_user.role == "student":
        selected_section = str(
            current_user.section or ""
        ).strip()

    else:
        selected_section = ""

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
