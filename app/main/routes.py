from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
)
from flask_login import login_required

from app.extensions import db
from app.models import (
    ClassEvent,
    ClassEventAudience,
    Classroom,
    Department,
    Faculty,
    RoutineImport,
    Semester,
    User,
)


main_bp = Blueprint(
    "main",
    __name__,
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


def normalize_text(value):
    if value is None:
        return ""

    return " ".join(
        str(value).strip().upper().split()
    )


def get_public_semester():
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


def classroom_lookup():
    return {
        classroom.id: classroom
        for classroom in Classroom.query.all()
    }


def build_weekly_groups(results):
    today_name = datetime.now().strftime("%A")
    current_time = datetime.now().time()

    groups = []

    for day in DAYS:
        day_results = []

        for result in results:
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
                item["badge_class"] = "bg-secondary"

            day_results.append(item)

        groups.append(
            {
                "day": day,
                "is_today": day == today_name,
                "results": day_results,
            }
        )

    return groups


def get_teacher_results(
    faculty,
    semester,
):
    if faculty is None or semester is None:
        return []

    short_name = normalize_text(
        faculty.short_name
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
            db.or_(
                ClassEvent.faculty_id
                == faculty.id,
                db.and_(
                    ClassEvent.faculty_id.is_(
                        None
                    ),
                    db.func.upper(
                        db.func.trim(
                            ClassEvent.faculty_raw
                        )
                    )
                    == short_name,
                ),
            ),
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
            .all()
        )

        department_by_id = {
            department.id: department
            for department in Department.query.all()
        }

        for audience in audiences:
            department = (
                department_by_id.get(
                    audience.student_department_id
                )
            )

            audiences_by_event.setdefault(
                audience.class_event_id,
                [],
            ).append(
                {
                    "department": (
                        department.department_code
                        if department
                        else "Unknown"
                    ),
                    "batch": audience.batch,
                    "section": audience.section,
                }
            )

    rooms = classroom_lookup()
    results = []

    for event in events:
        classroom = rooms.get(
            event.classroom_id
        )

        results.append(
            {
                "event": event,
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
        key=lambda item: (
            DAY_INDEX.get(
                item["event"].day_of_week,
                99,
            ),
            item["event"].start_time,
            item["event"].end_time,
            normalize_text(
                item["event"].course_raw
            ),
        )
    )

    return results


def get_student_results(
    department_id,
    batch,
    section,
    semester,
):
    if (
        not department_id
        or not str(batch or "").strip()
        or semester is None
    ):
        return []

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
            RoutineImport.status
            == "published",
            ClassEvent.semester_id
            == semester.id,
            ClassEventAudience.student_department_id
            == department_id,
            db.func.upper(
                db.func.trim(
                    ClassEventAudience.batch
                )
            )
            == normalize_text(batch),
            db.func.upper(
                db.func.trim(
                    ClassEventAudience.section
                )
            )
            == normalize_text(section),
        )
        .all()
    )

    rooms = classroom_lookup()
    results = []

    for event in query:
        classroom = rooms.get(
            event.classroom_id
        )

        results.append(
            {
                "event": event,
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
            }
        )

    results.sort(
        key=lambda item: (
            DAY_INDEX.get(
                item["event"].day_of_week,
                99,
            ),
            item["event"].start_time,
            item["event"].end_time,
            normalize_text(
                item["event"].course_raw
            ),
        )
    )

    return results


@main_bp.route("/")
def home():
    return render_template(
        "main/home.html"
    )


@main_bp.route("/routine-search")
def routine_search():
    semester = get_public_semester()

    departments = (
        Department.query
        .filter_by(is_active=True)
        .order_by(
            Department.department_name
        )
        .all()
    )

    mode = str(
        request.args.get(
            "type",
            "teacher",
        )
    ).strip().lower()

    if mode not in {
        "teacher",
        "student",
    }:
        mode = "teacher"

    teacher_query = str(
        request.args.get(
            "teacher",
            "",
        )
    ).strip()

    selected_faculty_id = (
        request.args.get(
            "faculty_id",
            type=int,
        )
    )

    selected_department_id = (
        request.args.get(
            "department_id",
            type=int,
        )
    )

    selected_batch = str(
        request.args.get(
            "batch",
            "",
        )
    ).strip()

    selected_section = str(
        request.args.get(
            "section",
            "",
        )
    ).strip()

    teacher_matches = []
    selected_faculty = None
    selected_teacher_name = None
    weekly_groups = []
    result_count = 0
    search_message = None

    user_by_id = {
        user.id: user
        for user in User.query.filter_by(
            role="teacher"
        ).all()
    }

    department_by_id = {
        department.id: department
        for department in Department.query.all()
    }

    if mode == "teacher":
        if selected_faculty_id:
            selected_faculty = db.session.get(
                Faculty,
                selected_faculty_id,
            )

            if selected_faculty is not None:
                linked_user = (
                    user_by_id.get(
                        selected_faculty.user_id
                    )
                    if selected_faculty.user_id
                    else None
                )

                selected_teacher_name = (
                    selected_faculty.full_name
                    or (
                        linked_user.full_name
                        if linked_user
                        else selected_faculty.short_name
                    )
                )

                results = get_teacher_results(
                    selected_faculty,
                    semester,
                )

                weekly_groups = (
                    build_weekly_groups(
                        results
                    )
                )

                result_count = len(results)

        elif teacher_query:
            needle = normalize_text(
                teacher_query
            )

            faculty_rows = (
                Faculty.query
                .order_by(
                    Faculty.short_name
                )
                .all()
            )

            for faculty in faculty_rows:
                linked_user = (
                    user_by_id.get(
                        faculty.user_id
                    )
                    if faculty.user_id
                    else None
                )

                display_name = (
                    faculty.full_name
                    or (
                        linked_user.full_name
                        if linked_user
                        else ""
                    )
                )

                searchable = normalize_text(
                    " ".join(
                        [
                            faculty.short_name or "",
                            display_name,
                        ]
                    )
                )

                if needle in searchable:
                    teacher_matches.append(
                        {
                            "faculty": faculty,
                            "display_name": (
                                display_name
                                or faculty.short_name
                            ),
                            "department": (
                                department_by_id.get(
                                    faculty.department_id
                                )
                            ),
                        }
                    )

            if not teacher_matches:
                search_message = (
                    "No matching teacher was found."
                )

    else:
        if (
            selected_department_id
            and selected_batch
        ):
            results = get_student_results(
                selected_department_id,
                selected_batch,
                selected_section,
                semester,
            )

            weekly_groups = (
                build_weekly_groups(
                    results
                )
            )

            result_count = len(results)

            if not results:
                search_message = (
                    "No published routine matched "
                    "that department, batch and section."
                )

    return render_template(
        "main/routine_search.html",
        semester=semester,
        departments=departments,
        department_by_id=department_by_id,
        mode=mode,
        teacher_query=teacher_query,
        teacher_matches=teacher_matches,
        selected_faculty=selected_faculty,
        selected_teacher_name=(
            selected_teacher_name
        ),
        selected_department_id=(
            selected_department_id
        ),
        selected_batch=selected_batch,
        selected_section=selected_section,
        weekly_groups=weekly_groups,
        result_count=result_count,
        search_message=search_message,
    )


@main_bp.route("/dashboard")
@login_required
def dashboard():
    return render_template(
        "dashboard/dashboard.html"
    )
