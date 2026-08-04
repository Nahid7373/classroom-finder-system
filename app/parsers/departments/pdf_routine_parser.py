from __future__ import annotations

import re
from difflib import SequenceMatcher
from datetime import datetime
from pathlib import Path
from typing import Any

from app.parsers.pdf_extractor import PDFExtractor


class PDFRoutineParser:
    SUPPORTED_DEPARTMENTS = {
        "CSE",
        "SWE",
        "EEE",
        "DSC",
        "ENG",
        "LAW",
    }

    AUDIENCE_DEPARTMENT_ALIASES = {
        "DS": "DSC",
        "LLB": "LAW",
    }

    DAY_ALIASES = {
        "SUNDAY": "Sunday",
        "SUN": "Sunday",
        "MONDAY": "Monday",
        "MON": "Monday",
        "TUESDAY": "Tuesday",
        "TUES": "Tuesday",
        "TUE": "Tuesday",
        "WEDNESDAY": "Wednesday",
        "WED": "Wednesday",
        "THURSDAY": "Thursday",
        "THURS": "Thursday",
        "THUR": "Thursday",
        "THU": "Thursday",
        "FRIDAY": "Friday",
        "FRI": "Friday",
        "SATURDAY": "Saturday",
        "SAT": "Saturday",
    }

    FULL_DAY_NAMES = {
        "SUNDAY": "Sunday",
        "MONDAY": "Monday",
        "TUESDAY": "Tuesday",
        "WEDNESDAY": "Wednesday",
        "THURSDAY": "Thursday",
        "FRIDAY": "Friday",
        "SATURDAY": "Saturday",
    }

    TIME_PATTERN = re.compile(
        r"(\d{1,2}[.:]\d{2})"
        r"\s*(AM|PM)"
        r"\s*(?:-|–|—|TO)\s*"
        r"(\d{1,2}[.:]\d{2})"
        r"\s*(AM|PM)",
        re.IGNORECASE,
    )

    CSE_BATCH_PATTERN = re.compile(
        r"^(?:CSE[-\s]*)?"
        r"(?P<batch>\d+)"
        r"(?P<sections>[A-Z](?:\+[A-Z])*)?"
        r"$",
        re.IGNORECASE,
    )

    @staticmethod
    def clean_cell(value: Any) -> str:
        if value is None:
            return ""

        return " ".join(
            str(value).replace("\u00a0", " ").split()
        ).strip()

    @classmethod
    def same_text(
        cls,
        first_value: Any,
        second_value: Any,
    ) -> bool:
        return (
            cls.clean_cell(first_value).casefold()
            == cls.clean_cell(second_value).casefold()
        )

    @staticmethod
    def compact_letters(value: Any) -> str:
        return re.sub(
            r"[^A-Z]",
            "",
            str(value or "").upper(),
        )

    @classmethod
    def normalize_department(
        cls,
        department_code: str,
    ) -> str:
        normalized = str(
            department_code or ""
        ).strip().upper()

        if normalized not in cls.SUPPORTED_DEPARTMENTS:
            raise ValueError(
                "Unsupported PDF routine department: "
                f"{normalized or 'unknown'}."
            )

        return normalized

    @staticmethod
    def convert_time(
        time_value: str,
        meridiem: str,
    ) -> str:
        normalized_time = time_value.replace(".", ":")

        parsed_time = datetime.strptime(
            f"{normalized_time} {meridiem.upper()}",
            "%I:%M %p",
        )

        return parsed_time.strftime("%H:%M")

    @classmethod
    def parse_time_range(
        cls,
        value: Any,
    ) -> tuple[str, str] | None:
        match = cls.TIME_PATTERN.search(
            cls.clean_cell(value)
        )

        if not match:
            return None

        return (
            cls.convert_time(
                match.group(1),
                match.group(2),
            ),
            cls.convert_time(
                match.group(3),
                match.group(4),
            ),
        )

    @classmethod
    def detect_day(
        cls,
        value: Any,
    ) -> str | None:
        compact_value = cls.compact_letters(value)

        if not compact_value:
            return None

        return cls.DAY_ALIASES.get(compact_value)

    @classmethod
    def detect_day_from_text(
        cls,
        value: Any,
    ) -> str | None:
        text = cls.clean_cell(value).upper()

        for alias, day_name in sorted(
            cls.DAY_ALIASES.items(),
            key=lambda item: len(item[0]),
            reverse=True,
        ):
            if re.search(
                rf"\b{re.escape(alias)}\b",
                text,
            ):
                return day_name

        return None

    @classmethod
    def detect_day_fragment(
        cls,
        value: Any,
    ) -> str | None:
        compact_value = cls.compact_letters(
            value
        )

        if not compact_value:
            return None

        exact_day = cls.DAY_ALIASES.get(
            compact_value
        )

        if exact_day:
            return exact_day

        partial_matches = []

        if len(compact_value) >= 2:
            for full_day, day_name in (
                cls.FULL_DAY_NAMES.items()
            ):
                if (
                    full_day.startswith(
                        compact_value
                    )
                    or full_day.endswith(
                        compact_value
                    )
                ):
                    partial_matches.append(
                        day_name
                    )

        if len(set(partial_matches)) == 1:
            return partial_matches[0]

        if len(compact_value) >= 5:
            fuzzy_matches = []

            for full_day, day_name in (
                cls.FULL_DAY_NAMES.items()
            ):
                similarity = SequenceMatcher(
                    None,
                    compact_value,
                    full_day,
                ).ratio()

                if similarity >= 0.78:
                    fuzzy_matches.append(
                        (
                            similarity,
                            day_name,
                        )
                    )

            if fuzzy_matches:
                fuzzy_matches.sort(
                    reverse=True
                )

                best_similarity = (
                    fuzzy_matches[0][0]
                )

                best_days = {
                    day_name
                    for similarity, day_name
                    in fuzzy_matches
                    if (
                        best_similarity
                        - similarity
                    ) < 0.05
                }

                if len(best_days) == 1:
                    return fuzzy_matches[0][1]

        return None

    @classmethod
    def detect_day_near_header(
        cls,
        table_data: list[list],
        header_position: int,
    ) -> str | None:
        start_position = max(
            0,
            header_position - 4,
        )

        end_position = min(
            len(table_data),
            header_position + 8,
        )

        fragments = []

        for row in table_data[
            start_position:end_position
        ]:
            first_cell = (
                row[0]
                if row
                else ""
            )

            compact_fragment = (
                cls.compact_letters(
                    first_cell
                )
            )

            if compact_fragment:
                fragments.append(
                    compact_fragment
                )

            detected_day = (
                cls.detect_day(first_cell)
                or cls.detect_day_from_text(
                    first_cell
                )
            )

            if detected_day:
                return detected_day

        if fragments:
            combined_fragments = "".join(
                fragments
            )

            combined_day = (
                cls.detect_day_fragment(
                    combined_fragments
                )
            )

            if combined_day:
                return combined_day

        fragment_days = {
            detected_day
            for fragment in fragments
            for detected_day in [
                cls.detect_day_fragment(
                    fragment
                )
            ]
            if detected_day
        }

        if len(fragment_days) == 1:
            return next(iter(fragment_days))

        return None

    @classmethod
    def remove_student_count(
        cls,
        value: str,
    ) -> str:
        return re.sub(
            r"\s*\(\s*\d+\s*\)\s*$",
            "",
            value,
        ).strip()

    @classmethod
    def parse_cse_batch(
        cls,
        raw_batch: str,
    ) -> dict | None:
        cleaned_batch = cls.remove_student_count(
            raw_batch
        )

        cleaned_batch = re.sub(
            r"^CSE[-\s]*",
            "",
            cleaned_batch,
            flags=re.IGNORECASE,
        ).strip()

        match = cls.CSE_BATCH_PATTERN.match(
            cleaned_batch
        )

        if not match:
            return None

        sections_value = match.group("sections")
        sections = [""]

        if sections_value:
            sections = [
                section.upper()
                for section in sections_value.split("+")
                if section
            ]

        return {
            "department": "CSE",
            "batch": match.group("batch"),
            "sections": sections,
            "raw_batch": raw_batch,
        }

    @classmethod
    def normalize_audience_department(
        cls,
        department_code: str,
    ) -> str:
        normalized = cls.clean_cell(
            department_code
        ).upper()

        return cls.AUDIENCE_DEPARTMENT_ALIASES.get(
            normalized,
            normalized,
        )

    @classmethod
    def parse_general_batch(
        cls,
        raw_batch: str,
        source_department: str,
    ) -> dict | None:
        cleaned_batch = cls.remove_student_count(
            raw_batch
        )

        # Example: DS (2nd)
        parenthesized_match = re.fullmatch(
            r"(?P<department>[A-Z]{2,5})"
            r"\s*\(\s*"
            r"(?P<batch>\d+(?:ST|ND|RD|TH))"
            r"\s*\)",
            cleaned_batch,
            flags=re.IGNORECASE,
        )

        if parenthesized_match:
            audience_department = (
                cls.normalize_audience_department(
                    parenthesized_match.group(
                        "department"
                    )
                )
            )

            return {
                "department": audience_department,
                "batch": (
                    parenthesized_match.group(
                        "batch"
                    )
                ),
                "sections": [""],
                "raw_batch": raw_batch,
            }

        # Examples:
        # ENG 54
        # DSC 1st Batch
        # CSE 66 A
        # BBA 65 B
        # SWE 12th
        department_batch_match = re.fullmatch(
            r"(?P<department>[A-Z]{2,5})"
            r"[-\s]+"
            r"(?P<batch>\d+(?:ST|ND|RD|TH)?)"
            r"(?:\s+"
            r"(?P<sections>"
            r"[A-Z](?:\s*\+\s*[A-Z])*"
            r")"
            r")?"
            r"(?:\s+BATCH)?",
            cleaned_batch,
            flags=re.IGNORECASE,
        )

        if department_batch_match:
            audience_department = (
                cls.normalize_audience_department(
                    department_batch_match.group(
                        "department"
                    )
                )
            )

            sections_value = (
                department_batch_match.group(
                    "sections"
                )
            )

            sections = [""]

            if sections_value:
                sections = [
                    section.upper()
                    for section in re.split(
                        r"\s*\+\s*",
                        sections_value,
                    )
                    if section
                ]

            return {
                "department": audience_department,
                "batch": (
                    department_batch_match.group(
                        "batch"
                    )
                ),
                "sections": sections,
                "raw_batch": raw_batch,
            }

        # Examples: 55, 4th
        batch_only_match = re.fullmatch(
            r"(?P<batch>\d+(?:ST|ND|RD|TH)?)"
            r"(?:\s+BATCH)?",
            cleaned_batch,
            flags=re.IGNORECASE,
        )

        if batch_only_match:
            return {
                "department": (
                    cls.normalize_audience_department(
                        source_department
                    )
                ),
                "batch": batch_only_match.group(
                    "batch"
                ),
                "sections": [""],
                "raw_batch": raw_batch,
            }

        # Some service-course rows name only the department,
        # such as "SWE", without a batch number. Preserve the
        # raw value instead of inventing a batch.
        department_only_match = re.fullmatch(
            r"(?P<department>[A-Z]{2,5})",
            cleaned_batch,
            flags=re.IGNORECASE,
        )

        if department_only_match:
            audience_department = (
                cls.normalize_audience_department(
                    department_only_match.group(
                        "department"
                    )
                )
            )

            return {
                "department": audience_department,
                "batch": cleaned_batch.upper(),
                "sections": [""],
                "raw_batch": raw_batch,
            }

        return None

    @classmethod
    def parse_batch(
        cls,
        value: Any,
        department_code: str,
    ) -> dict | None:
        raw_batch = cls.clean_cell(value)

        if not raw_batch:
            return None

        if department_code == "CSE":
            return cls.parse_cse_batch(
                raw_batch
            )

        return cls.parse_general_batch(
            raw_batch,
            department_code,
        )

    @classmethod
    def get_time_slots(
        cls,
        header_row: list,
    ) -> list[dict]:
        slots = []

        for column_index, cell in enumerate(
            header_row
        ):
            raw_cell = str(
                cell or ""
            )

            if not re.match(
                r"^\s*\d{1,2}[.:]",
                raw_cell,
            ):
                continue

            candidates = [
                cls.clean_cell(raw_cell)
            ]

            if column_index + 1 < len(
                header_row
            ):
                candidates.append(
                    (
                        raw_cell
                        + str(
                            header_row[
                                column_index + 1
                            ]
                            or ""
                        )
                    )
                )

            if column_index + 2 < len(
                header_row
            ):
                candidates.append(
                    (
                        raw_cell
                        + str(
                            header_row[
                                column_index + 1
                            ]
                            or ""
                        )
                        + str(
                            header_row[
                                column_index + 2
                            ]
                            or ""
                        )
                    )
                )

            parsed_range = None
            raw_time = ""

            for candidate in candidates:
                parsed_range = (
                    cls.parse_time_range(
                        candidate
                    )
                )

                if parsed_range is not None:
                    raw_time = (
                        cls.clean_cell(
                            candidate
                        )
                    )
                    break

            if parsed_range is None:
                continue

            slots.append(
                {
                    "column_index": (
                        column_index
                    ),
                    "slot_position": len(
                        slots
                    ),
                    "start_time": (
                        parsed_range[0]
                    ),
                    "end_time": (
                        parsed_range[1]
                    ),
                    "raw_time": raw_time,
                }
            )

        return slots

    @classmethod
    def is_header_row(
        cls,
        row: list,
    ) -> bool:
        cleaned_cells = [
            cls.clean_cell(cell).upper()
            for cell in row
        ]

        has_batch = any(
            cell in {"BATCH", "(DAY)"}
            for cell in cleaned_cells
        )

        return (
            has_batch
            and bool(
                cls.get_time_slots(row)
            )
        )

    @classmethod
    def is_blank_row(
        cls,
        row: list,
    ) -> bool:
        return not any(
            cls.clean_cell(cell)
            for cell in row
        )

    @classmethod
    def detect_class_type(
        cls,
        course: str,
    ) -> str:
        normalized_course = cls.clean_cell(
            course
        ).upper()

        if "LAB" in normalized_course:
            return "lab"

        if "WORKSHOP" in normalized_course:
            return "workshop"

        return "theory"

    @classmethod
    def same_class(
        cls,
        first_event: dict,
        second_event: dict,
    ) -> bool:
        return (
            first_event["day"] == second_event["day"]
            and cls.same_text(
                first_event["course"],
                second_event["course"],
            )
            and cls.same_text(
                first_event["room"],
                second_event["room"],
            )
            and cls.same_text(
                first_event["faculty"],
                second_event["faculty"],
            )
            and second_event["slot_position"]
            == first_event["slot_position"] + 1
        )

    @classmethod
    def inherit_merged_values(
        cls,
        course: str,
        room: str,
        faculty: str,
        previous_values: dict | None,
    ) -> tuple[str, str]:
        if previous_values is None:
            return room, faculty

        if not cls.same_text(
            course,
            previous_values.get("course"),
        ):
            return room, faculty

        previous_room = cls.clean_cell(
            previous_values.get("room")
        )

        previous_faculty = cls.clean_cell(
            previous_values.get("faculty")
        )

        faculty_is_compatible = (
            not faculty
            or not previous_faculty
            or cls.same_text(
                faculty,
                previous_faculty,
            )
        )

        room_is_compatible = (
            not room
            or not previous_room
            or cls.same_text(
                room,
                previous_room,
            )
        )

        if (
            not room
            and previous_room
            and faculty_is_compatible
        ):
            room = previous_room

        if (
            not faculty
            and previous_faculty
            and room_is_compatible
        ):
            faculty = previous_faculty

        return room, faculty

    @classmethod
    def normalize_comparison_token(
        cls,
        value: Any,
    ) -> str:
        return re.sub(
            r"[^A-Z0-9]",
            "",
            cls.clean_cell(value).upper(),
        )

    @classmethod
    def merged_course_matches(
        cls,
        first_course: str,
        second_course: str,
        first_faculty: str,
        second_faculty: str,
    ) -> bool:
        if cls.same_text(
            first_course,
            second_course,
        ):
            return True

        first_normalized = cls.clean_cell(
            first_course
        ).upper()

        second_normalized = cls.clean_cell(
            second_course
        ).upper()

        numbered_lab_pattern = re.compile(
            r"^\d+\s*-\s*LAB\.?$",
            re.IGNORECASE,
        )

        first_is_numbered_lab = bool(
            numbered_lab_pattern.fullmatch(
                first_normalized
            )
        )

        second_is_numbered_lab = bool(
            numbered_lab_pattern.fullmatch(
                second_normalized
            )
        )

        if not (
            first_is_numbered_lab
            and second_is_numbered_lab
        ):
            return False

        normalized_first_faculty = (
            cls.normalize_comparison_token(
                first_faculty
            )
        )

        normalized_second_faculty = (
            cls.normalize_comparison_token(
                second_faculty
            )
        )

        return (
            bool(normalized_first_faculty)
            and normalized_first_faculty
            == normalized_second_faculty
        )

    @classmethod
    def inherit_from_next_row(
        cls,
        block_rows: list[tuple[int, list]],
        assigned_days: list[str | None],
        block_position: int,
        course_column: int,
        room_column: int,
        faculty_column: int,
        course: str,
        room: str,
        faculty: str,
    ) -> tuple[str, str]:
        if room and faculty:
            return room, faculty

        next_position = block_position + 1

        if next_position >= len(block_rows):
            return room, faculty

        current_day = assigned_days[
            block_position
        ]

        next_day = assigned_days[
            next_position
        ]

        if (
            current_day is None
            or next_day != current_day
        ):
            return room, faculty

        _, next_row = block_rows[
            next_position
        ]

        if course_column >= len(next_row):
            return room, faculty

        next_course = cls.clean_cell(
            next_row[course_column]
        )

        if not next_course:
            return room, faculty

        next_room = (
            cls.clean_cell(
                next_row[room_column]
            )
            if room_column < len(next_row)
            else ""
        )

        next_faculty = (
            cls.clean_cell(
                next_row[faculty_column]
            )
            if faculty_column < len(next_row)
            else ""
        )

        if not cls.merged_course_matches(
            first_course=course,
            second_course=next_course,
            first_faculty=faculty,
            second_faculty=next_faculty,
        ):
            return room, faculty

        faculty_is_compatible = (
            not faculty
            or not next_faculty
            or cls.normalize_comparison_token(
                faculty
            )
            == cls.normalize_comparison_token(
                next_faculty
            )
        )

        room_is_compatible = (
            not room
            or not next_room
            or cls.same_text(
                room,
                next_room,
            )
        )

        if (
            not room
            and next_room
            and faculty_is_compatible
        ):
            room = next_room

        if (
            not faculty
            and next_faculty
            and room_is_compatible
        ):
            faculty = next_faculty

        return room, faculty

    @classmethod
    def assign_block_days(
        cls,
        block_rows: list[tuple[int, list]],
        default_day: str | None,
    ) -> list[str | None]:
        assigned_days: list[str | None] = [
            None
        ] * len(block_rows)

        anchors: list[tuple[int, str]] = []

        for position, (_, row) in enumerate(
            block_rows
        ):
            first_cell = row[0] if row else ""

            detected_day = (
                cls.detect_day(first_cell)
                or cls.detect_day_from_text(first_cell)
            )

            if detected_day:
                anchors.append(
                    (position, detected_day)
                )

        if not anchors:
            return [
                default_day
                for _ in block_rows
            ]

        first_anchor_position = anchors[0][0]
        first_anchor_day = anchors[0][1]

        for position in range(
            first_anchor_position + 1
        ):
            assigned_days[position] = first_anchor_day

        for anchor_index, (
            anchor_position,
            anchor_day,
        ) in enumerate(anchors):
            next_position = (
                anchors[anchor_index + 1][0]
                if anchor_index + 1 < len(anchors)
                else len(block_rows)
            )

            for position in range(
                anchor_position,
                next_position,
            ):
                assigned_days[position] = anchor_day

        return assigned_days

    @classmethod
    def parse_data_block(
        cls,
        block_rows: list[tuple[int, list]],
        time_slots: list[dict],
        page_number: int,
        department_code: str,
        default_day: str | None,
    ) -> list[dict]:
        if not block_rows or not time_slots:
            return []

        assigned_days = cls.assign_block_days(
            block_rows,
            default_day,
        )

        parsed_events: list[dict] = []
        vertical_memory: dict[int, dict] = {}
        previous_day: str | None = None

        for (
            block_position,
            (row_index, row),
        ) in enumerate(block_rows):
            current_day = assigned_days[
                block_position
            ]

            if current_day is None:
                continue

            if (
                previous_day is not None
                and current_day != previous_day
            ):
                vertical_memory = {}

            previous_day = current_day

            if len(row) < 2:
                continue

            batch_data = cls.parse_batch(
                row[1],
                department_code,
            )

            if batch_data is None:
                continue

            row_events: list[dict] = []

            for slot in time_slots:
                course_column = slot["column_index"]
                room_column = course_column + 1
                faculty_column = course_column + 2

                if course_column >= len(row):
                    continue

                course = cls.clean_cell(
                    row[course_column]
                )

                if not course:
                    continue

                room = (
                    cls.clean_cell(row[room_column])
                    if room_column < len(row)
                    else ""
                )

                faculty = (
                    cls.clean_cell(
                        row[faculty_column]
                    )
                    if faculty_column < len(row)
                    else ""
                )

                room, faculty = (
                    cls.inherit_merged_values(
                        course=course,
                        room=room,
                        faculty=faculty,
                        previous_values=(
                            vertical_memory.get(
                                course_column
                            )
                        ),
                    )
                )

                if row_events:
                    previous_event = row_events[-1]

                    if (
                        previous_event[
                            "slot_position"
                        ]
                        == slot["slot_position"] - 1
                        and cls.same_text(
                            previous_event["course"],
                            course,
                        )
                    ):
                        room, faculty = (
                            cls.inherit_merged_values(
                                course=course,
                                room=room,
                                faculty=faculty,
                                previous_values={
                                    "course": (
                                        previous_event[
                                            "course"
                                        ]
                                    ),
                                    "room": (
                                        previous_event[
                                            "room"
                                        ]
                                    ),
                                    "faculty": (
                                        previous_event[
                                            "faculty"
                                        ]
                                    ),
                                },
                            )
                        )

                room, faculty = (
                    cls.inherit_from_next_row(
                        block_rows=block_rows,
                        assigned_days=assigned_days,
                        block_position=(
                            block_position
                        ),
                        course_column=(
                            course_column
                        ),
                        room_column=room_column,
                        faculty_column=(
                            faculty_column
                        ),
                        course=course,
                        room=room,
                        faculty=faculty,
                    )
                )

                vertical_memory[
                    course_column
                ] = {
                    "course": course,
                    "room": room,
                    "faculty": faculty,
                }

                audiences = [
                    {
                        "department": (
                            batch_data["department"]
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
                        department_code
                    ),
                    "day": current_day,
                    "course": course,
                    "room": room or None,
                    "faculty": faculty or None,
                    "start_time": (
                        slot["start_time"]
                    ),
                    "end_time": slot["end_time"],
                    "class_type": (
                        cls.detect_class_type(
                            course
                        )
                    ),
                    "audiences": audiences,
                    "raw_batch": (
                        batch_data["raw_batch"]
                    ),
                    "raw_time": slot["raw_time"],
                    "source_page": page_number,
                    "source_row": row_index,
                    "slot_position": (
                        slot["slot_position"]
                    ),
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

                    row_events[-1][
                        "slot_position"
                    ] = event["slot_position"]

                else:
                    row_events.append(event)

            for event in row_events:
                event.pop(
                    "slot_position",
                    None,
                )

            parsed_events.extend(row_events)

        return parsed_events

    @classmethod
    def parse_table(
        cls,
        table_data: list[list],
        page_number: int,
        department_code: str,
        initial_day: str | None = None,
    ) -> list[dict]:
        parsed_events: list[dict] = []

        current_time_slots: list[dict] = []
        current_day = initial_day
        data_block: list[tuple[int, list]] = []

        def flush_data_block() -> None:
            nonlocal data_block
            nonlocal parsed_events
            nonlocal current_day

            if not data_block:
                return

            block_events = cls.parse_data_block(
                block_rows=data_block,
                time_slots=current_time_slots,
                page_number=page_number,
                department_code=department_code,
                default_day=current_day,
            )

            if block_events:
                parsed_events.extend(
                    block_events
                )
                current_day = block_events[-1]["day"]

            data_block = []

        for row_position, row in enumerate(
            table_data
        ):
            row_index = row_position + 1

            if not row:
                continue

            if cls.is_header_row(row):
                flush_data_block()

                first_cell = row[0] if row else ""

                header_day = (
                    cls.detect_day_near_header(
                        table_data,
                        row_position,
                    )
                    or cls.detect_day(first_cell)
                    or cls.detect_day_from_text(
                        first_cell
                    )
                )

                if header_day:
                    current_day = header_day

                current_time_slots = (
                    cls.get_time_slots(row)
                )

                continue

            if cls.is_blank_row(row):
                flush_data_block()
                continue

            if current_time_slots:
                data_block.append(
                    (row_index, row)
                )

        flush_data_block()

        return parsed_events

    @classmethod
    def get_page_texts(
        cls,
        file_path: str | Path,
    ) -> dict[int, str]:
        word_pages = PDFExtractor.extract_words(
            file_path
        )

        return {
            page["page_number"]: " ".join(
                word["text"]
                for word in page["words"]
            )
            for page in word_pages
        }

    @classmethod
    def parse_file(
        cls,
        file_path: str | Path,
        department_code: str,
    ) -> list[dict]:
        department_code = (
            cls.normalize_department(
                department_code
            )
        )

        structured_pages = (
            PDFExtractor.extract_structured_tables(
                file_path
            )
        )

        page_texts = cls.get_page_texts(
            file_path
        )

        parsed_events: list[dict] = []
        last_known_day: str | None = None

        for page in structured_pages:
            page_number = page["page_number"]

            page_day = (
                cls.detect_day_from_text(
                    page_texts.get(
                        page_number,
                        "",
                    )
                )
            )

            if page_day:
                last_known_day = page_day

            for table in page["tables"]:
                table_data = table.get(
                    "data",
                    [],
                )

                if not table_data:
                    continue

                table_events = cls.parse_table(
                    table_data=table_data,
                    page_number=page_number,
                    department_code=(
                        department_code
                    ),
                    initial_day=last_known_day,
                )

                if table_events:
                    last_known_day = (
                        table_events[-1]["day"]
                    )

                parsed_events.extend(
                    table_events
                )

        return parsed_events