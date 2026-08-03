from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


class EconomicsParser:
    DEPARTMENT_CODE = "ECO"

    DAYS = {
        "SUNDAY": "Sunday",
        "MONDAY": "Monday",
        "TUESDAY": "Tuesday",
        "WEDNESDAY": "Wednesday",
        "THURSDAY": "Thursday",
        "FRIDAY": "Friday",
        "SATURDAY": "Saturday",
    }

    TIME_PATTERN = re.compile(
        r"(\d{1,2})[.:](\d{2})\s*"
        r"(?:to|-|–|—)\s*"
        r"(\d{1,2})[.:](\d{2})",
        re.IGNORECASE,
    )

    @staticmethod
    def clean(value: Any) -> str:
        if value is None:
            return ""

        return " ".join(str(value).split()).strip()

    @classmethod
    def normalize_hour(
        cls,
        hour: int,
        minute: int,
        slot_index: int,
    ) -> str:
        if slot_index >= 3 and hour < 7:
            hour += 12

        return f"{hour:02d}:{minute:02d}"

    @classmethod
    def parse_time_range(
        cls,
        value: Any,
        slot_index: int,
    ) -> tuple[str, str] | None:
        text = cls.clean(value)

        match = cls.TIME_PATTERN.search(text)

        if not match:
            return None

        start_hour = int(match.group(1))
        start_minute = int(match.group(2))
        end_hour = int(match.group(3))
        end_minute = int(match.group(4))

        start_time = cls.normalize_hour(
            start_hour,
            start_minute,
            slot_index,
        )

        end_time = cls.normalize_hour(
            end_hour,
            end_minute,
            slot_index,
        )

        if start_hour == 12:
            start_time = f"12:{start_minute:02d}"

        if start_time == "12:00" and end_hour == 1:
            end_time = "13:30"

        return start_time, end_time

    @classmethod
    def detect_day(
        cls,
        value: Any,
    ) -> str | None:
        return cls.DAYS.get(
            cls.clean(value).upper()
        )

    @classmethod
    def detect_class_type(
        cls,
        course: str,
    ) -> str:
        value = course.lower()

        if "lab" in value:
            return "lab"

        if "workshop" in value:
            return "workshop"

        if "acm" in value:
            return "acm"

        return "theory"

    @staticmethod
    def copy_merged_values(
        worksheet,
        values: list[list],
    ) -> None:
        for merged_range in worksheet.merged_cells.ranges:
            merged_value = worksheet.cell(
                row=merged_range.min_row,
                column=merged_range.min_col,
            ).value

            for row_number in range(
                merged_range.min_row,
                merged_range.max_row + 1,
            ):
                for column_number in range(
                    merged_range.min_col,
                    merged_range.max_col + 1,
                ):
                    values[row_number - 1][
                        column_number - 1
                    ] = merged_value

    @classmethod
    def build_time_slots(
        cls,
        values: list[list],
    ) -> list[dict]:
        if len(values) < 5:
            return []

        time_header = values[3]
        field_header = values[4]

        time_slots: list[dict] = []

        for column_index, field_name in enumerate(
            field_header
        ):
            # Only columns labelled Course start a slot.
            if cls.clean(field_name).lower() != "course":
                continue

            if column_index >= len(time_header):
                continue

            parsed_time = cls.parse_time_range(
                time_header[column_index],
                len(time_slots),
            )

            if parsed_time is None:
                continue

            time_slots.append(
                {
                    "course_column": column_index,
                    "faculty_column": column_index + 1,
                    "room_column": column_index + 2,
                    "start_time": parsed_time[0],
                    "end_time": parsed_time[1],
                    "raw_time": cls.clean(
                        time_header[column_index]
                    ),
                }
            )

        return time_slots

    @classmethod
    def parse_file(
        cls,
        file_path: str | Path,
    ) -> list[dict]:
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(
                f"Excel file not found: {path}"
            )

        workbook = load_workbook(
            path,
            data_only=True,
        )

        try:
            worksheet = workbook.active

            values = [
                [
                    worksheet.cell(
                        row=row_number,
                        column=column_number,
                    ).value
                    for column_number in range(
                        1,
                        worksheet.max_column + 1,
                    )
                ]
                for row_number in range(
                    1,
                    worksheet.max_row + 1,
                )
            ]

            cls.copy_merged_values(
                worksheet,
                values,
            )

            time_slots = cls.build_time_slots(
                values
            )

            current_day: str | None = None
            events: list[dict] = []

            # Spreadsheet data begins on Excel row 6.
            for source_row, row in enumerate(
                values[5:],
                start=6,
            ):
                detected_day = cls.detect_day(
                    row[1] if len(row) > 1 else None
                )

                if detected_day:
                    current_day = detected_day

                batch = cls.clean(
                    row[2] if len(row) > 2 else None
                )

                section = cls.clean(
                    row[3] if len(row) > 3 else None
                )

                if not current_day or not batch:
                    continue

                for slot in time_slots:
                    course_column = slot[
                        "course_column"
                    ]
                    faculty_column = slot[
                        "faculty_column"
                    ]
                    room_column = slot[
                        "room_column"
                    ]

                    if room_column >= len(row):
                        continue

                    course = cls.clean(
                        row[course_column]
                    )

                    if not course:
                        continue

                    faculty = cls.clean(
                        row[faculty_column]
                    )

                    room = cls.clean(
                        row[room_column]
                    )

                    events.append(
                        {
                            "source_department": (
                                cls.DEPARTMENT_CODE
                            ),
                            "day": current_day,
                            "course": course,
                            "room": room or None,
                            "faculty": faculty or None,
                            "start_time": (
                                slot["start_time"]
                            ),
                            "end_time": (
                                slot["end_time"]
                            ),
                            "class_type": (
                                cls.detect_class_type(
                                    course
                                )
                            ),
                            "audiences": [
                                {
                                    "department": (
                                        cls.DEPARTMENT_CODE
                                    ),
                                    "batch": batch,
                                    "section": section,
                                }
                            ],
                            "raw_batch": batch,
                            "raw_time": (
                                slot["raw_time"]
                            ),
                            "source_page": (
                                worksheet.title
                            ),
                            "source_row": source_row,
                        }
                    )

            return events

        finally:
            workbook.close()