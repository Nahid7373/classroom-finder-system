from datetime import datetime, timezone

from app.extensions import db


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

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=db.true(),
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

    pending_teacher_email = db.Column(
        db.String(150),
        unique=True,
        nullable=True,
        index=True,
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
        db.Enum(
            "regular",
            "lab",
            name="classroom_type",
        ),
        nullable=False,
    )