from pathlib import Path

from app.parsers.pdf_extractor import PDFExtractor


class RoutineDetector:
    DEPARTMENT_PATTERNS = {
        "CSE": (
            "department of computer science and engineering",
            "department of computer science & engineering",
        ),
        "SWE": (
            "department of software engineering",
        ),
        "EEE": (
            "department of electrical and electronic engineering",
        ),
        "ENG": (
            "department of english",
        ),
        "LAW": (
            "department of law and justice",
        ),
        "DSC": (
            "department of data science",
        ),
        "ECO": (
            "department of economics",
            "bss in economics",
        ),
        "BBA": (
            "department of business administration",
            "bachelor of business administration",
        ),
    }

    @staticmethod
    def detect_file_type(
        file_path: str | Path,
    ) -> str | None:
        suffix = Path(file_path).suffix.lower()

        if suffix == ".pdf":
            return "pdf"

        if suffix in {".xlsx", ".xls"}:
            return "excel"

        if suffix == ".csv":
            return "csv"

        return None

    @classmethod
    def detect_department_from_text(
        cls,
        text: str,
    ) -> str | None:
        normalized_text = " ".join(
            text.lower().split()
        )

        for department_code, patterns in (
            cls.DEPARTMENT_PATTERNS.items()
        ):
            if any(
                pattern in normalized_text
                for pattern in patterns
            ):
                return department_code

        return None

    @classmethod
    def detect_department(
        cls,
        file_path: str | Path,
    ) -> str | None:
        file_type = cls.detect_file_type(file_path)

        if file_type == "pdf":
            text = PDFExtractor.extract_text(
                file_path
            )

            return cls.detect_department_from_text(
                text
            )

        return None