from flask import Flask

from config import Config
from app.extensions import (
    bcrypt,
    db,
    login_manager,
)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)

    from app.main import main_bp
    from app.auth.routes import auth_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)

    # Import models before creating database tables.
    from app import models

    with app.app_context():
        db.create_all()

    return app