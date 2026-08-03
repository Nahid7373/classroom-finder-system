from pathlib import Path

from app.parsers.parser_router import ParserRouter
from app.parsers.validator import EventValidator


EXCEL_FILE = Path(
    "uploads/routines/"
    "993ba28205b84900807512f16353130a_"
    "Updated_CLASS_ROUTINE_BSS_IN_ECONOMICS_"
    "SUMMER-2026.xlsx"
)


def main():
    result = ParserRouter.parse(
        EXCEL_FILE
    )

    events = result["events"]

    validation = EventValidator.validate(
        events
    )

    print("=" * 70)
    print("ECONOMICS ROUTINE PARSER")
    print("=" * 70)

    print("Department :", result["department"])
    print("Parser     :", result["parser_name"])
    print("Events     :", len(events))
    print(
        "Warnings   :",
        validation["summary"]["warnings"],
    )
    print(
        "Errors     :",
        validation["summary"]["errors"],
    )

    print("\nFIRST 20 EVENTS\n")

    for index, event in enumerate(
        events[:20],
        start=1,
    ):
        audience = event["audiences"][0]

        print(
            f"{index:02d}. "
            f"{event['day']} | "
            f"{event['start_time']}-"
            f"{event['end_time']} | "
            f"{audience['batch']} "
            f"{audience['section']} | "
            f"{event['course']} | "
            f"Faculty: {event['faculty']} | "
            f"Room: {event['room']}"
        )


if __name__ == "__main__":
    main()