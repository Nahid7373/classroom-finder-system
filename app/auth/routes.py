from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    current_user,
    login_required,
    login_user,
    logout_user,
)

from app.auth.forms import (
    AcademicProfileForm,
    ChangePasswordForm,
    LoginForm,
    RegistrationForm,
)
from app.extensions import db
from app.models import Department, Faculty, User


auth_bp = Blueprint(
    "auth",
    __name__,
)


def redirect_by_role():
    if current_user.role == "admin":
        return redirect(
            url_for("admin.dashboard")
        )

    if current_user.role == "teacher":
        return redirect(
            url_for("teacher.dashboard")
        )

    return redirect(
        url_for("student.dashboard")
    )


def configure_department_choices(
    form,
    include_department_id=None,
):
    departments = (
        Department.query
        .filter_by(is_active=True)
        .order_by(
            Department.department_name
        )
        .all()
    )

    if include_department_id:
        current_department = db.session.get(
            Department,
            include_department_id,
        )

        if (
            current_department is not None
            and all(
                department.id
                != current_department.id
                for department in departments
            )
        ):
            departments.append(
                current_department
            )

    form.department_id.choices = [
        (0, "Select department")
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

    return departments


@auth_bp.route(
    "/register",
    methods=["GET", "POST"],
)
def register():
    if current_user.is_authenticated:
        return redirect_by_role()

    form = RegistrationForm()

    configure_department_choices(form)

    if form.validate_on_submit():
        email = form.email.data.strip().lower()

        existing_user = User.query.filter_by(
            email=email
        ).first()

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

        if existing_user:
            flash(
                "An account already exists "
                "with this email.",
                "danger",
            )

            return render_template(
                "auth/register.html",
                form=form,
            )

        is_student = (
            form.role.data == "student"
        )

        is_teacher = (
            form.role.data == "teacher"
        )

        if (
            reserved_faculty is not None
            and not is_teacher
        ):
            flash(
                "This email has been reserved by "
                "an administrator for a teacher "
                "account. Please register as Teacher.",
                "danger",
            )

            return render_template(
                "auth/register.html",
                form=form,
            )

        if (
            is_student
            and not form.department_id.data
        ):
            flash(
                "Students must select a department.",
                "danger",
            )

            return render_template(
                "auth/register.html",
                form=form,
            )

        student_batch = str(
            form.batch.data or ""
        ).strip()

        if is_student and not student_batch:
            flash(
                "Students must enter their batch.",
                "danger",
            )

            return render_template(
                "auth/register.html",
                form=form,
            )

        user = User(
            full_name=(
                form.full_name.data.strip()
            ),
            email=email,
            role=form.role.data,
            department_id=(
                form.department_id.data
                if is_student
                else None
            ),
            batch=(
                student_batch
                if is_student
                else None
            ),
            section=(
                str(
                    form.section.data or ""
                ).strip()
                if is_student
                else None
            ),
        )

        user.set_password(
            form.password.data
        )

        try:
            db.session.add(user)
            db.session.flush()

            automatically_linked = False

            if (
                is_teacher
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

                automatically_linked = True

            db.session.commit()

        except Exception:
            db.session.rollback()
            raise

        if automatically_linked:
            flash(
                "Your teacher account was created "
                "and automatically linked to your "
                "faculty routine. Please log in.",
                "success",
            )

        else:
            flash(
                "Your account was created "
                "successfully. Please log in.",
                "success",
            )

        return redirect(
            url_for("auth.login")
        )

    return render_template(
        "auth/register.html",
        form=form,
    )


@auth_bp.route(
    "/login",
    methods=["GET", "POST"],
)
def login():
    if current_user.is_authenticated:
        return redirect_by_role()

    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()

        user = User.query.filter_by(
            email=email
        ).first()

        if (
            user is None
            or not user.check_password(
                form.password.data
            )
        ):
            flash(
                "Invalid email address "
                "or password.",
                "danger",
            )

            return render_template(
                "auth/login.html",
                form=form,
            )

        if not user.is_enabled:
            flash(
                "Your account has been disabled.",
                "danger",
            )

            return render_template(
                "auth/login.html",
                form=form,
            )

        login_user(
            user,
            remember=form.remember.data,
        )

        flash(
            f"Welcome back, {user.full_name}.",
            "success",
        )

        next_page = request.args.get("next")

        if (
            next_page
            and next_page.startswith("/")
        ):
            return redirect(next_page)

        if user.role == "admin":
            return redirect(
                url_for("admin.dashboard")
            )

        if user.role == "teacher":
            return redirect(
                url_for("teacher.dashboard")
            )

        return redirect(
            url_for("student.dashboard")
        )

    return render_template(
        "auth/login.html",
        form=form,
    )


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()

    flash(
        "You have been logged out.",
        "info",
    )

    return redirect(
        url_for("auth.login")
    )


@auth_bp.route(
    "/profile",
    methods=["GET", "POST"],
)
@login_required
def profile():
    academic_form = None
    department = None

    if current_user.department_id:
        department = db.session.get(
            Department,
            current_user.department_id,
        )

    if current_user.role == "student":
        academic_form = AcademicProfileForm()

        configure_department_choices(
            academic_form,
            include_department_id=(
                current_user.department_id
            ),
        )

        if academic_form.validate_on_submit():
            if not academic_form.department_id.data:
                flash(
                    "Please select your department.",
                    "danger",
                )

                return render_template(
                    "auth/profile.html",
                    academic_form=academic_form,
                    department=department,
                )

            batch = str(
                academic_form.batch.data or ""
            ).strip()

            if not batch:
                flash(
                    "Please enter your batch.",
                    "danger",
                )

                return render_template(
                    "auth/profile.html",
                    academic_form=academic_form,
                    department=department,
                )

            current_user.department_id = (
                academic_form
                .department_id
                .data
            )

            current_user.batch = batch

            current_user.section = str(
                academic_form.section.data
                or ""
            ).strip()

            db.session.commit()

            flash(
                "Your academic profile "
                "was updated successfully.",
                "success",
            )

            return redirect(
                url_for("auth.profile")
            )

        if request.method == "GET":
            academic_form.department_id.data = (
                current_user.department_id
                or 0
            )

            academic_form.batch.data = (
                current_user.batch or ""
            )

            academic_form.section.data = (
                current_user.section or ""
            )

    return render_template(
        "auth/profile.html",
        academic_form=academic_form,
        department=department,
    )


@auth_bp.route(
    "/change-password",
    methods=["GET", "POST"],
)
@login_required
def change_password():
    form = ChangePasswordForm()

    if form.validate_on_submit():
        if not current_user.check_password(
            form.current_password.data
        ):
            flash(
                "Your current password "
                "is incorrect.",
                "danger",
            )

            return render_template(
                "auth/change_password.html",
                form=form,
            )

        current_user.set_password(
            form.new_password.data
        )

        db.session.commit()

        flash(
            "Your password was changed "
            "successfully.",
            "success",
        )

        return redirect(
            url_for("auth.profile")
        )

    return render_template(
        "auth/change_password.html",
        form=form,
    )
