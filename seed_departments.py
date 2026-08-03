from app import create_app
from app.extensions import db
from app.models import Department


DEPARTMENTS = [
    ("CSE", "Computer Science and Engineering"),
    ("SWE", "Software Engineering"),
    ("EEE", "Electrical and Electronic Engineering"),
    ("ENG", "English"),
    ("LAW", "Law and Justice"),
    ("DSC", "Data Science"),
    ("ECO", "Economics"),
    ("BBA", "Business Administration"),
]


def main():
    app = create_app()

    with app.app_context():
        for code, name in DEPARTMENTS:
            department = Department.query.filter_by(
                department_code=code
            ).first()

            if department:
                department.department_name = name
                print("Already exists:", code)
            else:
                db.session.add(
                    Department(
                        department_code=code,
                        department_name=name,
                    )
                )
                print("Added:", code)

        db.session.commit()

        print("\nSaved departments:\n")

        departments = Department.query.order_by(
            Department.department_code
        ).all()

        for department in departments:
            print(
                department.department_code,
                "-",
                department.department_name,
            )


if __name__ == "__main__":
    main()
    