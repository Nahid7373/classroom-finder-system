import json
from pathlib import Path

from app.parsers.analyzer import RoutineDetector
from app.parsers.departments.cse_parser import (
    CSEParser,
)
from app.parsers.validator import EventValidator


PDF_FILE = Path(
    "uploads/routines/"
    "431357fd897144b2aee29cae9d897dc2_"
    "V2.0_Class_Routine_CSEDAY_"
    "Spring2026_EF-27-01-26.pdf"
)

OUTPUT_FILE = Path(
    "parser_output/cse_events.json"
)


def heading(title: str) -> None:
    print()
    print("=" * 80)
    print(title)
    print("=" * 80)


def audience_text(event: dict) -> str:
    return ", ".join(
        (
            f"{audience['batch']}"
            f"{audience['section']}"
        )
        for audience in event["audiences"]
    )


def main() -> None:
    heading("CSE ROUTINE PARSER")

    if not PDF_FILE.exists():
        print("File not found:", PDF_FILE)
        return

    department = RoutineDetector.detect_department(
        PDF_FILE
    )

    print("File:", PDF_FILE.name)
    print("Department:", department)

    if department != "CSE":
        print("This is not a CSE routine.")
        return

    events = CSEParser.parse_file(PDF_FILE)

    heading("VALIDATION")

    result = EventValidator.validate(events)
    summary = result["summary"]

    print(
        "Total events       :",
        summary["total_events"],
    )
    print(
        "Valid events       :",
        summary["valid_events"],
    )
    print(
        "Invalid events     :",
        summary["invalid_events"],
    )
    print(
        "Errors             :",
        summary["errors"],
    )
    print(
        "Warnings           :",
        summary["warnings"],
    )
    print(
        "Possible duplicates:",
        summary["possible_duplicates"],
    )

    heading("FIRST 25 VALID EVENTS")

    for index, event in enumerate(
        result["valid_events"][:25],
        start=1,
    ):
        print(
            f"{index:02d}. "
            f"{event['day']} | "
            f"{event['start_time']}-"
            f"{event['end_time']} | "
            f"{audience_text(event)} | "
            f"{event['course']} | "
            f"Room: {event['room']} | "
            f"Faculty: {event['faculty']}"
        )

    if result["issues"]:
        heading("FIRST 20 VALIDATION ISSUES")

        for issue in result["issues"][:20]:
            print(
                f"Event {issue['event_index']} | "
                f"{issue['severity'].upper()} | "
                f"{issue['field']} | "
                f"{issue['message']}"
            )

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            {
                "department": department,
                "source_file": PDF_FILE.name,
                "summary": summary,
                "events": result["valid_events"],
                "issues": result["issues"],
            },
            file,
            ensure_ascii=False,
            indent=2,
        )

    heading("EXPORT COMPLETE")
    print("Saved to:", OUTPUT_FILE)


if __name__ == "__main__":
    main()