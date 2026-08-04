from pathlib import Path

from app.parsers.analyzer import RoutineDetector
from app.parsers.departments.economics_parser import (
    EconomicsParser,
)
from app.parsers.departments.pdf_routine_parser import (
    PDFRoutineParser,
)
from app.parsers.excel_extractor import (
    ExcelExtractor,
)


class ParserRouter:
    PDF_DEPARTMENTS = {
        "CSE",
        "SWE",
        "EEE",
        "DSC",
        "ENG",
        "LAW",
    }

    @classmethod
    def analyze(
        cls,
        file_path: str | Path,
    ) -> dict:
        file_type = (
            RoutineDetector.detect_file_type(
                file_path
            )
        )

        if file_type is None:
            raise ValueError(
                "Unsupported routine file type."
            )

        if file_type == "pdf":
            department = (
                RoutineDetector
                .detect_department(
                    file_path
                )
            )

            return {
                "file_type": file_type,
                "department": department,
            }

        if file_type == "excel":
            text = ExcelExtractor.extract_text(
                file_path
            )

            department = (
                RoutineDetector
                .detect_department_from_text(
                    text
                )
            )

            return {
                "file_type": file_type,
                "department": department,
            }

        return {
            "file_type": file_type,
            "department": None,
        }

    @classmethod
    def parse(
        cls,
        file_path: str | Path,
    ) -> dict:
        analysis = cls.analyze(file_path)

        file_type = analysis["file_type"]
        department = analysis["department"]

        if (
            file_type == "pdf"
            and department
            in cls.PDF_DEPARTMENTS
        ):
            events = (
                PDFRoutineParser.parse_file(
                    file_path=file_path,
                    department_code=department,
                )
            )

            return {
                "parser_name": (
                    "PDFRoutineParser"
                ),
                "file_type": file_type,
                "department": department,
                "events": events,
            }

        if (
            file_type == "excel"
            and department == "ECO"
        ):
            events = (
                EconomicsParser.parse_file(
                    file_path
                )
            )

            return {
                "parser_name": (
                    "EconomicsParser"
                ),
                "file_type": file_type,
                "department": department,
                "events": events,
            }

        if file_type == "excel":
            sheets = (
                ExcelExtractor.extract_sheets(
                    file_path
                )
            )

            return {
                "parser_name": (
                    "ExcelExtractor"
                ),
                "file_type": file_type,
                "department": department,
                "events": [],
                "sheets": sheets,
            }

        raise ValueError(
            (
                "No parser available for "
                f"{department or 'unknown department'} "
                f"{file_type} file."
            )
        )