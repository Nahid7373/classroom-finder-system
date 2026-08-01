from flask import Flask

from config import Config
from app.extensions import bcrypt, db, login_manager


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)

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

    from app import models

    with app.app_context():
        db.create_all()

    return app