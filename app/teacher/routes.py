from functools import wraps

from flask import Blueprint, abort, render_template
from flask_login import current_user, login_required

teacher_bp = Blueprint(
    "teacher",
    __name__,
    url_prefix="/teacher",
)


def teacher_required(view_function):
    @wraps(view_function)
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "teacher":
            abort(403)

        return view_function(*args, **kwargs)

    return wrapped_view


@teacher_bp.route("/dashboard")
@teacher_required
def dashboard():
    return render_template(
        "teacher/dashboard.html"
    )