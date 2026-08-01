from functools import wraps

from flask import Blueprint, abort, render_template
from flask_login import current_user, login_required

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


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    return render_template(
        "dashboard/dashboard.html"
    )