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

from app.auth.forms import LoginForm
from app.models import User
from app.auth.forms import (
    ChangePasswordForm,
    LoginForm,
)

auth_bp = Blueprint(
    "auth",
    __name__,
)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()

        user = User.query.filter_by(email=email).first()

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

        return redirect(url_for("main.dashboard"))

    return render_template(
        "auth/login.html",
        form=form,
    )


@auth_bp.route("/logout")
def logout():
    logout_user()

    flash(
        "You have been logged out.",
        "info",
    )

    return redirect(url_for("auth.login"))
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

        from app.extensions import db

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