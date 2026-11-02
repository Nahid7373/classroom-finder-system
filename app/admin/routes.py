from datetime import datetime, timezone
import re
from functools import wraps
from pathlib import Path
from uuid import uuid4
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app.admin.forms import (
    ClassroomForm,
    DeleteClassroomForm,
    DeleteFacultyForm,
    FacultyEmailLinkForm,
    FacultyForm,
    PublishRoutineForm,
    RoutineUploadForm,
    StagingRowEditForm,
    SyncClassroomsForm,
    SyncFacultyForm,
    ToggleUserStatusForm,
    UnpublishRoutineForm,
    AdminUserForm,
    DeleteDepartmentForm,
    DeleteSemesterForm,
    DepartmentForm,
    SemesterForm,
    SetActiveSemesterForm,
    ToggleDepartmentStatusForm,
)
from app.extensions import db
from app.models import (
    ClassEvent,
    ClassEventAudience,
    Classroom,
    Course,
    Department,
    Faculty,
    RoutineImport,
    Semester,
    StagingRow,
    User,
    ValidationIssue,
)
from app.parsers.parser_router import ParserRouter
from app.parsers.staging_service import StagingService
from app.parsers.validator import EventValidator
from app.security.uploads import (
    routine_upload_path,
    routine_upload_root,
    validate_routine_file,
)


admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin",
)


def admin_required(view_function):
    @wraps(view_function)
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "admin":
            abort(403)

        return view_function(*args, **kwargs)

    return wrapped_view


def normalize_text(value):
    if value is None:
        return ""

    return " ".join(
        str(value).strip().upper().split()
    )


def parse_routine_time(value):
    cleaned_value = str(value or "").strip()

    supported_formats = (
        "%H:%M",
        "%H:%M:%S",
        "%I:%M %p",
        "%I:%M%p",
    )

    for time_format in supported_formats:
        try:
            return datetime.strptime(
                cleaned_value,
                time_format,
            ).time()

        except ValueError:
            continue

    raise ValueError(
        f"Invalid routine time: {cleaned_value}"
    )


def build_department_lookup():
    lookup = {}

    for department in Department.query.all():
        lookup[
            normalize_text(
                department.department_code
            )
        ] = department

        lookup[
            normalize_text(
                department.department_name
            )
        ] = department

    return lookup


def build_course_lookup(department_id):
    courses = Course.query.filter_by(
        department_id=department_id
    ).all()

    return {
        normalize_text(course.course_code): course
        for course in courses
    }


def normalize_faculty_short_name(value):
    normalized_value = normalize_text(value)

    if normalized_value in {
        "",
        "-",
        "—",
        "N/A",
        "NA",
        "NONE",
        "TBA",
    }:
        return ""

    return normalized_value


def build_faculty_lookup(department_id):
    faculty_members = Faculty.query.filter_by(
        department_id=department_id
    ).all()

    return {
        normalize_faculty_short_name(
            member.short_name
        ): member
        for member in faculty_members
        if normalize_faculty_short_name(
            member.short_name
        )
    }


def get_or_create_faculty(
    faculty_value,
    department_id,
    faculty_lookup,
):
    short_name = (
        normalize_faculty_short_name(
            faculty_value
        )
    )

    if not short_name:
        return None, False

    faculty = faculty_lookup.get(
        short_name
    )

    if faculty is not None:
        return faculty, False

    faculty = Faculty(
        department_id=department_id,
        user_id=None,
        short_name=short_name,
        full_name=None,
    )

    db.session.add(faculty)
    db.session.flush()

    faculty_lookup[short_name] = faculty

    return faculty, True


def sync_faculty_records_from_published():
    faculty_rows = Faculty.query.all()

    faculty_lookup_by_department = {}

    for faculty in faculty_rows:
        short_name = (
            normalize_faculty_short_name(
                faculty.short_name
            )
        )

        if not short_name:
            continue

        faculty_lookup_by_department[
            faculty.department_id
        ] = faculty_lookup_by_department.get(
            faculty.department_id,
            {},
        )

        faculty_lookup_by_department[
            faculty.department_id
        ][short_name] = faculty

    published_events = (
        ClassEvent.query
        .join(
            RoutineImport,
            RoutineImport.id
            == ClassEvent.routine_import_id,
        )
        .filter(
            RoutineImport.status
            == "published",
            ClassEvent.faculty_raw.isnot(
                None
            ),
            ClassEvent.faculty_raw != "",
        )
        .all()
    )

    created_count = 0
    linked_count = 0
    skipped_count = 0

    for event in published_events:
        department_id = (
            event.source_department_id
        )

        department_lookup = (
            faculty_lookup_by_department
            .setdefault(
                department_id,
                {},
            )
        )

        faculty, was_created = (
            get_or_create_faculty(
                event.faculty_raw,
                department_id,
                department_lookup,
            )
        )

        if faculty is None:
            skipped_count += 1
            continue

        if was_created:
            created_count += 1

        if event.faculty_id != faculty.id:
            event.faculty_id = faculty.id
            linked_count += 1

        event.faculty_raw = (
            faculty.short_name
        )

    return {
        "created": created_count,
        "linked": linked_count,
        "skipped": skipped_count,
    }


def normalize_room_no(value):
    cleaned_value = " ".join(
        str(value or "").strip().split()
    )

    if not cleaned_value:
        return ""

    cleaned_value = re.sub(
        r"^(ROOM|RM)\s*[-:#]?\s*",
        "",
        cleaned_value,
        flags=re.IGNORECASE,
    )

    return cleaned_value.strip(" -").upper()


def infer_room_type(room_no):
    normalized_room = normalize_room_no(
        room_no
    )

    if "LAB" in normalized_room:
        return "lab"

    return "regular"


def build_classroom_lookup():
    return {
        normalize_room_no(
            classroom.room_no
        ): classroom
        for classroom in Classroom.query.all()
    }


def get_or_create_classroom(
    room_value,
    classroom_lookup,
):
    normalized_room = normalize_room_no(
        room_value
    )

    if not normalized_room:
        return None

    classroom = classroom_lookup.get(
        normalized_room
    )

    if classroom is not None:
        return classroom

    classroom = Classroom(
        room_no=normalized_room,
        room_type=infer_room_type(
            normalized_room
        ),
    )

    db.session.add(classroom)
    db.session.flush()

    classroom_lookup[normalized_room] = (
        classroom
    )

    return classroom


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    active_semester = (
        Semester.query
        .filter_by(is_active=True)
        .order_by(Semester.id.desc())
        .first()
    )

    counts = {
        "users": User.query.count(),
        "departments": Department.query.count(),
        "teachers": Faculty.query.count(),
        "classrooms": Classroom.query.count(),
        "published_routines": (
            RoutineImport.query
            .filter_by(status="published")
            .count()
        ),
    }

    return render_template(
        "dashboard/dashboard.html",
        counts=counts,
        active_semester=active_semester,
    )


def normalize_department_code(value):
    return " ".join(
        str(value or "").strip().upper().split()
    )


@admin_bp.route("/departments")
@admin_required
def departments():
    search_value = str(
        request.args.get("q", "")
    ).strip()

    selected_status = str(
        request.args.get("status", "all")
    ).strip().lower()

    query = Department.query

    if search_value:
        pattern = f"%{search_value}%"

        query = query.filter(
            db.or_(
                Department.department_code.ilike(
                    pattern
                ),
                Department.department_name.ilike(
                    pattern
                ),
            )
        )

    if selected_status == "active":
        query = query.filter(
            Department.is_active.is_(True)
        )

    elif selected_status == "inactive":
        query = query.filter(
            Department.is_active.is_(False)
        )

    department_rows = (
        query
        .order_by(
            Department.department_code
        )
        .all()
    )

    reference_counts = {}

    for department in department_rows:
        reference_counts[department.id] = {
            "users": User.query.filter_by(
                department_id=department.id
            ).count(),
            "faculty": Faculty.query.filter_by(
                department_id=department.id
            ).count(),
            "courses": Course.query.filter_by(
                department_id=department.id
            ).count(),
            "imports": RoutineImport.query.filter_by(
                department_id=department.id
            ).count(),
            "events": ClassEvent.query.filter_by(
                source_department_id=department.id
            ).count(),
            "audiences": (
                ClassEventAudience.query
                .filter_by(
                    student_department_id=department.id
                )
                .count()
            ),
        }

    counts = {
        "all": Department.query.count(),
        "active": Department.query.filter_by(
            is_active=True
        ).count(),
        "inactive": Department.query.filter_by(
            is_active=False
        ).count(),
    }

    return render_template(
        "admin/departments.html",
        department_rows=department_rows,
        reference_counts=reference_counts,
        counts=counts,
        search_value=search_value,
        selected_status=selected_status,
        toggle_form=ToggleDepartmentStatusForm(),
        delete_form=DeleteDepartmentForm(),
    )


@admin_bp.route(
    "/departments/create",
    methods=["GET", "POST"],
)
@admin_required
def create_department():
    form = DepartmentForm()

    if form.validate_on_submit():
        department_code = (
            normalize_department_code(
                form.department_code.data
            )
        )

        department_name = " ".join(
            str(
                form.department_name.data
                or ""
            ).strip().split()
        )

        duplicate_code = (
            Department.query
            .filter(
                db.func.upper(
                    Department.department_code
                )
                == department_code
            )
            .first()
        )

        if duplicate_code is not None:
            form.department_code.errors.append(
                "This department code already exists."
            )

        else:
            department = Department(
                department_code=department_code,
                department_name=department_name,
                is_active=True,
            )

            db.session.add(department)
            db.session.commit()

            flash(
                f"Department {department_code} "
                "created successfully.",
                "success",
            )

            return redirect(
                url_for("admin.departments")
            )

    return render_template(
        "admin/department_form.html",
        form=form,
        page_title="Add Department",
        department=None,
    )


@admin_bp.route(
    "/departments/<int:department_id>/edit",
    methods=["GET", "POST"],
)
@admin_required
def edit_department(department_id):
    department = db.session.get(
        Department,
        department_id,
    )

    if department is None:
        abort(404)

    form = DepartmentForm()

    if form.validate_on_submit():
        department_code = (
            normalize_department_code(
                form.department_code.data
            )
        )

        department_name = " ".join(
            str(
                form.department_name.data
                or ""
            ).strip().split()
        )

        duplicate_code = (
            Department.query
            .filter(
                db.func.upper(
                    Department.department_code
                )
                == department_code,
                Department.id != department.id,
            )
            .first()
        )

        if duplicate_code is not None:
            form.department_code.errors.append(
                "Another department already "
                "uses this code."
            )

        else:
            department.department_code = (
                department_code
            )
            department.department_name = (
                department_name
            )

            db.session.commit()

            flash(
                f"Department {department_code} "
                "updated successfully.",
                "success",
            )

            return redirect(
                url_for("admin.departments")
            )

    elif request.method == "GET":
        form.department_code.data = (
            department.department_code
        )
        form.department_name.data = (
            department.department_name
        )

    return render_template(
        "admin/department_form.html",
        form=form,
        page_title="Edit Department",
        department=department,
    )


@admin_bp.route(
    "/departments/<int:department_id>/toggle-status",
    methods=["POST"],
)
@admin_required
def toggle_department_status(department_id):
    form = ToggleDepartmentStatusForm()

    if not form.validate_on_submit():
        flash(
            "The department status request "
            "was invalid.",
            "danger",
        )

        return redirect(
            url_for("admin.departments")
        )

    department = db.session.get(
        Department,
        department_id,
    )

    if department is None:
        abort(404)

    department.is_active = (
        not department.is_active
    )

    db.session.commit()

    flash(
        f"{department.department_code} is now "
        f"{'active' if department.is_active else 'inactive'}.",
        "success",
    )

    return redirect(
        url_for("admin.departments")
    )


@admin_bp.route(
    "/departments/<int:department_id>/delete",
    methods=["POST"],
)
@admin_required
def delete_department(department_id):
    form = DeleteDepartmentForm()

    if not form.validate_on_submit():
        flash(
            "The department delete request "
            "was invalid.",
            "danger",
        )

        return redirect(
            url_for("admin.departments")
        )

    department = db.session.get(
        Department,
        department_id,
    )

    if department is None:
        abort(404)

    references = {
        "user": User.query.filter_by(
            department_id=department.id
        ).count(),
        "faculty": Faculty.query.filter_by(
            department_id=department.id
        ).count(),
        "course": Course.query.filter_by(
            department_id=department.id
        ).count(),
        "routine import": RoutineImport.query.filter_by(
            department_id=department.id
        ).count(),
        "class event": ClassEvent.query.filter_by(
            source_department_id=department.id
        ).count(),
        "class audience": (
            ClassEventAudience.query
            .filter_by(
                student_department_id=department.id
            )
            .count()
        ),
    }

    used_references = [
        f"{count} {label}(s)"
        for label, count in references.items()
        if count
    ]

    if used_references:
        flash(
            f"{department.department_code} cannot "
            "be deleted because it is used by "
            + ", ".join(used_references)
            + ". Disable it instead.",
            "warning",
        )

        return redirect(
            url_for("admin.departments")
        )

    department_code = (
        department.department_code
    )

    db.session.delete(department)
    db.session.commit()

    flash(
        f"Department {department_code} "
        "deleted successfully.",
        "success",
    )

    return redirect(
        url_for("admin.departments")
    )


@admin_bp.route("/semesters")
@admin_required
def semesters():
    search_value = str(
        request.args.get("q", "")
    ).strip()

    query = Semester.query

    if search_value:
        query = query.filter(
            Semester.semester_name.ilike(
                f"%{search_value}%"
            )
        )

    semester_rows = (
        query
        .order_by(
            Semester.is_active.desc(),
            Semester.id.desc(),
        )
        .all()
    )

    import_counts = dict(
        db.session.query(
            RoutineImport.semester_id,
            db.func.count(RoutineImport.id),
        )
        .group_by(
            RoutineImport.semester_id
        )
        .all()
    )

    event_counts = dict(
        db.session.query(
            ClassEvent.semester_id,
            db.func.count(ClassEvent.id),
        )
        .group_by(
            ClassEvent.semester_id
        )
        .all()
    )

    active_semester = (
        Semester.query
        .filter_by(is_active=True)
        .order_by(Semester.id.desc())
        .first()
    )

    return render_template(
        "admin/semesters.html",
        semester_rows=semester_rows,
        import_counts=import_counts,
        event_counts=event_counts,
        active_semester=active_semester,
        search_value=search_value,
        set_active_form=SetActiveSemesterForm(),
        delete_form=DeleteSemesterForm(),
    )


def set_only_active_semester(semester):
    Semester.query.filter(
        Semester.id != semester.id
    ).update(
        {
            Semester.is_active: False
        },
        synchronize_session=False,
    )

    semester.is_active = True


@admin_bp.route(
    "/semesters/create",
    methods=["GET", "POST"],
)
@admin_required
def create_semester():
    form = SemesterForm()

    if form.validate_on_submit():
        semester_name = " ".join(
            str(
                form.semester_name.data
                or ""
            ).strip().split()
        )

        duplicate = (
            Semester.query
            .filter(
                db.func.lower(
                    Semester.semester_name
                )
                == semester_name.lower()
            )
            .first()
        )

        if duplicate is not None:
            form.semester_name.errors.append(
                "This semester already exists."
            )

        else:
            semester = Semester(
                semester_name=semester_name,
                is_active=False,
            )

            db.session.add(semester)
            db.session.flush()

            should_make_active = (
                bool(form.make_active.data)
                or Semester.query.count() == 1
            )

            if should_make_active:
                set_only_active_semester(
                    semester
                )

            db.session.commit()

            flash(
                f"Semester {semester_name} "
                "created successfully.",
                "success",
            )

            return redirect(
                url_for("admin.semesters")
            )

    return render_template(
        "admin/semester_form.html",
        form=form,
        page_title="Add Semester",
        semester=None,
    )


@admin_bp.route(
    "/semesters/<int:semester_id>/edit",
    methods=["GET", "POST"],
)
@admin_required
def edit_semester(semester_id):
    semester = db.session.get(
        Semester,
        semester_id,
    )

    if semester is None:
        abort(404)

    form = SemesterForm()

    if form.validate_on_submit():
        semester_name = " ".join(
            str(
                form.semester_name.data
                or ""
            ).strip().split()
        )

        duplicate = (
            Semester.query
            .filter(
                db.func.lower(
                    Semester.semester_name
                )
                == semester_name.lower(),
                Semester.id != semester.id,
            )
            .first()
        )

        if duplicate is not None:
            form.semester_name.errors.append(
                "Another semester already "
                "uses this name."
            )

        else:
            semester.semester_name = (
                semester_name
            )

            if form.make_active.data:
                set_only_active_semester(
                    semester
                )

            db.session.commit()

            flash(
                f"Semester {semester_name} "
                "updated successfully.",
                "success",
            )

            return redirect(
                url_for("admin.semesters")
            )

    elif request.method == "GET":
        form.semester_name.data = (
            semester.semester_name
        )
        form.make_active.data = (
            semester.is_active
        )

    return render_template(
        "admin/semester_form.html",
        form=form,
        page_title="Edit Semester",
        semester=semester,
    )


@admin_bp.route(
    "/semesters/<int:semester_id>/set-active",
    methods=["POST"],
)
@admin_required
def set_active_semester(semester_id):
    form = SetActiveSemesterForm()

    if not form.validate_on_submit():
        flash(
            "The active-semester request "
            "was invalid.",
            "danger",
        )

        return redirect(
            url_for("admin.semesters")
        )

    semester = db.session.get(
        Semester,
        semester_id,
    )

    if semester is None:
        abort(404)

    set_only_active_semester(
        semester
    )

    db.session.commit()

    flash(
        f"{semester.semester_name} is now "
        "the active semester.",
        "success",
    )

    return redirect(
        url_for("admin.semesters")
    )


@admin_bp.route(
    "/semesters/<int:semester_id>/delete",
    methods=["POST"],
)
@admin_required
def delete_semester(semester_id):
    form = DeleteSemesterForm()

    if not form.validate_on_submit():
        flash(
            "The semester delete request "
            "was invalid.",
            "danger",
        )

        return redirect(
            url_for("admin.semesters")
        )

    semester = db.session.get(
        Semester,
        semester_id,
    )

    if semester is None:
        abort(404)

    import_count = (
        RoutineImport.query
        .filter_by(
            semester_id=semester.id
        )
        .count()
    )

    event_count = (
        ClassEvent.query
        .filter_by(
            semester_id=semester.id
        )
        .count()
    )

    if import_count or event_count:
        flash(
            f"{semester.semester_name} cannot "
            "be deleted because it is linked "
            f"to {import_count} routine import(s) "
            f"and {event_count} class event(s).",
            "warning",
        )

        return redirect(
            url_for("admin.semesters")
        )

    if semester.is_active:
        flash(
            "The active semester cannot be deleted. "
            "Set another semester as active first.",
            "warning",
        )

        return redirect(
            url_for("admin.semesters")
        )

    semester_name = semester.semester_name

    db.session.delete(semester)
    db.session.commit()

    flash(
        f"Semester {semester_name} "
        "deleted successfully.",
        "success",
    )

    return redirect(
        url_for("admin.semesters")
    )


def configure_user_form_choices(form):
    departments = (
        Department.query
        .order_by(
            Department.department_name
        )
        .all()
    )

    form.department_id.choices = [
        (0, "No department")
    ] + [
        (
            department.id,
            (
                f"{department.department_code} - "
                f"{department.department_name}"
                + (
                    ""
                    if department.is_active
                    else " (Inactive)"
                )
            ),
        )
        for department in departments
    ]


def normalize_user_email(value):
    return str(value or "").strip().lower()


def apply_user_form(
    user,
    form,
    *,
    is_new=False,
):
    email = normalize_user_email(
        form.email.data
    )

    duplicate_user = (
        User.query
        .filter(
            db.func.lower(User.email)
            == email,
            User.id != (
                user.id
                if user.id is not None
                else -1
            ),
        )
        .first()
    )

    if duplicate_user is not None:
        form.email.errors.append(
            "Another account already uses "
            "this email address."
        )

        return False

    requested_role = form.role.data
    requested_enabled = bool(
        form.is_enabled.data
    )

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

        if not requested_enabled:
            form.is_enabled.errors.append(
                "You cannot disable your own account."
            )

            return False

    reserved_faculty = (
        Faculty.query
        .filter(
            db.func.lower(
                Faculty.pending_teacher_email
            )
            == email
        )
        .first()
    )

    linked_faculty = None

    if user.id is not None:
        linked_faculty = (
            Faculty.query
            .filter_by(
                user_id=user.id
            )
            .first()
        )

    if (
        reserved_faculty is not None
        and requested_role != "teacher"
    ):
        form.email.errors.append(
            "This email is reserved for a "
            "teacher faculty record. Set the "
            "role to Teacher or use another email."
        )

        return False

    if (
        requested_role == "teacher"
        and reserved_faculty is not None
        and linked_faculty is not None
        and reserved_faculty.id
        != linked_faculty.id
    ):
        form.email.errors.append(
            "This email is reserved for a "
            "different faculty record."
        )

        return False

    department_id = (
        form.department_id.data or None
    )

    batch = str(
        form.batch.data or ""
    ).strip()

    section = str(
        form.section.data or ""
    ).strip()

    if requested_role == "student":
        if not department_id:
            form.department_id.errors.append(
                "Students must have a department."
            )

            return False

        if not batch:
            form.batch.errors.append(
                "Students must have a batch."
            )

            return False

    user.full_name = str(
        form.full_name.data or ""
    ).strip()

    user.email = email
    user.role = requested_role
    user.is_enabled = requested_enabled

    if requested_role == "student":
        user.department_id = department_id
        user.batch = batch
        user.section = section or None

    else:
        user.department_id = None
        user.batch = None
        user.section = None

    new_password = str(
        form.password.data or ""
    )

    if new_password:
        user.set_password(
            new_password
        )

    db.session.flush()

    if requested_role == "teacher":
        if (
            linked_faculty is None
            and reserved_faculty is not None
        ):
            reserved_faculty.user_id = user.id
            reserved_faculty.pending_teacher_email = (
                None
            )

            if not reserved_faculty.full_name:
                reserved_faculty.full_name = (
                    user.full_name
                )

    elif linked_faculty is not None:
        linked_faculty.user_id = None

    return True


@admin_bp.route("/users")
@admin_required
def users():
    search_value = str(
        request.args.get("q", "")
    ).strip()

    selected_role = str(
        request.args.get("role", "all")
    ).strip().lower()

    selected_status = str(
        request.args.get("status", "all")
    ).strip().lower()

    query = User.query

    if search_value:
        pattern = f"%{search_value}%"

        query = query.filter(
            db.or_(
                User.full_name.ilike(
                    pattern
                ),
                User.email.ilike(
                    pattern
                ),
                User.batch.ilike(
                    pattern
                ),
                User.section.ilike(
                    pattern
                ),
            )
        )

    if selected_role in {
        "admin",
        "teacher",
        "student",
    }:
        query = query.filter(
            User.role == selected_role
        )

    if selected_status == "enabled":
        query = query.filter(
            User.is_enabled.is_(True)
        )

    elif selected_status == "disabled":
        query = query.filter(
            User.is_enabled.is_(False)
        )

    user_rows = (
        query
        .order_by(
            User.created_at.desc(),
            User.id.desc(),
        )
        .all()
    )

    departments = {
        department.id: department
        for department in Department.query.all()
    }

    faculty_by_user_id = {
        faculty.user_id: faculty
        for faculty in Faculty.query.filter(
            Faculty.user_id.isnot(None)
        ).all()
    }

    counts = {
        "all": User.query.count(),
        "admins": User.query.filter_by(
            role="admin"
        ).count(),
        "teachers": User.query.filter_by(
            role="teacher"
        ).count(),
        "students": User.query.filter_by(
            role="student"
        ).count(),
        "disabled": User.query.filter_by(
            is_enabled=False
        ).count(),
    }

    return render_template(
        "admin/users.html",
        user_rows=user_rows,
        departments=departments,
        faculty_by_user_id=(
            faculty_by_user_id
        ),
        counts=counts,
        search_value=search_value,
        selected_role=selected_role,
        selected_status=selected_status,
        toggle_form=ToggleUserStatusForm(),
    )


@admin_bp.route(
    "/users/create",
    methods=["GET", "POST"],
)
@admin_required
def create_user():
    form = AdminUserForm()

    configure_user_form_choices(form)

    if request.method == "GET":
        form.is_enabled.data = True

    if form.validate_on_submit():
        if not form.password.data:
            form.password.errors.append(
                "A password is required when "
                "creating a user."
            )

        else:
            user = User()

            try:
                db.session.add(user)

                if apply_user_form(
                    user,
                    form,
                    is_new=True,
                ):
                    db.session.commit()

                    flash(
                        f"User {user.full_name} "
                        "created successfully.",
                        "success",
                    )

                    return redirect(
                        url_for("admin.users")
                    )

                db.session.rollback()

            except Exception:
                db.session.rollback()

                current_app.logger.exception(
                    "User creation failed."
                )

                flash(
                    "The user could not be created.",
                    "danger",
                )

    return render_template(
        "admin/user_form.html",
        form=form,
        page_title="Add User",
        user=None,
    )


@admin_bp.route(
    "/users/<int:user_id>/edit",
    methods=["GET", "POST"],
)
@admin_required
def edit_user(user_id):
    user = db.session.get(
        User,
        user_id,
    )

    if user is None:
        abort(404)

    form = AdminUserForm()

    configure_user_form_choices(form)

    if form.validate_on_submit():
        try:
            if apply_user_form(
                user,
                form,
            ):
                db.session.commit()

                flash(
                    f"User {user.full_name} "
                    "updated successfully.",
                    "success",
                )

                return redirect(
                    url_for("admin.users")
                )

            db.session.rollback()

        except Exception:
            db.session.rollback()

            current_app.logger.exception(
                "User update failed."
            )

            flash(
                "The user could not be updated.",
                "danger",
            )

    elif request.method == "GET":
        form.full_name.data = user.full_name
        form.email.data = user.email
        form.role.data = user.role
        form.department_id.data = (
            user.department_id or 0
        )
        form.batch.data = (
            user.batch or ""
        )
        form.section.data = (
            user.section or ""
        )
        form.is_enabled.data = (
            user.is_enabled
        )

    linked_faculty = (
        Faculty.query
        .filter_by(
            user_id=user.id
        )
        .first()
    )

    return render_template(
        "admin/user_form.html",
        form=form,
        page_title="Edit User",
        user=user,
        linked_faculty=linked_faculty,
    )


@admin_bp.route(
    "/users/<int:user_id>/toggle-status",
    methods=["POST"],
)
@admin_required
def toggle_user_status(user_id):
    form = ToggleUserStatusForm()

    if not form.validate_on_submit():
        flash(
            "The account status request "
            "was invalid.",
            "danger",
        )

        return redirect(
            url_for("admin.users")
        )

    user = db.session.get(
        User,
        user_id,
    )

    if user is None:
        abort(404)

    if user.id == current_user.id:
        flash(
            "You cannot disable your own "
            "administrator account.",
            "warning",
        )

        return redirect(
            url_for("admin.users")
        )

    user.is_enabled = not user.is_enabled

    db.session.commit()

    flash(
        f"{user.full_name} is now "
        f"{'enabled' if user.is_enabled else 'disabled'}.",
        "success",
    )

    return redirect(
        url_for("admin.users")
    )


@admin_bp.route("/classrooms")
@admin_required
def classrooms():
    search_value = str(
        request.args.get("q", "")
    ).strip()

    query = Classroom.query

    if search_value:
        query = query.filter(
            Classroom.room_no.ilike(
                f"%{search_value}%"
            )
        )

    classroom_rows = query.order_by(
        Classroom.room_no
    ).all()

    delete_form = DeleteClassroomForm()
    sync_form = SyncClassroomsForm()

    linked_counts = dict(
        db.session.query(
            ClassEvent.classroom_id,
            db.func.count(ClassEvent.id),
        )
        .filter(
            ClassEvent.classroom_id.isnot(None)
        )
        .group_by(ClassEvent.classroom_id)
        .all()
    )

    return render_template(
        "admin/classrooms.html",
        classrooms=classroom_rows,
        search_value=search_value,
        linked_counts=linked_counts,
        delete_form=delete_form,
        sync_form=sync_form,
    )


@admin_bp.route(
    "/classrooms/create",
    methods=["GET", "POST"],
)
@admin_required
def create_classroom():
    form = ClassroomForm()

    if form.validate_on_submit():
        room_no = normalize_room_no(
            form.room_no.data
        )

        existing_classroom = None

        if room_no:
            existing_classroom = (
                Classroom.query
                .filter(
                    db.func.upper(
                        Classroom.room_no
                    ) == room_no
                )
                .first()
            )

        if not room_no:
            form.room_no.errors.append(
                "Please enter a valid room number."
            )

        elif existing_classroom is not None:
            form.room_no.errors.append(
                "This classroom already exists."
            )

        else:
            classroom = Classroom(
                room_no=room_no,
                room_type=form.room_type.data,
            )

            db.session.add(classroom)
            db.session.commit()

            flash(
                f"Classroom {room_no} added successfully.",
                "success",
            )

            return redirect(
                url_for("admin.classrooms")
            )

    return render_template(
        "admin/classroom_form.html",
        form=form,
        page_title="Add Classroom",
        submit_label="Add Classroom",
    )


@admin_bp.route(
    "/classrooms/<int:classroom_id>/edit",
    methods=["GET", "POST"],
)
@admin_required
def edit_classroom(classroom_id):
    classroom = db.session.get(
        Classroom,
        classroom_id,
    )

    if classroom is None:
        abort(404)

    form = ClassroomForm(
        obj=classroom
    )

    if form.validate_on_submit():
        room_no = normalize_room_no(
            form.room_no.data
        )

        duplicate = None

        if room_no:
            duplicate = (
                Classroom.query
                .filter(
                    db.func.upper(
                        Classroom.room_no
                    ) == room_no,
                    Classroom.id != classroom.id,
                )
                .first()
            )

        if not room_no:
            form.room_no.errors.append(
                "Please enter a valid room number."
            )

        elif duplicate is not None:
            form.room_no.errors.append(
                "Another classroom already uses this room number."
            )

        else:
            classroom.room_no = room_no
            classroom.room_type = (
                form.room_type.data
            )

            ClassEvent.query.filter_by(
                classroom_id=classroom.id
            ).update(
                {ClassEvent.room_raw: room_no},
                synchronize_session=False,
            )

            db.session.commit()

            flash(
                f"Classroom {room_no} updated successfully.",
                "success",
            )

            return redirect(
                url_for("admin.classrooms")
            )

    if request.method == "GET":
        form.room_no.data = classroom.room_no
        form.room_type.data = (
            classroom.room_type
        )

    return render_template(
        "admin/classroom_form.html",
        form=form,
        page_title="Edit Classroom",
        submit_label="Save Changes",
        classroom=classroom,
    )


@admin_bp.route(
    "/classrooms/<int:classroom_id>/delete",
    methods=["POST"],
)
@admin_required
def delete_classroom(classroom_id):
    form = DeleteClassroomForm()

    if not form.validate_on_submit():
        flash(
            "The delete request was invalid.",
            "danger",
        )

        return redirect(
            url_for("admin.classrooms")
        )

    classroom = db.session.get(
        Classroom,
        classroom_id,
    )

    if classroom is None:
        abort(404)

    linked_event_count = (
        ClassEvent.query
        .filter_by(
            classroom_id=classroom.id
        )
        .count()
    )

    if linked_event_count:
        flash(
            f"Classroom {classroom.room_no} cannot be deleted because "
            f"it is linked to {linked_event_count} class event(s).",
            "warning",
        )

        return redirect(
            url_for("admin.classrooms")
        )

    room_no = classroom.room_no

    db.session.delete(classroom)
    db.session.commit()

    flash(
        f"Classroom {room_no} deleted successfully.",
        "success",
    )

    return redirect(
        url_for("admin.classrooms")
    )


@admin_bp.route(
    "/classrooms/sync",
    methods=["POST"],
)
@admin_required
def sync_classrooms():
    form = SyncClassroomsForm()

    if not form.validate_on_submit():
        flash(
            "The synchronization request was invalid.",
            "danger",
        )

        return redirect(
            url_for("admin.classrooms")
        )

    published_events = (
        ClassEvent.query
        .join(
            RoutineImport,
            RoutineImport.id
            == ClassEvent.routine_import_id,
        )
        .filter(
            RoutineImport.status == "published",
            ClassEvent.room_raw.isnot(None),
            ClassEvent.room_raw != "",
        )
        .all()
    )

    classroom_lookup = (
        build_classroom_lookup()
    )

    classrooms_before = len(
        classroom_lookup
    )
    linked_count = 0

    try:
        for event in published_events:
            classroom = get_or_create_classroom(
                event.room_raw,
                classroom_lookup,
            )

            if classroom is None:
                continue

            normalized_room = (
                classroom.room_no
            )

            if (
                event.classroom_id
                != classroom.id
            ):
                event.classroom_id = classroom.id
                linked_count += 1

            event.room_raw = normalized_room

        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Classroom synchronization failed."
        )

        flash(
            "Classroom synchronization failed.",
            "danger",
        )

        return redirect(
            url_for("admin.classrooms")
        )

    created_count = (
        len(classroom_lookup)
        - classrooms_before
    )

    flash(
        f"Classroom synchronization completed: "
        f"{created_count} classroom(s) created and "
        f"{linked_count} class event(s) linked.",
        "success",
    )

    return redirect(
        url_for("admin.classrooms")
    )


def configure_faculty_form_choices(form):
    departments = (
        Department.query
        .order_by(
            Department.department_name
        )
        .all()
    )

    form.department_id.choices = [
        (
            department.id,
            (
                f"{department.department_code} - "
                f"{department.department_name}"
                + (
                    ""
                    if department.is_active
                    else " (Inactive)"
                )
            ),
        )
        for department in departments
    ]


def normalize_email(value):
    return str(value or "").strip().lower()


def assign_teacher_email(
    faculty,
    email_value,
):
    email = normalize_email(email_value)

    if not email:
        faculty.user_id = None
        faculty.pending_teacher_email = None

        return {
            "status": "unlinked",
            "email": "",
            "teacher": None,
        }

    duplicate_pending = (
        Faculty.query
        .filter(
            Faculty.id != faculty.id,
            db.func.lower(
                Faculty.pending_teacher_email
            )
            == email,
        )
        .first()
    )

    if duplicate_pending is not None:
        raise ValueError(
            "This email is already reserved for "
            f"faculty {duplicate_pending.short_name}."
        )

    user = (
        User.query
        .filter(
            db.func.lower(User.email)
            == email
        )
        .first()
    )

    if user is not None:
        if user.role != "teacher":
            raise ValueError(
                "This email belongs to a non-teacher "
                "account. Use a teacher email."
            )

        linked_faculty = (
            Faculty.query
            .filter(
                Faculty.id != faculty.id,
                Faculty.user_id == user.id,
            )
            .first()
        )

        if linked_faculty is not None:
            raise ValueError(
                "This teacher account is already linked "
                f"to faculty {linked_faculty.short_name}."
            )

        faculty.user_id = user.id
        faculty.pending_teacher_email = None

        if not faculty.full_name:
            faculty.full_name = user.full_name

        return {
            "status": "linked",
            "email": email,
            "teacher": user,
        }

    faculty.user_id = None
    faculty.pending_teacher_email = email

    return {
        "status": "pending",
        "email": email,
        "teacher": None,
    }


@admin_bp.route("/faculty")
@admin_required
def faculty_members():
    try:
        sync_result = (
            sync_faculty_records_from_published()
        )

        db.session.commit()

        if (
            sync_result["created"]
            or sync_result["linked"]
        ):
            flash(
                "Faculty list updated automatically: "
                f"{sync_result['created']} faculty "
                "record(s) created and "
                f"{sync_result['linked']} class "
                "event(s) linked.",
                "success",
            )

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Automatic faculty list update failed."
        )

        flash(
            "The faculty list could not be "
            "updated automatically.",
            "warning",
        )

    search_value = str(
        request.args.get("q", "")
    ).strip()

    query = Faculty.query

    if search_value:
        search_pattern = (
            f"%{search_value}%"
        )

        query = (
            query
            .outerjoin(
                User,
                Faculty.user_id == User.id,
            )
            .filter(
                db.or_(
                    Faculty.short_name.ilike(
                        search_pattern
                    ),
                    Faculty.full_name.ilike(
                        search_pattern
                    ),
                    Faculty
                    .pending_teacher_email
                    .ilike(
                        search_pattern
                    ),
                    User.email.ilike(
                        search_pattern
                    ),
                )
            )
        )

    faculty_rows = query.order_by(
        Faculty.short_name
    ).all()

    department_by_id = {
        department.id: department
        for department in Department.query.all()
    }

    user_by_id = {
        user.id: user
        for user in User.query.filter_by(
            role="teacher"
        ).all()
    }

    linked_event_counts = dict(
        db.session.query(
            ClassEvent.faculty_id,
            db.func.count(
                ClassEvent.id
            ),
        )
        .filter(
            ClassEvent.faculty_id.isnot(None)
        )
        .group_by(
            ClassEvent.faculty_id
        )
        .all()
    )

    return render_template(
        "admin/faculty.html",
        faculty_rows=faculty_rows,
        department_by_id=department_by_id,
        user_by_id=user_by_id,
        linked_event_counts=(
            linked_event_counts
        ),
        search_value=search_value,
        delete_form=DeleteFacultyForm(),
        sync_form=SyncFacultyForm(),
    )


@admin_bp.route(
    "/faculty/create",
    methods=["GET", "POST"],
)
@admin_required
def create_faculty():
    form = FacultyForm()

    configure_faculty_form_choices(form)

    if form.validate_on_submit():
        short_name = normalize_text(
            form.short_name.data
        )

        department_id = (
            form.department_id.data
        )

        duplicate = (
            Faculty.query
            .filter(
                Faculty.department_id
                == department_id,
                db.func.upper(
                    Faculty.short_name
                )
                == short_name,
            )
            .first()
        )

        if duplicate is not None:
            form.short_name.errors.append(
                "This faculty short name "
                "already exists in the "
                "selected department."
            )

        else:
            faculty = Faculty(
                department_id=department_id,
                user_id=None,
                pending_teacher_email=None,
                short_name=short_name,
                full_name=(
                    str(
                        form.full_name.data
                        or ""
                    ).strip()
                    or None
                ),
            )

            db.session.add(faculty)
            db.session.flush()

            try:
                link_result = assign_teacher_email(
                    faculty,
                    form.teacher_email.data,
                )

                db.session.commit()

            except ValueError as error:
                db.session.rollback()

                form.teacher_email.errors.append(
                    str(error)
                )

                return render_template(
                    "admin/faculty_form.html",
                    form=form,
                    page_title="Add Faculty Manually",
                )

            if link_result["status"] == "linked":
                message = (
                    f"Faculty {short_name} was created "
                    "and linked to the existing "
                    "teacher account."
                )

            elif link_result["status"] == "pending":
                message = (
                    f"Faculty {short_name} was created. "
                    "The teacher email is reserved and "
                    "will link automatically after "
                    "registration."
                )

            else:
                message = (
                    f"Faculty {short_name} "
                    "was created successfully."
                )

            flash(
                message,
                "success",
            )

            return redirect(
                url_for(
                    "admin.faculty_members"
                )
            )

    return render_template(
        "admin/faculty_form.html",
        form=form,
        page_title="Add Faculty Manually",
    )


@admin_bp.route(
    "/faculty/<int:faculty_id>/edit",
    methods=["GET", "POST"],
)
@admin_required
def edit_faculty(faculty_id):
    faculty = db.session.get(
        Faculty,
        faculty_id,
    )

    if faculty is None:
        abort(404)

    form = FacultyEmailLinkForm()

    current_teacher = None

    if faculty.user_id:
        current_teacher = db.session.get(
            User,
            faculty.user_id,
        )

    if form.validate_on_submit():
        try:
            link_result = assign_teacher_email(
                faculty,
                form.teacher_email.data,
            )

            db.session.commit()

        except ValueError as error:
            db.session.rollback()

            form.teacher_email.errors.append(
                str(error)
            )

            return render_template(
                "admin/faculty_link.html",
                form=form,
                faculty=faculty,
                current_teacher=(
                    current_teacher
                ),
            )

        if link_result["status"] == "linked":
            flash(
                f"Faculty {faculty.short_name} "
                "was linked to "
                f"{link_result['email']}.",
                "success",
            )

        elif link_result["status"] == "pending":
            flash(
                f"{link_result['email']} is now "
                "reserved for faculty "
                f"{faculty.short_name}. The account "
                "will link automatically when the "
                "teacher registers.",
                "success",
            )

        else:
            flash(
                f"Teacher email removed from "
                f"faculty {faculty.short_name}.",
                "info",
            )

        return redirect(
            url_for(
                "admin.faculty_members"
            )
        )

    if request.method == "GET":
        form.teacher_email.data = (
            current_teacher.email
            if current_teacher is not None
            else (
                faculty.pending_teacher_email
                or ""
            )
        )

    return render_template(
        "admin/faculty_link.html",
        form=form,
        faculty=faculty,
        current_teacher=current_teacher,
    )


@admin_bp.route(
    "/faculty/<int:faculty_id>/delete",
    methods=["POST"],
)
@admin_required
def delete_faculty(faculty_id):
    form = DeleteFacultyForm()

    if not form.validate_on_submit():
        flash(
            "The delete request was invalid.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.faculty_members"
            )
        )

    faculty = db.session.get(
        Faculty,
        faculty_id,
    )

    if faculty is None:
        abort(404)

    linked_event_count = (
        ClassEvent.query
        .filter_by(
            faculty_id=faculty.id
        )
        .count()
    )

    if linked_event_count:
        flash(
            f"Faculty {faculty.short_name} "
            "cannot be deleted because it "
            f"is linked to {linked_event_count} "
            "class event(s).",
            "warning",
        )

        return redirect(
            url_for(
                "admin.faculty_members"
            )
        )

    short_name = faculty.short_name

    db.session.delete(faculty)
    db.session.commit()

    flash(
        f"Faculty {short_name} "
        "deleted successfully.",
        "success",
    )

    return redirect(
        url_for(
            "admin.faculty_members"
        )
    )


@admin_bp.route(
    "/faculty/sync",
    methods=["POST"],
)
@admin_required
def sync_faculty():
    form = SyncFacultyForm()

    if not form.validate_on_submit():
        flash(
            "The synchronization request "
            "was invalid.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.faculty_members"
            )
        )

    try:
        sync_result = (
            sync_faculty_records_from_published()
        )

        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Faculty synchronization failed."
        )

        flash(
            "Faculty synchronization failed.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.faculty_members"
            )
        )

    flash(
        "Faculty synchronization completed: "
        f"{sync_result['created']} faculty "
        "record(s) created, "
        f"{sync_result['linked']} class "
        "event(s) linked and "
        f"{sync_result['skipped']} empty or "
        "placeholder faculty value(s) skipped.",
        "success",
    )

    return redirect(
        url_for(
            "admin.faculty_members"
        )
    )


@admin_bp.route(
    "/routines/upload",
    methods=["GET", "POST"],
)
@admin_required
def upload_routine():
    form = RoutineUploadForm()

    departments = (
        Department.query
        .filter_by(is_active=True)
        .order_by(
            Department.department_name
        )
        .all()
    )

    semesters = (
        Semester.query
        .order_by(
            Semester.is_active.desc(),
            Semester.id.desc(),
        )
        .all()
    )

    form.department_id.choices = [
        (
            department.id,
            f"{department.department_code} - "
            f"{department.department_name}",
        )
        for department in departments
    ]

    form.semester_id.choices = [
        (
            semester.id,
            (
                semester.semester_name
                + (
                    " (Active)"
                    if semester.is_active
                    else ""
                )
            ),
        )
        for semester in semesters
    ]

    if form.validate_on_submit():
        routine_file = form.routine_file.data

        original_name = secure_filename(
            routine_file.filename
        )

        if not original_name:
            flash(
                "Please select a valid file.",
                "danger",
            )

            return render_template(
                "admin/routine_upload.html",
                form=form,
            )

        extension = Path(original_name).suffix.lower().lstrip(".")
        unique_name = f"{uuid4().hex}_{original_name}"
        upload_root = routine_upload_root()

        upload_root.mkdir(
            parents=True,
            exist_ok=True,
        )

        saved_path = routine_upload_path(unique_name)
        with saved_path.open("xb") as destination:
            routine_file.save(destination)

        try:
            detected_file_type = validate_routine_file(
                saved_path
            )
            if detected_file_type != extension:
                raise ValueError(
                    "The file content does not match its extension."
                )
        except (OSError, ValueError) as error:
            try:
                saved_path.unlink()
            except FileNotFoundError:
                pass
            current_app.logger.info(
                "Rejected invalid routine upload (%s).",
                type(error).__name__,
            )
            flash(
                "The uploaded file is not a readable PDF or XLSX routine.",
                "danger",
            )
            return render_template(
                "admin/routine_upload.html",
                form=form,
            ), 400

        routine_import = RoutineImport(
            department_id=form.department_id.data,
            semester_id=form.semester_id.data,
            uploaded_by=current_user.id,
            file_name=unique_name,
            file_type=detected_file_type,
            parser_name=None,
            status="uploaded",
        )

        db.session.add(routine_import)
        db.session.commit()

        try:
            parse_result = ParserRouter.parse(
                saved_path
            )

            selected_department = db.session.get(
                Department,
                form.department_id.data,
            )

            detected_department = parse_result.get(
                "department"
            )

            if selected_department is None:
                routine_import.status = "failed"
                db.session.commit()

                flash(
                    "The selected department was not found.",
                    "danger",
                )

                return redirect(
                    url_for(
                        "admin.routine_imports"
                    )
                )

            selected_department_code = (
                selected_department
                .department_code
                .strip()
                .upper()
            )

            detected_department_code = (
                detected_department.strip().upper()
                if detected_department
                else None
            )

            if (
                detected_department_code
                and detected_department_code
                != selected_department_code
            ):
                routine_import.status = "failed"
                db.session.commit()

                flash(
                    (
                        "Department mismatch. "
                        f"You selected "
                        f"{selected_department_code}, "
                        "but the uploaded file appears "
                        f"to be {detected_department_code}."
                    ),
                    "danger",
                )

                return redirect(
                    url_for(
                        "admin.routine_imports"
                    )
                )

            parser_name = parse_result[
                "parser_name"
            ]

            events = parse_result.get(
                "events",
                [],
            )

            routine_import.parser_name = parser_name

            if not events:
                routine_import.status = "uploaded"
                db.session.commit()

                flash(
                    (
                        "The file was uploaded and "
                        "extracted successfully, but a "
                        "department-specific parser is "
                        "not available yet."
                    ),
                    "info",
                )

                return redirect(
                    url_for(
                        "admin.routine_imports"
                    )
                )

            validation_result = (
                EventValidator.validate(
                    events
                )
            )

            StagingService.save(
                routine_import_id=(
                    routine_import.id
                ),
                events=events,
                issues=(
                    validation_result["issues"]
                ),
                parser_name=parser_name,
            )

            flash(
                (
                    "Routine parsed successfully. "
                    f"{len(events)} events found."
                ),
                "success",
            )

            return redirect(
                url_for(
                    "admin.review_routine",
                    import_id=routine_import.id,
                )
            )

        except Exception:
            db.session.rollback()

            routine_import = db.session.get(
                RoutineImport,
                routine_import.id,
            )

            if routine_import is not None:
                routine_import.status = "failed"
                db.session.commit()

            current_app.logger.exception(
                "Routine parsing failed."
            )

            flash(
                "Routine parsing failed. Please check the file and try again.",
                "danger",
            )

            return redirect(
                url_for(
                    "admin.routine_imports"
                )
            )

    return render_template(
        "admin/routine_upload.html",
        form=form,
    )


@admin_bp.route("/routines")
@admin_required
def routine_imports():
    imports = RoutineImport.query.order_by(
        RoutineImport.uploaded_at.desc()
    ).all()

    reprocess_form = PublishRoutineForm()
    unpublish_form = UnpublishRoutineForm()

    return render_template(
        "admin/routine_imports.html",
        imports=imports,
        reprocess_form=reprocess_form,
        unpublish_form=unpublish_form,
    )


@admin_bp.route(
    "/routines/<int:import_id>/reprocess",
    methods=["POST"],
)
@admin_required
def reprocess_routine(import_id):
    form = PublishRoutineForm()

    if not form.validate_on_submit():
        flash(
            "The reprocess request was invalid. "
            "Please try again.",
            "danger",
        )

        return redirect(
            url_for("admin.routine_imports")
        )

    routine_import = db.session.get(
        RoutineImport,
        import_id,
    )

    if routine_import is None:
        abort(404)

    if routine_import.status == "published":
        flash(
            "Published routines cannot be reprocessed.",
            "warning",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    if routine_import.status == "processing":
        flash(
            "This routine is already being processed.",
            "warning",
        )

        return redirect(
            url_for("admin.routine_imports")
        )

    try:
        saved_path = routine_upload_path(
            routine_import.file_name
        )
    except ValueError:
        current_app.logger.error(
            "Stored routine import %s has an unsafe filename.",
            routine_import.id,
        )
        routine_import.status = "failed"
        db.session.commit()
        flash(
            "The uploaded routine file could not be found.",
            "danger",
        )
        return redirect(url_for("admin.routine_imports"))

    if not saved_path.is_file():
        routine_import.status = "failed"
        db.session.commit()

        flash(
            "The uploaded routine file could not be found.",
            "danger",
        )

        return redirect(
            url_for("admin.routine_imports")
        )

    try:
        routine_import.status = "processing"
        db.session.commit()

        parse_result = ParserRouter.parse(
            saved_path
        )

        selected_department = db.session.get(
            Department,
            routine_import.department_id,
        )

        if selected_department is None:
            raise ValueError(
                "The selected department was not found."
            )

        detected_department = parse_result.get(
            "department"
        )

        selected_department_code = (
            selected_department
            .department_code
            .strip()
            .upper()
        )

        detected_department_code = (
            detected_department.strip().upper()
            if detected_department
            else None
        )

        if (
            detected_department_code
            and detected_department_code
            != selected_department_code
        ):
            raise ValueError(
                "Department mismatch. "
                f"The import is assigned to "
                f"{selected_department_code}, "
                "but the file appears to be "
                f"{detected_department_code}."
            )

        parser_name = parse_result[
            "parser_name"
        ]

        events = parse_result.get(
            "events",
            [],
        )

        validation_result = (
            EventValidator.validate(events)
            if events
            else {"issues": []}
        )

        existing_row_ids = [
            row_id
            for (row_id,) in (
                db.session.query(
                    StagingRow.id
                )
                .filter(
                    StagingRow
                    .routine_import_id
                    == routine_import.id
                )
                .all()
            )
        ]

        if existing_row_ids:
            ValidationIssue.query.filter(
                ValidationIssue
                .staging_row_id
                .in_(existing_row_ids)
            ).delete(
                synchronize_session=False
            )

        StagingRow.query.filter_by(
            routine_import_id=routine_import.id
        ).delete(
            synchronize_session=False
        )

        db.session.flush()

        routine_import.parser_name = parser_name

        if not events:
            routine_import.status = "uploaded"
            db.session.commit()

            flash(
                "The file was reprocessed, but no "
                "routine events were found.",
                "warning",
            )

            return redirect(
                url_for("admin.routine_imports")
            )

        StagingService.save(
            routine_import_id=(
                routine_import.id
            ),
            events=events,
            issues=(
                validation_result["issues"]
            ),
            parser_name=parser_name,
        )

        routine_import = db.session.get(
            RoutineImport,
            import_id,
        )

        routine_import.parser_name = parser_name
        routine_import.status = "review"
        db.session.commit()

        flash(
            "Routine reprocessed successfully. "
            f"{len(events)} event(s) found.",
            "success",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    except Exception as error:
        db.session.rollback()

        routine_import = db.session.get(
            RoutineImport,
            import_id,
        )

        if routine_import is not None:
            routine_import.status = "failed"
            db.session.commit()

        current_app.logger.exception(
            "Routine reprocessing failed."
        )

        flash(
            f"Routine reprocessing failed: {error}",
            "danger",
        )

        return redirect(
            url_for("admin.routine_imports")
        )


@admin_bp.route(
    "/routines/<int:import_id>/review"
)
@admin_required
def review_routine(import_id):
    routine_import = db.session.get(
        RoutineImport,
        import_id,
    )

    if routine_import is None:
        abort(404)

    selected_status = request.args.get(
        "status",
        "all",
    )

    rows_query = StagingRow.query.filter_by(
        routine_import_id=import_id
    )

    if selected_status in {
        "valid",
        "warning",
        "invalid",
    }:
        rows_query = rows_query.filter_by(
            status=selected_status
        )

    staging_rows = rows_query.order_by(
        StagingRow.day_raw,
        StagingRow.start_time_raw,
        StagingRow.batch_raw,
        StagingRow.section_raw,
        StagingRow.id,
    ).all()

    all_rows = StagingRow.query.filter_by(
        routine_import_id=import_id
    ).all()

    row_ids = [
        row.id
        for row in all_rows
    ]

    issues_by_row = {}

    if row_ids:
        validation_issues = (
            ValidationIssue.query
            .filter(
                ValidationIssue
                .staging_row_id
                .in_(row_ids)
            )
            .order_by(
                ValidationIssue.id
            )
            .all()
        )

        for issue in validation_issues:
            issues_by_row.setdefault(
                issue.staging_row_id,
                [],
            ).append(issue)

    counts = {
        "all": len(all_rows),
        "valid": sum(
            row.status == "valid"
            for row in all_rows
        ),
        "warning": sum(
            row.status == "warning"
            for row in all_rows
        ),
        "invalid": sum(
            row.status == "invalid"
            for row in all_rows
        ),
    }

    publish_form = PublishRoutineForm()
    delete_form = PublishRoutineForm()
    unpublish_form = UnpublishRoutineForm()

    return render_template(
        "admin/routine_review.html",
        routine_import=routine_import,
        staging_rows=staging_rows,
        issues_by_row=issues_by_row,
        counts=counts,
        selected_status=selected_status,
        publish_form=publish_form,
        delete_form=delete_form,
        unpublish_form=unpublish_form,
    )


@admin_bp.route(
    "/routines/<int:import_id>/publish",
    methods=["POST"],
)
@admin_required
def publish_routine(import_id):
    form = PublishRoutineForm()

    if not form.validate_on_submit():
        flash(
            "The publish request was invalid. "
            "Please try again.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    routine_import = db.session.get(
        RoutineImport,
        import_id,
    )

    if routine_import is None:
        abort(404)

    if routine_import.status == "published":
        flash(
            "This routine has already been published.",
            "warning",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    existing_live_event_count = (
        ClassEvent.query
        .filter_by(
            routine_import_id=import_id
        )
        .count()
    )

    if existing_live_event_count:
        flash(
            "This routine still has live class events. "
            "Unpublish it first before publishing again.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    staging_rows = StagingRow.query.filter_by(
        routine_import_id=import_id
    ).order_by(
        StagingRow.id
    ).all()

    if not staging_rows:
        flash(
            "This routine does not contain any rows.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    invalid_rows = [
        row
        for row in staging_rows
        if row.status == "invalid"
    ]
  


    if invalid_rows:
        flash(
            (
                "The routine cannot be published. "
                f"{len(invalid_rows)} invalid row(s) "
                "must be corrected first."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
                status="invalid",
            )
        )


    department_lookup = (
        build_department_lookup()
    )

    course_lookup = build_course_lookup(
        routine_import.department_id
    )

    faculty_lookup = build_faculty_lookup(
        routine_import.department_id
    )

    created_faculty_count = 0

    classroom_lookup = (
        build_classroom_lookup()
    )

    grouped_events = {}

    try:
        for row in staging_rows:
            student_department = (
                department_lookup.get(
                    normalize_text(
                        row.student_department_raw
                    )
                )
            )

            if student_department is None:
                raise ValueError(
                    "Unknown student department "
                    f"'{row.student_department_raw}' "
                    f"in staging row #{row.id}."
                )

            batch = str(
                row.batch_raw or ""
            ).strip()

            if not batch:
                raise ValueError(
                    f"Batch is missing in row #{row.id}."
                )

            start_time = parse_routine_time(
                row.start_time_raw
            )

            end_time = parse_routine_time(
                row.end_time_raw
            )

            if end_time <= start_time:
                raise ValueError(
                    "End time must be later than "
                    f"start time in row #{row.id}."
                )

            day_of_week = str(
                row.day_raw or ""
            ).strip().title()

            allowed_days = {
                "Sunday",
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
            }

            if day_of_week not in allowed_days:
                raise ValueError(
                    f"Invalid day in row #{row.id}: "
                    f"{row.day_raw}"
                )

            class_type = normalize_text(
                row.class_type_raw
            ).lower()

            allowed_class_types = {
                "theory",
                "lab",
                "workshop",
                "acm",
                "other",
            }

            if class_type not in allowed_class_types:
                class_type = "other"

            event_key = (
                day_of_week,
                start_time,
                end_time,
                normalize_text(
                    row.course_raw
                ),
                normalize_text(
                    row.faculty_raw
                ),
                normalize_text(
                    row.room_raw
                ),
                class_type,
                normalize_text(
                    row.source_location
                ),
            )

            if event_key not in grouped_events:
                grouped_events[event_key] = {
                    "row": row,
                    "day_of_week": day_of_week,
                    "start_time": start_time,
                    "end_time": end_time,
                    "class_type": class_type,
                    "audiences": set(),
                }

            grouped_events[
                event_key
            ]["audiences"].add(
                (
                    student_department.id,
                    batch,
                    str(
                        row.section_raw or ""
                    ).strip(),
                )
            )

        published_event_count = 0
        published_audience_count = 0

        for event_data in grouped_events.values():
            source_row = event_data["row"]

            course = course_lookup.get(
                normalize_text(
                    source_row.course_raw
                )
            )

            faculty, faculty_created = (
                get_or_create_faculty(
                    source_row.faculty_raw,
                    routine_import.department_id,
                    faculty_lookup,
                )
            )

            if faculty_created:
                created_faculty_count += 1

            classroom = get_or_create_classroom(
                source_row.room_raw,
                classroom_lookup,
            )

            normalized_room = (
                classroom.room_no
                if classroom is not None
                else None
            )

            class_event = ClassEvent(
                routine_import_id=(
                    routine_import.id
                ),
                semester_id=(
                    routine_import.semester_id
                ),
                source_department_id=(
                    routine_import.department_id
                ),
                course_id=(
                    course.id
                    if course
                    else None
                ),
                faculty_id=(
                    faculty.id
                    if faculty
                    else None
                ),
                classroom_id=(
                    classroom.id
                    if classroom
                    else None
                ),
                day_of_week=(
                    event_data["day_of_week"]
                ),
                start_time=(
                    event_data["start_time"]
                ),
                end_time=(
                    event_data["end_time"]
                ),
                class_type=(
                    event_data["class_type"]
                ),
                course_raw=(
                    source_row.course_raw
                ),
                faculty_raw=(
                    faculty.short_name
                    if faculty
                    else source_row.faculty_raw
                ),
                room_raw=normalized_room,
                source_location=(
                    source_row.source_location
                ),
            )

            db.session.add(class_event)
            db.session.flush()

            published_event_count += 1

            for audience in event_data[
                "audiences"
            ]:
                (
                    student_department_id,
                    audience_batch,
                    audience_section,
                ) = audience

                db.session.add(
                    ClassEventAudience(
                        class_event_id=(
                            class_event.id
                        ),
                        student_department_id=(
                            student_department_id
                        ),
                        batch=audience_batch,
                        section=audience_section,
                    )
                )

                published_audience_count += 1

        routine_import.status = "published"

        routine_import.published_at = (
            datetime.now(timezone.utc)
        )

        db.session.commit()

    except Exception as error:
        db.session.rollback()

        current_app.logger.exception(
            "Routine publishing failed."
        )

        flash(
            f"Routine publishing failed: {error}",
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    flash(
        (
            "Routine published successfully. "
            f"{published_event_count} class event(s), "
            f"{published_audience_count} audience "
            "record(s) and "
            f"{created_faculty_count} new faculty "
            "record(s) were created."
        ),
        "success",
    )

    return redirect(
        url_for(
            "admin.review_routine",
            import_id=import_id,
        )
    )


@admin_bp.route(
    "/routines/<int:import_id>/unpublish",
    methods=["POST"],
)
@admin_required
def unpublish_routine(import_id):
    form = UnpublishRoutineForm()

    if not form.validate_on_submit():
        flash(
            "The unpublish request was invalid. "
            "Please try again.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    routine_import = db.session.get(
        RoutineImport,
        import_id,
    )

    if routine_import is None:
        abort(404)

    if routine_import.status != "published":
        flash(
            "Only a published routine can be unpublished.",
            "warning",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    event_ids = [
        event_id
        for (event_id,) in (
            db.session.query(
                ClassEvent.id
            )
            .filter(
                ClassEvent.routine_import_id
                == import_id
            )
            .all()
        )
    ]

    try:
        deleted_audience_count = 0

        if event_ids:
            deleted_audience_count = (
                ClassEventAudience.query
                .filter(
                    ClassEventAudience
                    .class_event_id
                    .in_(event_ids)
                )
                .delete(
                    synchronize_session=False
                )
            )

        deleted_event_count = (
            ClassEvent.query
            .filter_by(
                routine_import_id=import_id
            )
            .delete(
                synchronize_session=False
            )
        )

        routine_import.status = "review"
        routine_import.published_at = None

        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Routine unpublishing failed."
        )

        flash(
            "Routine unpublishing failed. "
            "No changes were saved.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    flash(
        "Routine unpublished successfully. "
        f"{deleted_event_count} live class event(s) "
        f"and {deleted_audience_count} audience "
        "record(s) were removed. "
        "The review rows were kept.",
        "success",
    )

    return redirect(
        url_for(
            "admin.review_routine",
            import_id=import_id,
        )
    )


@admin_bp.route(
    "/routines/<int:import_id>/rows/"
    "<int:row_id>/delete",
    methods=["POST"],
)
@admin_required
def delete_staging_row(import_id, row_id):
    form = PublishRoutineForm()

    if not form.validate_on_submit():
        flash(
            "The delete request was invalid. "
            "Please try again.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    routine_import = db.session.get(
        RoutineImport,
        import_id,
    )

    if routine_import is None:
        abort(404)

    staging_row = db.session.get(
        StagingRow,
        row_id,
    )

    if (
        staging_row is None
        or staging_row.routine_import_id
        != import_id
    ):
        abort(404)

    if routine_import.status == "published":
        flash(
            "Published routine rows cannot be deleted.",
            "warning",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    selected_status = request.form.get(
        "selected_status",
        "all",
    )

    if selected_status not in {
        "all",
        "valid",
        "warning",
        "invalid",
    }:
        selected_status = "all"

    try:
        ValidationIssue.query.filter_by(
            staging_row_id=staging_row.id
        ).delete(
            synchronize_session=False
        )

        db.session.delete(staging_row)
        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Failed to delete staging row."
        )

        flash(
            "The routine row could not be deleted.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
                status=selected_status,
            )
        )

    flash(
        f"Routine row #{row_id} deleted successfully.",
        "success",
    )

    return redirect(
        url_for(
            "admin.review_routine",
            import_id=import_id,
            status=selected_status,
        )
    )


@admin_bp.route(
    "/routines/<int:import_id>/rows/"
    "<int:row_id>/edit",
    methods=["GET", "POST"],
)
@admin_required
def edit_staging_row(import_id, row_id):
    routine_import = db.session.get(
        RoutineImport,
        import_id,
    )

    if routine_import is None:
        abort(404)

    staging_row = db.session.get(
        StagingRow,
        row_id,
    )

    if (
        staging_row is None
        or staging_row.routine_import_id
        != import_id
    ):
        abort(404)

    if routine_import.status == "published":
        flash(
            "Published routine rows cannot be edited.",
            "warning",
        )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    form = StagingRowEditForm()

    if form.validate_on_submit():
        staging_row.day_raw = (
            form.day_raw.data.strip()
        )

        staging_row.start_time_raw = (
            form.start_time_raw.data.strip()
        )

        staging_row.end_time_raw = (
            form.end_time_raw.data.strip()
        )

        staging_row.student_department_raw = (
            form.student_department_raw
            .data
            .strip()
        )

        staging_row.batch_raw = (
            form.batch_raw.data.strip()
        )

        staging_row.section_raw = (
            form.section_raw.data.strip()
            if form.section_raw.data
            else ""
        )

        staging_row.course_raw = (
            form.course_raw.data.strip()
        )

        staging_row.faculty_raw = (
            form.faculty_raw.data.strip()
            if form.faculty_raw.data
            else ""
        )

        staging_row.room_raw = (
            form.room_raw.data.strip()
            if form.room_raw.data
            else ""
        )

        staging_row.class_type_raw = (
            form.class_type_raw.data.strip()
        )

        event = {
            "source_department": (
                staging_row
                .source_department_raw
            ),
            "day": staging_row.day_raw,
            "course": staging_row.course_raw,
            "faculty": (
                staging_row.faculty_raw
                or None
            ),
            "room": (
                staging_row.room_raw
                or None
            ),
            "start_time": (
                staging_row.start_time_raw
            ),
            "end_time": (
                staging_row.end_time_raw
            ),
            "class_type": (
                staging_row.class_type_raw
            ),
            "audiences": [
                {
                    "department": (
                        staging_row
                        .student_department_raw
                    ),
                    "batch": (
                        staging_row.batch_raw
                    ),
                    "section": (
                        staging_row.section_raw
                        or ""
                    ),
                }
            ],
        }

        current_issues = (
            EventValidator.validate_event(
                event,
                event_index=1,
            )
        )

        ValidationIssue.query.filter_by(
            staging_row_id=staging_row.id
        ).delete(
            synchronize_session=False
        )

        error_count = sum(
            issue["severity"] == "error"
            for issue in current_issues
        )

        warning_count = sum(
            issue["severity"] == "warning"
            for issue in current_issues
        )

        if error_count:
            staging_row.status = "invalid"
            staging_row.confidence_score = (
                0.0000
            )

        elif warning_count:
            staging_row.status = "warning"
            staging_row.confidence_score = (
                0.7500
            )

        else:
            staging_row.status = "valid"
            staging_row.confidence_score = (
                1.0000
            )

        for issue in current_issues:
            db.session.add(
                ValidationIssue(
                    staging_row_id=(
                        staging_row.id
                    ),
                    issue_type=issue.get(
                        "field",
                        "validation",
                    ),
                    field_name=issue.get(
                        "field"
                    ),
                    message=issue.get(
                        "message",
                        "Validation issue.",
                    ),
                    severity=issue.get(
                        "severity",
                        "warning",
                    ),
                    is_resolved=False,
                )
            )

        try:
            db.session.commit()

        except Exception:
            db.session.rollback()

            current_app.logger.exception(
                "Failed to update staging row."
            )

            flash(
                (
                    "The routine row could not "
                    "be updated."
                ),
                "danger",
            )

            return render_template(
                "admin/staging_row_edit.html",
                routine_import=routine_import,
                row=staging_row,
                form=form,
            )

        if error_count:
            flash(
                (
                    "Row saved, but it still "
                    f"contains {error_count} "
                    "validation error(s)."
                ),
                "danger",
            )

        elif warning_count:
            flash(
                (
                    "Row saved with "
                    f"{warning_count} warning(s)."
                ),
                "warning",
            )

        else:
            flash(
                (
                    "Routine row updated "
                    "and validated."
                ),
                "success",
            )

        return redirect(
            url_for(
                "admin.review_routine",
                import_id=import_id,
            )
        )

    if request.method == "GET":
        form.day_raw.data = (
            staging_row.day_raw
        )

        form.start_time_raw.data = (
            staging_row.start_time_raw
        )

        form.end_time_raw.data = (
            staging_row.end_time_raw
        )

        form.student_department_raw.data = (
            staging_row
            .student_department_raw
        )

        form.batch_raw.data = (
            staging_row.batch_raw
        )

        form.section_raw.data = (
            staging_row.section_raw
        )

        form.course_raw.data = (
            staging_row.course_raw
        )

        form.faculty_raw.data = (
            staging_row.faculty_raw
        )

        form.room_raw.data = (
            staging_row.room_raw
        )

        form.class_type_raw.data = (
            staging_row.class_type_raw
            or "theory"
        )

    return render_template(
        "admin/staging_row_edit.html",
        routine_import=routine_import,
        row=staging_row,
        form=form,
    )
