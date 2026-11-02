"""Reconcile the existing classroom database migration marker.

Revision ID: d8b6c4a1e209
Revises: 8783852b51ac
Create Date: 2026-11-02

The local database was already stamped with this revision, but its original
migration file is not present in the repository. Its existing core tables
match the schema produced by 8783852b51ac, so this bridge preserves the
database marker and verifies that expected schema before later migrations.
"""

from alembic import op
import sqlalchemy as sa


revision = "d8b6c4a1e209"
down_revision = "8783852b51ac"
branch_labels = None
depends_on = None


EXPECTED_COLUMNS = {
    "users": {
        "id",
        "department_id",
        "batch",
        "section",
    },
    "departments": {
        "id",
        "is_active",
    },
    "faculty": {
        "id",
        "user_id",
        "pending_teacher_email",
    },
    "class_events": {
        "id",
        "routine_import_id",
        "semester_id",
        "day_of_week",
        "start_time",
        "end_time",
    },
}


def upgrade():
    inspector = sa.inspect(op.get_bind())
    for table_name, expected_columns in EXPECTED_COLUMNS.items():
        if not inspector.has_table(table_name):
            raise RuntimeError(
                f"Cannot reconcile migration history: "
                f"required table '{table_name}' is missing."
            )

        actual_columns = {
            column["name"]
            for column in inspector.get_columns(table_name)
        }
        missing_columns = expected_columns - actual_columns
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise RuntimeError(
                f"Cannot reconcile migration history: "
                f"'{table_name}' is missing expected columns: {missing}."
            )


def downgrade():
    pass
