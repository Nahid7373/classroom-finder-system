import click
from secrets import token_urlsafe
from flask import Flask, g, render_template

from config import Config
from app.extensions import (
    bcrypt,
    csrf,
    db,
    limiter,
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

    if app.config.get("APP_ENV") == "production":
        app.config["DEBUG"] = False
        app.debug = False

    @app.before_request
    def create_csp_nonce():
        g.csp_nonce = token_urlsafe(18)

    csrf.init_app(app)
    limiter.init_app(app)

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault(
            "X-Content-Type-Options",
            "nosniff",
        )
        response.headers.setdefault(
            "X-Frame-Options",
            "DENY",
        )
        response.headers.setdefault(
            "Referrer-Policy",
            "strict-origin-when-cross-origin",
        )
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "; ".join(
                (
                    "default-src 'self'",
                    "base-uri 'self'",
                    "object-src 'none'",
                    "frame-ancestors 'none'",
                    "form-action 'self'",
                    "img-src 'self' data:",
                    "font-src 'self' data:",
                    "style-src 'self' 'unsafe-inline'",
                    f"script-src 'self' 'nonce-{g.csp_nonce}'",
                    "connect-src 'self'",
                    "worker-src 'self'",
                )
            ),
        )
        if (
            app.config.get("APP_ENV") == "production"
            and app.config.get("ENABLE_HSTS")
        ):
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response

    @app.context_processor
    def provide_security_template_values():
        return {"csp_nonce": g.csp_nonce}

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

    @app.errorhandler(429)
    def rate_limit_error(error):
        return render_template(
            "errors/error.html",
            error_title="Please slow down",
            error_code=429,
            error_heading="Too many attempts",
            error_message=(
                "Please wait a little while before trying again."
            ),
            error_icon="hourglass-split",
            error_icon_class="bg-warning-subtle text-warning-emphasis",
            error_text_class="text-warning-emphasis",
            error_secondary_endpoint=None,
            error_secondary_label=None,
            error_retry=False,
        ), 429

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
