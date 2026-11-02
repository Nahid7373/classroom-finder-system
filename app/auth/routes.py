from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_wtf.csrf import validate_csrf
from sqlalchemy.exc import IntegrityError
from urllib.parse import urlsplit
from wtforms.validators import ValidationError

from app.auth.forms import (
    AcademicProfileForm,
    ChangePasswordForm,
    LoginForm,
    NotificationPreferencesForm,
    RegistrationForm,
)
from app.extensions import db
from app.extensions import limiter
from app.models import (
    Department,
    Faculty,
    NotificationPreference,
    PushSubscription,
    ReminderDelivery,
    User,
)
from app.notifications.service import (
    MAX_SUBSCRIPTIONS_PER_USER,
    LEAD_MINUTES,
    is_push_configured,
    parse_push_subscription,
)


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


def _is_safe_local_redirect(target: str | None) -> bool:
    if not target or "\\" in target or any(
        ord(character) < 32 for character in target
    ):
        return False

    parsed = urlsplit(target)
    return bool(
        parsed.path.startswith("/")
        and not parsed.path.startswith("//")
        and not parsed.scheme
        and not parsed.netloc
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
@limiter.limit("5 per hour", methods=["POST"])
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
        except IntegrityError:
            db.session.rollback()
            flash(
                "An account already exists with this email.",
                "danger",
            )
            return render_template(
                "auth/register.html",
                form=form,
            ), 409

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
@limiter.limit(
    "10 per minute; 100 per hour",
    methods=["POST"],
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

        session.clear()
        session.permanent = True
        login_user(
            user,
            remember=form.remember.data,
        )

        flash(
            f"Welcome back, {user.full_name}.",
            "success",
        )

        next_page = request.args.get("next")

        if _is_safe_local_redirect(next_page):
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


@auth_bp.route(
    "/logout",
    methods=["POST"],
)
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


def _require_routine_reminder_role():
    if (
        not current_user.is_enabled
        or current_user.role not in ("student", "teacher")
    ):
        abort(403)


def _validate_push_csrf():
    try:
        validate_csrf(
            request.headers.get("X-CSRFToken")
        )
    except ValidationError:
        return jsonify(
            error="Your session token expired. Refresh the page and try again."
        ), 400
    return None


def _push_is_configured():
    return is_push_configured()


@auth_bp.route(
    "/notifications",
    methods=["GET", "POST"],
)
@login_required
def notifications():
    _require_routine_reminder_role()
    form = NotificationPreferencesForm()
    preference = db.session.get(
        NotificationPreference,
        current_user.id,
    )

    if form.validate_on_submit():
        if preference is None:
            preference = NotificationPreference(
                user_id=current_user.id,
            )
            db.session.add(preference)

        form.lead_minutes.choices = [
            (minutes, f"{minutes} minutes")
            for minutes in LEAD_MINUTES
        ]
        preference.lead_minutes = form.lead_minutes.data
        db.session.commit()
        flash(
            "Your reminder timing was saved.",
            "success",
        )
        return redirect(url_for("auth.notifications"))

    form.lead_minutes.choices = [
        (minutes, f"{minutes} minutes")
        for minutes in LEAD_MINUTES
    ]
    if request.method == "GET":
        form.lead_minutes.data = (
            preference.lead_minutes
            if preference is not None
            else 15
        )

    subscription_count = PushSubscription.query.filter_by(
        user_id=current_user.id
    ).count()

    return render_template(
        "auth/notifications.html",
        form=form,
        push_configured=_push_is_configured(),
        reminders_enabled=bool(
            preference is not None
            and preference.enabled
            and subscription_count
        ),
        subscription_count=subscription_count,
    )


@auth_bp.route(
    "/notifications/subscriptions",
    methods=["POST"],
)
@login_required
def save_notification_subscription():
    _require_routine_reminder_role()
    csrf_error = _validate_push_csrf()
    if csrf_error is not None:
        return csrf_error

    if not _push_is_configured():
        return jsonify(
            error="Browser reminders are not configured on this server."
        ), 503

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(
            error="A browser subscription is required."
        ), 400

    try:
        subscription_data = parse_push_subscription(
            payload.get("subscription")
        )
    except ValueError as error:
        return jsonify(error=str(error)), 400

    lead_minutes = payload.get("lead_minutes")
    if (
        type(lead_minutes) is not int
        or lead_minutes not in LEAD_MINUTES
    ):
        return jsonify(
            error="Choose a valid reminder time."
        ), 400

    subscription = PushSubscription.query.filter_by(
        endpoint_hash=subscription_data["endpoint_hash"]
    ).first()
    if (
        subscription is not None
        and subscription.user_id != current_user.id
    ):
        return jsonify(
            error="This browser is already linked to another account."
        ), 409

    if subscription is None:
        subscription_count = PushSubscription.query.filter_by(
            user_id=current_user.id
        ).count()
        if subscription_count >= MAX_SUBSCRIPTIONS_PER_USER:
            return jsonify(
                error="Remove a browser before adding another one."
            ), 409
        subscription = PushSubscription(
            user_id=current_user.id,
            endpoint=subscription_data["endpoint"],
            endpoint_hash=subscription_data["endpoint_hash"],
            p256dh=subscription_data["p256dh"],
            auth=subscription_data["auth"],
        )
        db.session.add(subscription)
    else:
        subscription.endpoint = subscription_data["endpoint"]
        subscription.p256dh = subscription_data["p256dh"]
        subscription.auth = subscription_data["auth"]

    preference = db.session.get(
        NotificationPreference,
        current_user.id,
    )
    if preference is None:
        preference = NotificationPreference(
            user_id=current_user.id,
            enabled=True,
            lead_minutes=lead_minutes,
        )
        db.session.add(preference)
    else:
        preference.enabled = True
        preference.lead_minutes = lead_minutes

    db.session.commit()

    return jsonify(
        message="Class reminders are enabled on this browser."
    ), 200


@auth_bp.route(
    "/notifications/disable",
    methods=["POST"],
)
@login_required
def disable_notification_reminders():
    _require_routine_reminder_role()
    csrf_error = _validate_push_csrf()
    if csrf_error is not None:
        return csrf_error

    subscription_ids = [
        row[0]
        for row in db.session.query(PushSubscription.id)
        .filter_by(user_id=current_user.id)
        .all()
    ]
    if subscription_ids:
        ReminderDelivery.query.filter(
            ReminderDelivery.push_subscription_id.in_(
                subscription_ids
            )
        ).delete(synchronize_session=False)
        PushSubscription.query.filter(
            PushSubscription.id.in_(subscription_ids)
        ).delete(synchronize_session=False)

    preference = db.session.get(
        NotificationPreference,
        current_user.id,
    )
    if preference is not None:
        preference.enabled = False

    db.session.commit()
    return jsonify(
        message="Class reminders are disabled on your browsers."
    ), 200


@auth_bp.route(
    "/change-password",
    methods=["GET", "POST"],
)
@login_required
@limiter.limit("5 per hour", methods=["POST"])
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
