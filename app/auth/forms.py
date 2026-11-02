from flask_wtf import FlaskForm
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
    EqualTo,
    Length,
    Optional,
)


class LoginForm(FlaskForm):
    email = EmailField(
        "Email Address",
        validators=[
            DataRequired(),
            Email(),
        ],
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
            Length(min=6, max=128),
        ],
    )

    remember = BooleanField("Remember me")

    submit = SubmitField("Login")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField(
        "Current Password",
        validators=[
            DataRequired(),
            Length(min=6, max=128),
        ],
    )

    new_password = PasswordField(
        "New Password",
        validators=[
            DataRequired(),
            Length(min=8, max=128),
        ],
    )

    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(),
            EqualTo(
                "new_password",
                message="Passwords must match.",
            ),
        ],
    )

    submit = SubmitField("Change Password")


class RegistrationForm(FlaskForm):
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
        ],
    )

    role = SelectField(
        "Account Type",
        choices=[
            ("student", "Student"),
            ("teacher", "Teacher"),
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

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
            Length(min=8, max=128),
        ],
    )

    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo(
                "password",
                message="Passwords must match.",
            ),
        ],
    )

    submit = SubmitField("Create Account")


class AcademicProfileForm(FlaskForm):
    department_id = SelectField(
        "Department",
        coerce=int,
        validators=[Optional()],
    )

    batch = StringField(
        "Batch",
        validators=[
            DataRequired(),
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

    submit = SubmitField(
        "Save Academic Profile"
    )


class NotificationPreferencesForm(FlaskForm):
    lead_minutes = SelectField(
        "Remind me before class",
        choices=[
            (5, "5 minutes"),
            (10, "10 minutes"),
            (15, "15 minutes"),
            (30, "30 minutes"),
        ],
        coerce=int,
        validators=[DataRequired()],
    )

    submit = SubmitField("Save reminder timing")
