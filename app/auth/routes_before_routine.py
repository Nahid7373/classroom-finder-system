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
    ChangePasswordForm,
    LoginForm,
    RegistrationForm,
)
from app.extensions import db
from app.models import User


auth_bp = Blueprint(
    "auth",
    __name__,
)


def redirect_by_role():
    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))

    if current_user.role == "teacher":
        return redirect(url_for("teacher.dashboard"))

    return redirect(url_for("student.dashboard"))


@auth_bp.route(
    "/register",
    methods=["GET", "POST"],
)
def register():
    if current_user.is_authenticated:
        return redirect_by_role()

    form = RegistrationForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()

        existing_user = User.query.filter_by(
            email=email
        ).first()

        if existing_user:
            flash(
                "An account already exists with this email.",
                "danger",
            )

            return render_template(
                "auth/register.html",
                form=form,
            )

        user = User(
            full_name=form.full_name.data.strip(),
            email=email,
            role=form.role.data,
        )

        user.set_password(
            form.password.data
        )

        db.session.add(user)
        db.session.commit()

        flash(
            "Your account was created successfully. Please log in.",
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

        if user is None or not user.check_password(
            form.password.data
        ):
            flash(
                "Invalid email address or password.",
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

        if next_page and next_page.startswith("/"):
            return redirect(next_page)

        if user.role == "admin":
            return redirect(url_for("admin.dashboard"))

        if user.role == "teacher":
            return redirect(url_for("teacher.dashboard"))

        return redirect(url_for("student.dashboard"))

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


@auth_bp.route("/profile")
@login_required
def profile():
    return render_template(
        "auth/profile.html"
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
                "Your current password is incorrect.",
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
            "Your password was changed successfully.",
            "success",
        )

        return redirect(
            url_for("auth.profile")
        )

    return render_template(
        "auth/change_password.html",
        form=form,
    )