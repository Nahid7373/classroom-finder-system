from datetime import datetime, timezone

from app.extensions import db


class RoutineImport(db.Model):
    __tablename__ = "routine_imports"

    id = db.Column(db.Integer, primary_key=True)

    department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id"),
        nullable=False,
    )

    semester_id = db.Column(
        db.Integer,
        db.ForeignKey("semesters.id"),
        nullable=False,
    )

    uploaded_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
    )

    file_name = db.Column(
        db.String(255),
        nullable=False,
    )

    file_type = db.Column(
        db.Enum(
            "pdf",
            "xlsx",
            "xls",
            "csv",
            "image",
            name="routine_file_type",
        ),
        nullable=False,
    )

    parser_name = db.Column(
        db.String(100),
        nullable=True,
    )

    status = db.Column(
        db.Enum(
            "uploaded",
            "processing",
            "review",
            "published",
            "failed",
            "cancelled",
            name="routine_import_status",
        ),
        nullable=False,
        default="uploaded",
    )

    uploaded_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    published_at = db.Column(
        db.DateTime,
        nullable=True,
    )


class StagingRow(db.Model):
    __tablename__ = "staging_rows"

    id = db.Column(db.Integer, primary_key=True)

    routine_import_id = db.Column(
        db.Integer,
        db.ForeignKey("routine_imports.id"),
        nullable=False,
    )

    source_department_raw = db.Column(
        db.String(150),
        nullable=True,
    )

    student_department_raw = db.Column(
        db.String(150),
        nullable=True,
    )

    batch_raw = db.Column(
        db.String(100),
        nullable=True,
    )

    section_raw = db.Column(
        db.String(100),
        nullable=True,
    )

    course_raw = db.Column(
        db.String(200),
        nullable=True,
    )

    faculty_raw = db.Column(
        db.String(100),
        nullable=True,
    )

    room_raw = db.Column(
        db.String(100),
        nullable=True,
    )

    day_raw = db.Column(
        db.String(30),
        nullable=True,
    )

    start_time_raw = db.Column(
        db.String(50),
        nullable=True,
    )

    end_time_raw = db.Column(
        db.String(50),
        nullable=True,
    )

    class_type_raw = db.Column(
        db.String(50),
        nullable=True,
    )

    confidence_score = db.Column(
        db.Numeric(5, 4),
        nullable=True,
    )

    status = db.Column(
        db.Enum(
            "valid",
            "warning",
            "invalid",
            name="staging_row_status",
        ),
        nullable=False,
        default="warning",
    )

    source_location = db.Column(
        db.String(100),
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class ValidationIssue(db.Model):
    __tablename__ = "validation_issues"

    id = db.Column(db.Integer, primary_key=True)

    staging_row_id = db.Column(
        db.Integer,
        db.ForeignKey("staging_rows.id"),
        nullable=False,
    )

    issue_type = db.Column(
        db.String(100),
        nullable=False,
    )

    field_name = db.Column(
        db.String(100),
        nullable=True,
    )

    message = db.Column(
        db.String(500),
        nullable=False,
    )

    severity = db.Column(
        db.Enum(
            "warning",
            "error",
            name="validation_issue_severity",
        ),
        nullable=False,
    )

    is_resolved = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    resolved_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True,
    )

    resolved_at = db.Column(
        db.DateTime,
        nullable=True,
    )


class ClassEvent(db.Model):
    __tablename__ = "class_events"

    id = db.Column(db.Integer, primary_key=True)

    routine_import_id = db.Column(
        db.Integer,
        db.ForeignKey("routine_imports.id"),
        nullable=False,
    )

    semester_id = db.Column(
        db.Integer,
        db.ForeignKey("semesters.id"),
        nullable=False,
    )

    source_department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id"),
        nullable=False,
    )

    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id"),
        nullable=True,
    )

    faculty_id = db.Column(
        db.Integer,
        db.ForeignKey("faculty.id"),
        nullable=True,
    )

    classroom_id = db.Column(
        db.Integer,
        db.ForeignKey("classrooms.id"),
        nullable=True,
    )

    day_of_week = db.Column(
        db.Enum(
            "Sunday",
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            name="class_day",
        ),
        nullable=False,
    )

    start_time = db.Column(
        db.Time,
        nullable=False,
    )

    end_time = db.Column(
        db.Time,
        nullable=False,
    )

    class_type = db.Column(
        db.Enum(
            "theory",
            "lab",
            "workshop",
            "acm",
            "other",
            name="class_event_type",
        ),
        nullable=False,
        default="theory",
    )

    course_raw = db.Column(
        db.String(200),
        nullable=True,
    )

    faculty_raw = db.Column(
        db.String(100),
        nullable=True,
    )

    room_raw = db.Column(
        db.String(100),
        nullable=True,
    )

    source_location = db.Column(
        db.String(100),
        nullable=True,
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

    __table_args__ = (
        db.CheckConstraint(
            "end_time > start_time",
            name="ck_class_event_valid_time",
        ),
        db.Index(
            "idx_class_event_schedule",
            "semester_id",
            "day_of_week",
            "start_time",
            "end_time",
        ),
    )


class ClassEventAudience(db.Model):
    __tablename__ = "class_event_audiences"

    id = db.Column(db.Integer, primary_key=True)

    class_event_id = db.Column(
        db.Integer,
        db.ForeignKey("class_events.id"),
        nullable=False,
    )

    student_department_id = db.Column(
        db.Integer,
        db.ForeignKey("departments.id"),
        nullable=False,
    )

    batch = db.Column(
        db.String(50),
        nullable=False,
    )

    section = db.Column(
        db.String(20),
        nullable=False,
        default="",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "class_event_id",
            "student_department_id",
            "batch",
            "section",
            name="uq_class_event_audience",
        ),
        db.Index(
            "idx_audience_search",
            "student_department_id",
            "batch",
            "section",
        ),
    )