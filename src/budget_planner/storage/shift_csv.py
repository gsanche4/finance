from datetime import time
from pathlib import Path
from uuid import UUID

from budget_planner.domain.shift import Shift
from budget_planner.storage.csv_io import (
    cell,
    line_error,
    parse_field,
    parse_required_date,
    read_rows,
    write_rows,
)
from budget_planner.storage.entity_list import added, removed, replaced
from budget_planner.storage.job_csv import parse_whole_number

SHIFT_COLUMNS = (
    "id", "job_id", "day", "start", "end", "meal_minutes",
    "actual_start", "actual_end", "actual_meal_minutes",
)


def parse_time(value: str) -> time:
    """A time of day written HH:MM (24-hour)."""
    if not value:
        raise ValueError("must not be blank")
    try:
        hours, minutes = value.split(":")  # a wrong shape raises ValueError
        return time(int(hours), int(minutes))
    except ValueError:
        raise ValueError(f"not a time like 09:30: {value!r}") from None


def parse_optional_time(value: str) -> time | None:
    return parse_time(value) if value else None


def parse_optional_whole_number(value: str) -> int | None:
    return parse_whole_number(value) if value else None


def parse_shift_row(row: dict) -> Shift:
    return Shift(
        id=parse_field(row, "id", UUID),
        job_id=parse_field(row, "job_id", UUID),
        day=parse_field(row, "day", parse_required_date),
        start=parse_field(row, "start", parse_time),
        end=parse_field(row, "end", parse_time),
        meal_minutes=parse_field(row, "meal_minutes", parse_whole_number)
        if cell(row, "meal_minutes") else 0,
        actual_start=parse_field(row, "actual_start", parse_optional_time),
        actual_end=parse_field(row, "actual_end", parse_optional_time),
        actual_meal_minutes=parse_field(
            row, "actual_meal_minutes", parse_optional_whole_number
        ),
    )


def _text(value) -> str:
    return "" if value is None else str(value)


def shift_to_row(shift: Shift) -> dict[str, str]:
    def hh_mm(value):
        return "" if value is None else value.strftime("%H:%M")

    return {
        "id": str(shift.id),
        "job_id": str(shift.job_id),
        "day": shift.day.isoformat(),
        "start": hh_mm(shift.start),
        "end": hh_mm(shift.end),
        "meal_minutes": str(shift.meal_minutes),
        "actual_start": hh_mm(shift.actual_start),
        "actual_end": hh_mm(shift.actual_end),
        "actual_meal_minutes": _text(shift.actual_meal_minutes),
    }


def load_shifts(csv_path) -> list[Shift]:
    """The saved shifts. A missing file just means none scheduled yet."""
    if not Path(csv_path).exists():
        return []

    shifts = []
    seen_ids = set()
    for line_number, row in read_rows(csv_path, SHIFT_COLUMNS):
        try:
            shift = parse_shift_row(row)
        except ValueError as error:
            raise line_error(csv_path, line_number, error) from error
        if shift.id in seen_ids:
            raise line_error(csv_path, line_number, f"duplicate id {shift.id}")
        seen_ids.add(shift.id)
        shifts.append(shift)
    return shifts


def save_shifts(csv_path, shifts: list[Shift]) -> None:
    write_rows(csv_path, SHIFT_COLUMNS, (shift_to_row(s) for s in shifts))


def add_shift(csv_path, shift: Shift) -> None:
    shifts = load_shifts(csv_path)
    save_shifts(csv_path, added(shifts, shift, "shift"))


def update_shift(csv_path, shift: Shift) -> None:
    """Replace the saved shift that has the same id."""
    shifts = load_shifts(csv_path)
    save_shifts(csv_path, replaced(shifts, shift, "shift"))


def delete_shift(csv_path, shift_id: UUID) -> None:
    shifts = load_shifts(csv_path)
    save_shifts(csv_path, removed(shifts, shift_id, "shift"))
