from functools import wraps

from flask import Blueprint, abort, render_template
from flask_login import current_user, login_required

student_bp = Blueprint(
    "student",
    __name__,
    url_prefix="/student",
)


def student_required(view_function):
    @wraps(view_function)
    @login_required
    def wrapped_view(*args, **kwargs):
        if current_user.role != "student":
            abort(403)

        return view_function(*args, **kwargs)

    return wrapped_view


@student_bp.route("/dashboard")
@student_required
def dashboard():
    return render_template(
        "student/dashboard.html"
    )