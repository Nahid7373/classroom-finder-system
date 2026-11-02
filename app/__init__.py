import click
from flask import Flask, render_template

from config import Config
from app.extensions import (
    bcrypt,
    db,
    login_manager,
    migrate,
)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)

    from app.admin import admin_bp
    from app.auth.routes import auth_bp
    from app.main import main_bp
    from app.student import student_bp
    from app.teacher import teacher_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(teacher_bp)

    @app.cli.command("dispatch-class-reminders")
    def dispatch_class_reminders():
        from app.notifications.service import (
            dispatch_due_reminders,
        )

        counts = dispatch_due_reminders()
        click.echo(
            "Class reminder dispatch: "
            f"{counts['delivered']} delivered, "
            f"{counts['failed']} failed, "
            f"{counts['expired']} expired, "
            f"{counts['skipped']} skipped."
        )
        if counts["failed"]:
            raise click.ClickException(
                f"{counts['failed']} reminder deliveries failed and may retry."
            )

    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template(
            "errors/403.html"
        ), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template(
            "errors/404.html"
        ), 404

    @app.errorhandler(500)
    def internal_server_error(error):
        db.session.rollback()

        app.logger.exception(
            "Unhandled application error.",
            exc_info=error,
        )

        return render_template(
            "errors/500.html"
        ), 500

    # Import models so Flask-Migrate can detect them.
    from app import models  # noqa: F401

    return app
