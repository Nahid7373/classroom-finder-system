from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from app.parsers.pdf_extractor import PDFExtractor


class CSEParser:
    DEPARTMENT_CODE = "CSE"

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
        r"(\d{1,2}:\d{2})\s*(AM|PM)"
        r"\s*(?:-|–|—|to)\s*"
        r"(\d{1,2}:\d{2})\s*(AM|PM)",
        re.IGNORECASE,
    )

    BATCH_PATTERN = re.compile(
        r"^(?:CSE[-\s]*)?"
        r"(?P<batch>\d+)"
        r"(?P<sections>[A-Z](?:\+[A-Z])*)?"
        r"(?:\(\d+\))?$",
        re.IGNORECASE,
    )

    @staticmethod
    def clean_cell(value: Any) -> str:
        if value is None:
            return ""

        return " ".join(str(value).split()).strip()

    @staticmethod
    def convert_time(
        time_value: str,
        meridiem: str,
    ) -> str:
        parsed_time = datetime.strptime(
            f"{time_value} {meridiem.upper()}",
            "%I:%M %p",
        )

        return parsed_time.strftime("%H:%M")

    @classmethod
    def parse_time_range(
        cls,
        value: Any,
    ) -> tuple[str, str] | None:
        text = cls.clean_cell(value)

        match = cls.TIME_PATTERN.search(text)

        if not match:
            return None

        start_time = cls.convert_time(
            match.group(1),
            match.group(2),
        )

        end_time = cls.convert_time(
            match.group(3),
            match.group(4),
        )

        return start_time, end_time

    @classmethod
    def detect_day(
        cls,
        text: str,
    ) -> str | None:
        normalized_text = text.upper()

        for day_code, day_name in cls.DAYS.items():
            if day_code in normalized_text:
                return day_name

        return None

    @classmethod
    def parse_batch(
        cls,
        value: Any,
    ) -> dict | None:
        raw_batch = cls.clean_cell(value)

        if not raw_batch:
            return None

        match = cls.BATCH_PATTERN.match(raw_batch)

        if not match:
            return None

        batch = match.group("batch")
        sections_value = match.group("sections")

        sections = []

        if sections_value:
            sections = [
                section.upper()
                for section in sections_value.split("+")
            ]

        if not sections:
            sections = [""]

        return {
            "batch": batch,
            "sections": sections,
            "raw_batch": raw_batch,
        }

    @classmethod
    def find_header_row(
        cls,
        table_data: list[list],
    ) -> int | None:
        for index, row in enumerate(table_data):
            cleaned_row = [
                cls.clean_cell(cell).upper()
                for cell in row
            ]

            if "BATCH" in cleaned_row:
                return index

        return None

    @classmethod
    def get_time_slots(
        cls,
        header_row: list,
    ) -> list[dict]:
        slots = []

        for column_index, cell in enumerate(header_row):
            parsed_range = cls.parse_time_range(cell)

            if parsed_range:
                slots.append(
                    {
                        "column_index": column_index,
                        "start_time": parsed_range[0],
                        "end_time": parsed_range[1],
                        "raw_time": cls.clean_cell(cell),
                    }
                )

        return slots

    @staticmethod
    def same_class(
        first_event: dict,
        second_event: dict,
    ) -> bool:
        return (
            first_event["course"] == second_event["course"]
            and first_event["room"] == second_event["room"]
            and first_event["faculty"] == second_event["faculty"]
            and first_event["end_time"]
            == second_event["start_time"]
        )

    @classmethod
    def parse_file(
        cls,
        file_path: str | Path,
    ) -> list[dict]:
        structured_pages = (
            PDFExtractor.extract_structured_tables(
                file_path
            )
        )

        word_pages = PDFExtractor.extract_words(
            file_path
        )

        page_texts = {
            page["page_number"]: " ".join(
                word["text"]
                for word in page["words"]
            )
            for page in word_pages
        }

        parsed_events: list[dict] = []

        for page in structured_pages:
            page_number = page["page_number"]

            page_day = cls.detect_day(
                page_texts.get(page_number, "")
            )

            for table in page["tables"]:
                table_data = table["data"]

                header_index = cls.find_header_row(
                    table_data
                )

                if header_index is None:
                    continue

                header_row = table_data[header_index]

                time_slots = cls.get_time_slots(
                    header_row
                )

                if not time_slots:
                    continue

                current_day = page_day

                data_start_index = header_index + 2

                for row_index, row in enumerate(
                    table_data[data_start_index:],
                    start=data_start_index + 1,
                ):
                    row_text = " ".join(
                        cls.clean_cell(cell)
                        for cell in row
                    )

                    detected_row_day = cls.detect_day(
                        row_text
                    )

                    if detected_row_day:
                        current_day = detected_row_day

                    if len(row) < 2:
                        continue

                    batch_data = cls.parse_batch(
                        row[1]
                    )

                    if batch_data is None:
                        continue

                    row_events: list[dict] = []

                    for slot in time_slots:
                        course_column = (
                            slot["column_index"]
                        )
                        room_column = course_column + 1
                        faculty_column = course_column + 2

                        if faculty_column >= len(row):
                            continue

                        course = cls.clean_cell(
                            row[course_column]
                        )
                        room = cls.clean_cell(
                            row[room_column]
                        )
                        faculty = cls.clean_cell(
                            row[faculty_column]
                        )

                        if not course:
                            continue

                        audiences = [
                            {
                                "department": (
                                    cls.DEPARTMENT_CODE
                                ),
                                "batch": (
                                    batch_data["batch"]
                                ),
                                "section": section,
                            }
                            for section in (
                                batch_data["sections"]
                            )
                        ]

                        event = {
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
                            "end_time": slot["end_time"],
                            "audiences": audiences,
                            "raw_batch": (
                                batch_data["raw_batch"]
                            ),
                            "raw_time": slot["raw_time"],
                            "source_page": page_number,
                            "source_row": row_index,
                        }

                        if (
                            row_events
                            and cls.same_class(
                                row_events[-1],
                                event,
                            )
                        ):
                            row_events[-1]["end_time"] = (
                                event["end_time"]
                            )
                            row_events[-1]["raw_time"] += (
                                f" + {event['raw_time']}"
                            )
                        else:
                            row_events.append(event)

                    parsed_events.extend(row_events)

        return parsed_events