from __future__ import annotations

from decimal import Decimal

from app.extensions import db
from app.models.routine import (
    RoutineImport,
    StagingRow,
    ValidationIssue,
)


class StagingService:
    @staticmethod
    def detect_class_type(course: str | None) -> str:
        value = (course or "").lower()

        if "lab" in value:
            return "lab"

        if "workshop" in value:
            return "workshop"

        if "acm" in value:
            return "acm"

        return "theory"

    @staticmethod
    def build_source_location(event: dict) -> str:
        page = event.get("source_page")
        row = event.get("source_row")

        parts = []

        if page is not None:
            parts.append(f"page:{page}")

        if row is not None:
            parts.append(f"row:{row}")

        return ", ".join(parts)

    @staticmethod
    def group_issues_by_event(
        issues: list[dict],
    ) -> dict[int, list[dict]]:
        grouped: dict[int, list[dict]] = {}

        for issue in issues:
            event_index = issue.get("event_index")

            if event_index is None:
                continue

            grouped.setdefault(
                int(event_index),
                [],
            ).append(issue)

        return grouped

    @staticmethod
    def determine_status(
        event_issues: list[dict],
    ) -> str:
        severities = {
            issue.get("severity")
            for issue in event_issues
        }

        if "error" in severities:
            return "invalid"

        if "warning" in severities:
            return "warning"

        return "valid"

    @staticmethod
    def confidence_for_status(
        status: str,
    ) -> Decimal:
        if status == "valid":
            return Decimal("1.0000")

        if status == "warning":
            return Decimal("0.7500")

        return Decimal("0.0000")

    @classmethod
    def clear_existing_rows(
        cls,
        routine_import_id: int,
    ) -> None:
        staging_rows = StagingRow.query.filter_by(
            routine_import_id=routine_import_id
        ).all()

        staging_ids = [
            row.id
            for row in staging_rows
        ]

        if staging_ids:
            ValidationIssue.query.filter(
                ValidationIssue.staging_row_id.in_(
                    staging_ids
                )
            ).delete(
                synchronize_session=False
            )

            StagingRow.query.filter(
                StagingRow.id.in_(staging_ids)
            ).delete(
                synchronize_session=False
            )

        db.session.flush()

    @classmethod
    def save(
        cls,
        routine_import_id: int,
        events: list[dict],
        issues: list[dict],
        parser_name: str = "CSEParser",
    ) -> dict:
        routine_import = db.session.get(
            RoutineImport,
            routine_import_id,
        )

        if routine_import is None:
            raise ValueError(
                "Routine import was not found."
            )

        issue_map = cls.group_issues_by_event(
            issues
        )

        created_rows = 0
        created_issues = 0

        try:
            routine_import.status = "processing"
            routine_import.parser_name = parser_name

            cls.clear_existing_rows(
                routine_import_id
            )

            for event_index, event in enumerate(
                events,
                start=1,
            ):
                event_issues = issue_map.get(
                    event_index,
                    [],
                )

                row_status = cls.determine_status(
                    event_issues
                )

                audiences = event.get(
                    "audiences",
                    [],
                )

                if not audiences:
                    audiences = [
                        {
                            "department": None,
                            "batch": None,
                            "section": "",
                        }
                    ]

                for audience in audiences:
                    staging_row = StagingRow(
                        routine_import_id=(
                            routine_import_id
                        ),
                        source_department_raw=(
                            event.get(
                                "source_department"
                            )
                        ),
                        student_department_raw=(
                            audience.get(
                                "department"
                            )
                        ),
                        batch_raw=audience.get(
                            "batch"
                        ),
                        section_raw=audience.get(
                            "section",
                            "",
                        ),
                        course_raw=event.get(
                            "course"
                        ),
                        faculty_raw=event.get(
                            "faculty"
                        ),
                        room_raw=event.get(
                            "room"
                        ),
                        day_raw=event.get(
                            "day"
                        ),
                        start_time_raw=event.get(
                            "start_time"
                        ),
                        end_time_raw=event.get(
                            "end_time"
                        ),
                        class_type_raw=(
                            cls.detect_class_type(
                                event.get("course")
                            )
                        ),
                        confidence_score=(
                            cls.confidence_for_status(
                                row_status
                            )
                        ),
                        status=row_status,
                        source_location=(
                            cls.build_source_location(
                                event
                            )
                        ),
                    )

                    db.session.add(staging_row)
                    db.session.flush()

                    created_rows += 1

                    for issue in event_issues:
                        validation_issue = (
                            ValidationIssue(
                                staging_row_id=(
                                    staging_row.id
                                ),
                                issue_type=(
                                    issue.get(
                                        "field",
                                        "validation",
                                    )
                                ),
                                field_name=(
                                    issue.get("field")
                                ),
                                message=(
                                    issue.get(
                                        "message",
                                        "Validation issue",
                                    )
                                ),
                                severity=(
                                    issue.get(
                                        "severity",
                                        "warning",
                                    )
                                ),
                            )
                        )

                        db.session.add(
                            validation_issue
                        )

                        created_issues += 1

            routine_import.status = "review"

            db.session.commit()

        except Exception:
            db.session.rollback()
            raise

        return {
            "routine_import_id": (
                routine_import_id
            ),
            "staging_rows_created": (
                created_rows
            ),
            "validation_issues_created": (
                created_issues
            ),
            "status": "review",
        }