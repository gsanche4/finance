import csv
import os
import re
import tempfile
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path


# <uuid>.<kind>: made by the app, so a hand-edited file cannot point outside the icons folder.
ICON_NAME = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(png|jpg|gif|webp)"
)


class CsvDataError(ValueError):
    """A data file is missing columns or has an invalid row."""


def read_rows(csv_path, required_columns) -> list[tuple[int, dict]]:
    """The rows of a CSV file as (line number, row) pairs.

    The header is line 1, so the first data row is line 2. Reading with
    utf-8-sig lets files saved by Excel (which add a hidden marker) load.
    """
    with open(csv_path, mode="r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        present = reader.fieldnames or []
        missing = [
            column for column in required_columns if column not in present
        ]
        if missing:
            raise CsvDataError(
                f"{csv_path}: missing column(s): {', '.join(missing)}"
            )
        return list(enumerate(reader, start=2))


def write_rows(csv_path, fieldnames, rows: Iterable[dict]) -> None:
    """Replace the file's contents with `rows`.

    Writes a temp file next to the target and swaps it in, so a crash or an
    error part-way through never leaves a half-written data file.
    """
    csv_path = Path(csv_path)
    file_descriptor, temp_name = tempfile.mkstemp(
        dir=csv_path.parent, suffix=".tmp"
    )
    try:
        with os.fdopen(
            file_descriptor, mode="w", encoding="utf-8", newline=""
        ) as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        os.replace(temp_name, csv_path)
    except Exception:
        Path(temp_name).unlink(missing_ok=True)
        raise


def cell(row: dict, column: str) -> str:
    """The trimmed text of a column; blank when it is empty or absent."""
    return (row.get(column) or "").strip()


def parse_field(row: dict, column: str, parse: Callable[[str], object]):
    """Parse one column, naming the column in any error."""
    try:
        return parse(cell(row, column))
    except ValueError as error:
        raise ValueError(f"{column}: {error}") from error


def line_error(csv_path, line_number: int, error) -> CsvDataError:
    return CsvDataError(f"{csv_path} line {line_number}: {error}")


def parse_required_text(value: str) -> str:
    if not value:
        raise ValueError("must not be blank")
    return value


def parse_required_date(value: str) -> date:
    if not value:
        raise ValueError("must not be blank")
    return date.fromisoformat(value)


def parse_optional_date(value: str) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def parse_icon_name(value: str) -> str | None:
    """An icon is a plain file name; anything that could point elsewhere is refused."""
    if not value:
        return None
    if not ICON_NAME.fullmatch(value):
        raise ValueError(f"not a valid icon file name: {value!r}")
    return value
