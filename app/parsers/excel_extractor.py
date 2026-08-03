from pathlib import Path

from openpyxl import load_workbook


class ExcelExtractor:
    @staticmethod
    def extract_sheets(
        file_path: str | Path,
    ) -> list[dict]:
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(
                f"Excel file not found: {path}"
            )

        if path.suffix.lower() != ".xlsx":
            raise ValueError(
                "Currently only .xlsx files are supported."
            )

        workbook = load_workbook(
            path,
            data_only=True,
        )

        sheets: list[dict] = []

        for worksheet in workbook.worksheets:
            rows: list[list] = []

            for row in worksheet.iter_rows(
                values_only=True
            ):
                cleaned_row = [
                    (
                        str(value).strip()
                        if value is not None
                        else ""
                    )
                    for value in row
                ]

                if any(cleaned_row):
                    rows.append(cleaned_row)

            sheets.append(
                {
                    "sheet_name": worksheet.title,
                    "max_row": worksheet.max_row,
                    "max_column": worksheet.max_column,
                    "rows": rows,
                }
            )

        workbook.close()

        return sheets

    @classmethod
    def extract_text(
        cls,
        file_path: str | Path,
    ) -> str:
        sheets = cls.extract_sheets(file_path)

        text_parts: list[str] = []

        for sheet in sheets:
            text_parts.append(
                f"Sheet: {sheet['sheet_name']}"
            )

            for row in sheet["rows"]:
                text_parts.append(
                    " | ".join(
                        value
                        for value in row
                        if value
                    )
                )

        return "\n".join(text_parts)