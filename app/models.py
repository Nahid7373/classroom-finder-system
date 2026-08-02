from datetime import datetime, timezone

from flask_login import UserMixin

from app.extensions import bcrypt, db, login_manager


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    full_name = db.Column(
        db.String(120),
        nullable=False,
    )

    email = db.Column(
        db.String(150),
        unique=True,
        nullable=False,
        index=True,
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False,
    )

    role = db.Column(
        db.Enum("admin", "teacher", "student"),
        nullable=False,
        default="student",
    )

    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id"),
        nullable=True,
    )

    batch = db.Column(
        db.String(50),
        nullable=True,
    )

    section = db.Column(
        db.String(20),
        nullable=True,
    )

    is_enabled = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def set_password(self, password: str) -> None:
        self.password_hash = bcrypt.generate_password_hash(
            password
        ).decode("utf-8")

    def check_password(self, password: str) -> bool:
        return bcrypt.check_password_hash(
            self.password_hash,
            password,
        )


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    department_code = db.Column(
        db.String(20),
        unique=True,
        nullable=False,
    )

    department_name = db.Column(
        db.String(150),
        nullable=False,
    )


class Semester(db.Model):
    __tablename__ = "semesters"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    semester_name = db.Column(
        db.String(100),
        unique=True,
        nullable=False,
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class Faculty(db.Model):
    __tablename__ = "faculty"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id"),
        nullable=True,
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        unique=True,
        nullable=True,
    )

    short_name = db.Column(
        db.String(50),
        nullable=False,
    )

    full_name = db.Column(
        db.String(150),
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.UniqueConstraint(
            "department_id",
            "short_name",
            name="uq_faculty_department_short_name",
        ),
    )


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id"),
        nullable=True,
    )

    course_code = db.Column(
        db.String(80),
        nullable=False,
    )

    course_title = db.Column(
        db.String(200),
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.UniqueConstraint(
            "department_id",
            "course_code",
            name="uq_course_department_code",
        ),
    )


class Classroom(db.Model):
    __tablename__ = "classrooms"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    room_no = db.Column(
        db.String(50),
        unique=True,
        nullable=False,
    )

    room_type = db.Column(
        db.Enum("regular", "lab"),
        nullable=False,
    )