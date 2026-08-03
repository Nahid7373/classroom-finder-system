from collections import defaultdict
from datetime import datetime


class RoutineConflictDetector:
    TIME_FORMATS = (
        "%H:%M",
        "%H:%M:%S",
        "%I:%M %p",
        "%I:%M%p",
    )

    @staticmethod
    def normalize(value):
        if value is None:
            return ""

        return " ".join(
            str(value).strip().upper().split()
        )

    @classmethod
    def parse_time(cls, value):
        cleaned_value = str(value or "").strip()

        for time_format in cls.TIME_FORMATS:
            try:
                return datetime.strptime(
                    cleaned_value,
                    time_format,
                ).time()

            except ValueError:
                continue

        raise ValueError(
            f"Invalid time value: {cleaned_value}"
        )

    @staticmethod
    def times_overlap(
        first_start,
        first_end,
        second_start,
        second_end,
    ):
        return (
            first_start < second_end
            and second_start < first_end
        )

    @classmethod
    def _is_same_event(
        cls,
        first_row,
        second_row,
        first_start,
        first_end,
        second_start,
        second_end,
    ):
        return (
            first_start == second_start
            and first_end == second_end
            and cls.normalize(first_row.day_raw)
            == cls.normalize(second_row.day_raw)
            and cls.normalize(first_row.course_raw)
            == cls.normalize(second_row.course_raw)
            and cls.normalize(first_row.faculty_raw)
            == cls.normalize(second_row.faculty_raw)
            and cls.normalize(first_row.room_raw)
            == cls.normalize(second_row.room_raw)
            and cls.normalize(first_row.class_type_raw)
            == cls.normalize(second_row.class_type_raw)
            and cls.normalize(first_row.source_location)
            == cls.normalize(second_row.source_location)
        )

    @classmethod
    def detect(cls, staging_rows):
        conflicts = []

        rows_by_day = defaultdict(list)

        for row in staging_rows:
            day = cls.normalize(row.day_raw)

            if not day:
                continue

            try:
                start_time = cls.parse_time(
                    row.start_time_raw
                )

                end_time = cls.parse_time(
                    row.end_time_raw
                )

            except ValueError as error:
                conflicts.append(
                    {
                        "type": "invalid_time",
                        "row_ids": [row.id],
                        "message": (
                            f"Row #{row.id}: {error}"
                        ),
                    }
                )

                continue

            if end_time <= start_time:
                conflicts.append(
                    {
                        "type": "invalid_time_range",
                        "row_ids": [row.id],
                        "message": (
                            f"Row #{row.id}: end time "
                            "must be later than start time."
                        ),
                    }
                )

                continue

            rows_by_day[day].append(
                {
                    "row": row,
                    "start_time": start_time,
                    "end_time": end_time,
                }
            )

        for day, scheduled_rows in rows_by_day.items():
            total_rows = len(scheduled_rows)

            for first_index in range(total_rows):
                first_item = scheduled_rows[
                    first_index
                ]

                first_row = first_item["row"]

                for second_index in range(
                    first_index + 1,
                    total_rows,
                ):
                    second_item = scheduled_rows[
                        second_index
                    ]

                    second_row = second_item["row"]

                    if not cls.times_overlap(
                        first_item["start_time"],
                        first_item["end_time"],
                        second_item["start_time"],
                        second_item["end_time"],
                    ):
                        continue

                    if cls._is_same_event(
                        first_row,
                        second_row,
                        first_item["start_time"],
                        first_item["end_time"],
                        second_item["start_time"],
                        second_item["end_time"],
                    ):
                        continue

                    cls._check_room_conflict(
                        conflicts,
                        day,
                        first_row,
                        second_row,
                    )

                    cls._check_faculty_conflict(
                        conflicts,
                        day,
                        first_row,
                        second_row,
                    )

                    cls._check_audience_conflict(
                        conflicts,
                        day,
                        first_row,
                        second_row,
                    )

        return conflicts

    @classmethod
    def _check_room_conflict(
        cls,
        conflicts,
        day,
        first_row,
        second_row,
    ):
        first_room = cls.normalize(
            first_row.room_raw
        )

        second_room = cls.normalize(
            second_row.room_raw
        )

        if (
            first_room
            and second_room
            and first_room == second_room
        ):
            conflicts.append(
                {
                    "type": "room",
                    "row_ids": [
                        first_row.id,
                        second_row.id,
                    ],
                    "message": (
                        f"Room conflict on {day.title()}: "
                        f"{first_room} is assigned to "
                        f"rows #{first_row.id} and "
                        f"#{second_row.id} at overlapping "
                        "times."
                    ),
                }
            )

    @classmethod
    def _check_faculty_conflict(
        cls,
        conflicts,
        day,
        first_row,
        second_row,
    ):
        first_faculty = cls.normalize(
            first_row.faculty_raw
        )

        second_faculty = cls.normalize(
            second_row.faculty_raw
        )

        if (
            first_faculty
            and second_faculty
            and first_faculty == second_faculty
        ):
            conflicts.append(
                {
                    "type": "faculty",
                    "row_ids": [
                        first_row.id,
                        second_row.id,
                    ],
                    "message": (
                        f"Faculty conflict on "
                        f"{day.title()}: "
                        f"{first_faculty} is assigned to "
                        f"rows #{first_row.id} and "
                        f"#{second_row.id} at overlapping "
                        "times."
                    ),
                }
            )

    @classmethod
    def _check_audience_conflict(
        cls,
        conflicts,
        day,
        first_row,
        second_row,
    ):
        first_department = cls.normalize(
            first_row.student_department_raw
        )

        second_department = cls.normalize(
            second_row.student_department_raw
        )

        first_batch = cls.normalize(
            first_row.batch_raw
        )

        second_batch = cls.normalize(
            second_row.batch_raw
        )

        first_section = cls.normalize(
            first_row.section_raw
        )

        second_section = cls.normalize(
            second_row.section_raw
        )

        same_department = (
            first_department
            and first_department == second_department
        )

        same_batch = (
            first_batch
            and first_batch == second_batch
        )

        section_conflict = (
            first_section == second_section
            or not first_section
            or not second_section
        )

        if (
            same_department
            and same_batch
            and section_conflict
        ):
            audience_name = (
                f"{first_department} "
                f"Batch {first_batch}"
            )

            if first_section:
                audience_name += (
                    f" Section {first_section}"
                )

            conflicts.append(
                {
                    "type": "audience",
                    "row_ids": [
                        first_row.id,
                        second_row.id,
                    ],
                    "message": (
                        f"Student schedule conflict on "
                        f"{day.title()}: "
                        f"{audience_name} has overlapping "
                        f"classes in rows #{first_row.id} "
                        f"and #{second_row.id}."
                    ),
                }
            )