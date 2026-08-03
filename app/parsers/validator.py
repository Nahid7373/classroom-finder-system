from __future__ import annotations

from datetime import datetime
from typing import Any


class EventValidator:
    VALID_DAYS = {
        "Sunday",
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    }

    @staticmethod
    def clean(value: Any) -> str:
        if value is None:
            return ""

        return " ".join(str(value).split()).strip()

    @staticmethod
    def valid_time(value: str) -> bool:
        try:
            datetime.strptime(value, "%H:%M")
            return True
        except (TypeError, ValueError):
            return False

    @classmethod
    def validate_event(
        cls,
        event: dict,
        event_index: int,
    ) -> list[dict]:
        issues: list[dict] = []

        def add_issue(
            severity: str,
            field: str,
            message: str,
        ) -> None:
            issues.append(
                {
                    "event_index": event_index,
                    "severity": severity,
                    "field": field,
                    "message": message,
                }
            )

        day = cls.clean(event.get("day"))
        course = cls.clean(event.get("course"))
        room = cls.clean(event.get("room"))
        faculty = cls.clean(event.get("faculty"))
        start_time = cls.clean(
            event.get("start_time")
        )
        end_time = cls.clean(
            event.get("end_time")
        )
        audiences = event.get("audiences")

        if not day:
            add_issue(
                "error",
                "day",
                "Day is missing.",
            )
        elif day not in cls.VALID_DAYS:
            add_issue(
                "error",
                "day",
                f"Invalid day: {day}",
            )

        if not course:
            add_issue(
                "error",
                "course",
                "Course is missing.",
            )

        if not start_time:
            add_issue(
                "error",
                "start_time",
                "Start time is missing.",
            )
        elif not cls.valid_time(start_time):
            add_issue(
                "error",
                "start_time",
                f"Invalid start time: {start_time}",
            )

        if not end_time:
            add_issue(
                "error",
                "end_time",
                "End time is missing.",
            )
        elif not cls.valid_time(end_time):
            add_issue(
                "error",
                "end_time",
                f"Invalid end time: {end_time}",
            )

        if (
            cls.valid_time(start_time)
            and cls.valid_time(end_time)
            and start_time >= end_time
        ):
            add_issue(
                "error",
                "time_range",
                "End time must be after start time.",
            )

        if not room:
            add_issue(
                "warning",
                "room",
                "Room is missing.",
            )

        if not faculty:
            add_issue(
                "warning",
                "faculty",
                "Faculty is missing.",
            )

        if not isinstance(audiences, list):
            add_issue(
                "error",
                "audiences",
                "Audiences must be a list.",
            )

            return issues

        if not audiences:
            add_issue(
                "error",
                "audiences",
                "No audience was found.",
            )

        for audience_index, audience in enumerate(
            audiences,
            start=1,
        ):
            if not isinstance(audience, dict):
                add_issue(
                    "error",
                    "audiences",
                    (
                        f"Audience {audience_index} "
                        "is invalid."
                    ),
                )
                continue

            department = cls.clean(
                audience.get("department")
            )
            batch = cls.clean(
                audience.get("batch")
            )

            if not department:
                add_issue(
                    "error",
                    "audience.department",
                    (
                        f"Audience {audience_index} "
                        "department is missing."
                    ),
                )

            if not batch:
                add_issue(
                    "error",
                    "audience.batch",
                    (
                        f"Audience {audience_index} "
                        "batch is missing."
                    ),
                )

        return issues

    @staticmethod
    def event_key(event: dict) -> tuple:
        audiences = tuple(
            sorted(
                (
                    str(audience.get("department", "")),
                    str(audience.get("batch", "")),
                    str(audience.get("section", "")),
                )
                for audience in event.get(
                    "audiences",
                    [],
                )
            )
        )

        return (
            event.get("day"),
            event.get("start_time"),
            event.get("end_time"),
            event.get("course"),
            event.get("room"),
            event.get("faculty"),
            audiences,
        )

    @classmethod
    def validate(
        cls,
        events: list[dict],
    ) -> dict:
        valid_events: list[dict] = []
        invalid_events: list[dict] = []
        issues: list[dict] = []

        seen_events: set[tuple] = set()
        duplicate_count = 0

        for event_index, event in enumerate(
            events,
            start=1,
        ):
            event_issues = cls.validate_event(
                event,
                event_index,
            )

            event_key = cls.event_key(event)

            if event_key in seen_events:
                duplicate_count += 1

                event_issues.append(
                    {
                        "event_index": event_index,
                        "severity": "warning",
                        "field": "duplicate",
                        "message": (
                            "Possible duplicate event."
                        ),
                    }
                )
            else:
                seen_events.add(event_key)

            issues.extend(event_issues)

            has_error = any(
                issue["severity"] == "error"
                for issue in event_issues
            )

            if has_error:
                invalid_events.append(event)
            else:
                valid_events.append(event)

        error_count = sum(
            issue["severity"] == "error"
            for issue in issues
        )

        warning_count = sum(
            issue["severity"] == "warning"
            for issue in issues
        )

        return {
            "summary": {
                "total_events": len(events),
                "valid_events": len(valid_events),
                "invalid_events": len(invalid_events),
                "errors": error_count,
                "warnings": warning_count,
                "possible_duplicates": duplicate_count,
            },
            "valid_events": valid_events,
            "invalid_events": invalid_events,
            "issues": issues,
        }