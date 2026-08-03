from pathlib import Path

from app import create_app
from app.parsers.departments.cse_parser import (
    CSEParser,
)
from app.parsers.staging_service import (
    StagingService,
)
from app.parsers.validator import EventValidator


PDF_FILE = Path(
    "uploads/routines/"
    "431357fd897144b2aee29cae9d897dc2_"
    "V2.0_Class_Routine_CSEDAY_"
    "Spring2026_EF-27-01-26.pdf"
)

ROUTINE_IMPORT_ID = 1


def main() -> None:
    app = create_app()

    with app.app_context():
        events = CSEParser.parse_file(
            PDF_FILE
        )

        validation_result = (
            EventValidator.validate(events)
        )

        result = StagingService.save(
            routine_import_id=(
                ROUTINE_IMPORT_ID
            ),
            events=events,
            issues=validation_result["issues"],
            parser_name="CSEParser",
        )

        print("=" * 70)
        print("STAGING IMPORT COMPLETE")
        print("=" * 70)
        print(
            "Routine import:",
            result["routine_import_id"],
        )
        print(
            "Rows created:",
            result["staging_rows_created"],
        )
        print(
            "Issues created:",
            result[
                "validation_issues_created"
            ],
        )
        print(
            "Status:",
            result["status"],
        )


if __name__ == "__main__":
    main()