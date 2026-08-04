from pathlib import Path

from app.parsers.parser_router import (
    ParserRouter,
)


UPLOAD_DIRECTORY = Path(
    "uploads/routines"
)


FILE_PATTERNS = {
    "CSE": "cseday",
    "SWE": "swe-routine",
    "EEE": "eee_day_routine",
    "DSC": "dsc_updated",
    "ENG": "ba_hons_in_english",
    "LAW": "class20routine20summer",
}


def find_file(keyword):
    keyword = keyword.lower()

    for file_path in (
        UPLOAD_DIRECTORY.glob("*.pdf")
    ):
        if keyword in file_path.name.lower():
            return file_path

    return None


def test_parser(
    expected_department,
    keyword,
):
    file_path = find_file(keyword)

    print("=" * 70)
    print(
        f"Testing: {expected_department}"
    )

    if file_path is None:
        print(
            f"File not found for keyword: "
            f"{keyword}"
        )

        return

    print(f"File: {file_path.name}")

    try:
        result = ParserRouter.parse(
            file_path
        )

    except Exception as error:
        print(f"FAILED: {error}")
        return

    detected_department = result.get(
        "department"
    )

    events = result.get(
        "events",
        [],
    )

    print(
        "Detected department:",
        detected_department,
    )

    print(
        "Parser:",
        result.get("parser_name"),
    )

    print(
        "Total events:",
        len(events),
    )

    if detected_department != (
        expected_department
    ):
        print(
            "WARNING: Expected department "
            f"{expected_department}, but detected "
            f"{detected_department}."
        )

    missing_day = sum(
        not event.get("day")
        for event in events
    )

    missing_room = sum(
        not event.get("room")
        for event in events
    )

    missing_faculty = sum(
        not event.get("faculty")
        for event in events
    )

    print(
        "Missing day:",
        missing_day,
    )

    print(
        "Missing room:",
        missing_room,
    )

    print(
        "Missing faculty:",
        missing_faculty,
    )

    print("\nFirst five events:")

    for event in events[:5]:
        print(
            {
                "day": event.get("day"),
                "time": (
                    f"{event.get('start_time')}"
                    " - "
                    f"{event.get('end_time')}"
                ),
                "course": event.get(
                    "course"
                ),
                "room": event.get(
                    "room"
                ),
                "faculty": event.get(
                    "faculty"
                ),
                "audiences": event.get(
                    "audiences"
                ),
            }
        )


def main():
    for department, keyword in (
        FILE_PATTERNS.items()
    ):
        test_parser(
            department,
            keyword,
        )

    print("=" * 70)
    print("Testing finished.")


if __name__ == "__main__":
    main()