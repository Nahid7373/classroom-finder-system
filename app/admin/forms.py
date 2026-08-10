from flask_wtf import FlaskForm
from flask_wtf.file import (
    FileAllowed,
    FileField,
    FileRequired,
)
from wtforms import (
    BooleanField,
    EmailField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    Length,
    Optional,
)


class RoutineUploadForm(FlaskForm):
    department_id = SelectField(
        "Department",
        coerce=int,
        validators=[DataRequired()],
    )

    semester_id = SelectField(
        "Semester",
        coerce=int,
        validators=[DataRequired()],
    )

    routine_file = FileField(
        "Routine File",
        validators=[
            FileRequired(),
            FileAllowed(
                ["pdf", "xlsx"],
                "Only PDF and XLSX files are currently supported.",
            ),
        ],
    )

    submit = SubmitField("Upload Routine")


class StagingRowEditForm(FlaskForm):
    day_raw = SelectField(
        "Day",
        choices=[
            ("Sunday", "Sunday"),
            ("Monday", "Monday"),
            ("Tuesday", "Tuesday"),
            ("Wednesday", "Wednesday"),
            ("Thursday", "Thursday"),
            ("Friday", "Friday"),
            ("Saturday", "Saturday"),
        ],
        validators=[DataRequired()],
    )

    start_time_raw = StringField(
        "Start Time",
        validators=[DataRequired()],
    )

    end_time_raw = StringField(
        "End Time",
        validators=[DataRequired()],
    )

    student_department_raw = StringField(
        "Department",
        validators=[DataRequired()],
    )

    batch_raw = StringField(
        "Batch",
        validators=[DataRequired()],
    )

    section_raw = StringField(
        "Section",
        validators=[Optional()],
    )

    course_raw = StringField(
        "Course",
        validators=[DataRequired()],
    )

    faculty_raw = StringField(
        "Faculty",
        validators=[Optional()],
    )

    room_raw = StringField(
        "Room",
        validators=[Optional()],
    )

    class_type_raw = SelectField(
        "Class Type",
        choices=[
            ("theory", "Theory"),
            ("lab", "Lab"),
            ("workshop", "Workshop"),
            ("acm", "ACM"),
            ("other", "Other"),
        ],
        validators=[DataRequired()],
    )

    submit = SubmitField("Save Changes")


class ClassroomForm(FlaskForm):
    room_no = StringField(
        "Room Number",
        validators=[
            DataRequired(),
            Length(max=50),
        ],
    )

    room_type = SelectField(
        "Room Type",
        choices=[
            ("regular", "Regular Classroom"),
            ("lab", "Laboratory"),
        ],
        validators=[DataRequired()],
    )

    submit = SubmitField("Save Classroom")


class PublishRoutineForm(FlaskForm):
    submit = SubmitField("Publish Routine")


class DeleteClassroomForm(FlaskForm):
    submit = SubmitField("Delete Classroom")


class SyncClassroomsForm(FlaskForm):
    submit = SubmitField("Sync Published Rooms")

class FacultyForm(FlaskForm):
    department_id = SelectField(
        "Department",
        coerce=int,
        validators=[DataRequired()],
    )

    short_name = StringField(
        "Faculty Short Name",
        validators=[
            DataRequired(),
            Length(max=50),
        ],
    )

    full_name = StringField(
        "Faculty Full Name",
        validators=[
            Optional(),
            Length(max=150),
        ],
    )

    teacher_email = EmailField(
        "Teacher Email",
        validators=[
            Optional(),
            Email(),
            Length(max=150),
        ],
    )

    submit = SubmitField("Save Faculty")


class FacultyEmailLinkForm(FlaskForm):
    teacher_email = EmailField(
        "Teacher Email",
        validators=[
            Optional(),
            Email(),
            Length(max=150),
        ],
    )

    submit = SubmitField("Save Teacher Email")


class DeleteFacultyForm(FlaskForm):
    submit = SubmitField("Delete Faculty")


class SyncFacultyForm(FlaskForm):
    submit = SubmitField(
        "Sync Published Faculty"
    )



class UnpublishRoutineForm(FlaskForm):
    submit = SubmitField("Unpublish Routine")

class AdminUserForm(FlaskForm):
    full_name = StringField(
        "Full Name",
        validators=[
            DataRequired(),
            Length(min=3, max=120),
        ],
    )

    email = EmailField(
        "Email Address",
        validators=[
            DataRequired(),
            Email(),
            Length(max=150),
        ],
    )

    role = SelectField(
        "Role",
        choices=[
            ("admin", "Admin"),
            ("teacher", "Teacher"),
            ("student", "Student"),
        ],
        validators=[DataRequired()],
    )

    department_id = SelectField(
        "Department",
        coerce=int,
        validators=[Optional()],
    )

    batch = StringField(
        "Batch",
        validators=[
            Optional(),
            Length(max=50),
        ],
    )

    section = StringField(
        "Section",
        validators=[
            Optional(),
            Length(max=20),
        ],
    )

    is_enabled = BooleanField(
        "Account enabled",
        default=True,
    )

    password = PasswordField(
        "New Password",
        validators=[
            Optional(),
            Length(min=8, max=128),
        ],
    )

    submit = SubmitField("Save User")


class ToggleUserStatusForm(FlaskForm):
    submit = SubmitField("Change Status")

class DepartmentForm(FlaskForm):
    department_code = StringField(
        "Department Code",
        validators=[
            DataRequired(),
            Length(max=20),
        ],
    )

    department_name = StringField(
        "Department Name",
        validators=[
            DataRequired(),
            Length(max=150),
        ],
    )

    submit = SubmitField("Save Department")


class ToggleDepartmentStatusForm(FlaskForm):
    submit = SubmitField("Change Status")


class DeleteDepartmentForm(FlaskForm):
    submit = SubmitField("Delete Department")


class SemesterForm(FlaskForm):
    semester_name = StringField(
        "Semester Name",
        validators=[
            DataRequired(),
            Length(max=100),
        ],
    )

    make_active = BooleanField(
        "Set as active semester",
        default=False,
    )

    submit = SubmitField("Save Semester")


class SetActiveSemesterForm(FlaskForm):
    submit = SubmitField("Set Active")


class DeleteSemesterForm(FlaskForm):
    submit = SubmitField("Delete Semester")

