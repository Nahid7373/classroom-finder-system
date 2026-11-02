from pathlib import Path
import zipfile

import fitz
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from xml.etree.ElementTree import ParseError
from werkzeug.utils import secure_filename


ALLOWED_ROUTINE_EXTENSIONS = {".pdf", ".xlsx"}
MAX_XLSX_ENTRIES = 5000
MAX_XLSX_UNCOMPRESSED_BYTES = 256 * 1024 * 1024


def routine_upload_root() -> Path:
    return (Path(__file__).resolve().parents[2] / "uploads" / "routines").resolve()


def routine_upload_path(file_name: str) -> Path:
    if (
        not isinstance(file_name, str)
        or not file_name
        or file_name in {".", ".."}
        or "/" in file_name
        or "\\" in file_name
        or "\x00" in file_name
        or secure_filename(file_name) != file_name
        or Path(file_name).name != file_name
    ):
        raise ValueError("The stored routine filename is invalid.")

    root = routine_upload_root()
    path = (root / file_name).resolve()
    if path.parent != root:
        raise ValueError("The stored routine path is outside uploads.")
    return path


def validate_routine_file(file_path: str | Path) -> str:
    path = Path(file_path)
    if path.suffix.lower() not in ALLOWED_ROUTINE_EXTENSIONS:
        raise ValueError("Only PDF and XLSX routines are supported.")
    if not path.is_file():
        raise ValueError("The uploaded routine file could not be read.")

    if path.suffix.lower() == ".pdf":
        _validate_pdf(path)
        return "pdf"

    _validate_xlsx(path)
    return "xlsx"


def _validate_pdf(path: Path) -> None:
    with path.open("rb") as uploaded_file:
        header = uploaded_file.read(1024)
    if b"%PDF-" not in header:
        raise ValueError(
            "The file does not contain a valid PDF signature."
        )

    try:
        with fitz.open(path) as document:
            if not document.is_pdf or document.page_count < 1:
                raise ValueError(
                    "The PDF does not contain any readable pages."
                )
            if document.needs_pass:
                raise ValueError(
                    "Password-protected PDF files are not supported."
                )
            document.load_page(0)
    except (
        fitz.FileDataError,
        fitz.EmptyFileError,
        RuntimeError,
    ) as error:
        raise ValueError(
            "The PDF file is corrupted or unreadable."
        ) from error


def _validate_xlsx(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_XLSX_ENTRIES:
                raise ValueError(
                    "The spreadsheet contains too many internal files."
                )
            if any(entry.flag_bits & 0x1 for entry in entries):
                raise ValueError(
                    "Encrypted spreadsheets are not supported."
                )
            if sum(entry.file_size for entry in entries) > (
                MAX_XLSX_UNCOMPRESSED_BYTES
            ):
                raise ValueError(
                    "The spreadsheet expands beyond the supported size."
                )
            names = {entry.filename for entry in entries}
            if (
                "[Content_Types].xml" not in names
                or "xl/workbook.xml" not in names
            ):
                raise ValueError(
                    "The file is not a valid XLSX spreadsheet."
                )
            if archive.testzip() is not None:
                raise ValueError(
                    "The spreadsheet archive is corrupted."
                )
    except zipfile.BadZipFile as error:
        raise ValueError(
            "The file is not a valid XLSX spreadsheet."
        ) from error

    try:
        workbook = load_workbook(
            path,
            read_only=True,
            data_only=True,
        )
    except (
        OSError,
        KeyError,
        ValueError,
        IndexError,
        InvalidFileException,
        ParseError,
    ) as error:
        raise ValueError(
            "The spreadsheet is corrupted or unreadable."
        ) from error

    try:
        if not workbook.sheetnames:
            raise ValueError(
                "The spreadsheet does not contain any worksheets."
            )
    finally:
        workbook.close()
