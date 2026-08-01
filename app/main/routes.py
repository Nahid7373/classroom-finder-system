from flask import Blueprint

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def home():
    return """
    <h1>Classroom Finder System</h1>
    <p>Phase 1 setup is working successfully.</p>
    """
from flask import Blueprint, render_template

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def home():
    return render_template("main/home.html")