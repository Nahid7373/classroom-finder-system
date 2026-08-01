from getpass import getpass

from app import create_app
from app.extensions import db
from app.models import User

app = create_app()


with app.app_context():
    full_name = input("Admin full name: ").strip()
    email = input("Admin email: ").strip().lower()
    password = getpass("Admin password: ")

    existing_user = User.query.filter_by(
        email=email
    ).first()

    if existing_user:
        print("An account with this email already exists.")

    elif len(password) < 6:
        print("Password must contain at least 6 characters.")

    else:
        admin = User(
            full_name=full_name,
            email=email,
            role="admin",
        )

        admin.set_password(password)

        db.session.add(admin)
        db.session.commit()

        print("Admin account created successfully.")