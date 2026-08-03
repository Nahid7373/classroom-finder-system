from pathlib import Path

import fitz
import pdfplumber


class PDFExtractor:
    @staticmethod
    def _validate_path(
        file_path: str | Path,
    ) -> Path:
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(
                f"PDF file not found: {path}"
            )

        return path

    @classmethod
    def extract_text(
        cls,
        file_path: str | Path,
    ) -> str:
        path = cls._validate_path(file_path)

        text_parts: list[str] = []

        with fitz.open(path) as document:
            for page in document:
                text_parts.append(
                    page.get_text("text")
                )

        return "\n".join(text_parts).strip()

    @classmethod
    def extract_words(
        cls,
        file_path: str | Path,
    ) -> list[dict]:
        path = cls._validate_path(file_path)

        pages: list[dict] = []

        with fitz.open(path) as document:
            for page_number, page in enumerate(
                document,
                start=1,
            ):
                page_words = []

                for word in page.get_text("words"):
                    page_words.append(
                        {
                            "x0": word[0],
                            "y0": word[1],
                            "x1": word[2],
                            "y1": word[3],
                            "text": word[4],
                        }
                    )

                pages.append(
                    {
                        "page_number": page_number,
                        "width": page.rect.width,
                        "height": page.rect.height,
                        "word_count": len(page_words),
                        "words": page_words,
                    }
                )

        return pages

    @classmethod
    def extract_structured_tables(
        cls,
        file_path: str | Path,
    ) -> list[dict]:
        path = cls._validate_path(file_path)

        extracted_pages: list[dict] = []

        with fitz.open(path) as document:
            for page_number, page in enumerate(
                document,
                start=1,
            ):
                table_finder = page.find_tables()
                page_tables: list[dict] = []

                for table_number, table in enumerate(
                    table_finder.tables,
                    start=1,
                ):
                    page_tables.append(
                        {
                            "table_number": table_number,
                            "bbox": tuple(table.bbox),
                            "row_count": table.row_count,
                            "column_count": table.col_count,
                            "data": table.extract(),
                        }
                    )

                extracted_pages.append(
                    {
                        "page_number": page_number,
                        "table_count": len(page_tables),
                        "tables": page_tables,
                    }
                )

        return extracted_pages

    @classmethod
    def extract_tables_fallback(
        cls,
        file_path: str | Path,
    ) -> list[dict]:
        path = cls._validate_path(file_path)

        extracted_pages: list[dict] = []

        with pdfplumber.open(path) as pdf:
            for page_number, page in enumerate(
                pdf.pages,
                start=1,
            ):
                extracted_pages.append(
                    {
                        "page_number": page_number,
                        "width": page.width,
                        "height": page.height,
                        "tables": page.extract_tables(),
                    }
                )

        return extracted_pages