from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    EmailField,
    PasswordField,
    StringField,
    SelectField,
    SubmitField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    Length,
    EqualTo,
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
from wtforms.validators import EqualTo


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
    from wtforms import SelectField
from wtforms.validators import EqualTo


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