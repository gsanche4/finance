"""What the shift forms accept (no Flask in here)."""

from collections.abc import Mapping
from dataclasses import replace
from uuid import UUID

from budget_planner.domain.job import Job
from budget_planner.domain.shift import Shift, minutes_between
from budget_planner.storage.csv_io import parse_required_date
from budget_planner.storage.job_csv import parse_whole_number
from budget_planner.storage.shift_csv import parse_time
from budget_planner.web.formatting import long_date

FORM_FIELDS = (
    "job_id", "day", "start", "end", "meal_minutes",
    "actual_start", "actual_end", "actual_meal_minutes",
)


def check_form(
    form: Mapping[str, str], jobs: list[Job], existing: Shift | None = None
) -> tuple[Shift | None, dict[str, str], dict[str, str]]:
    """Turn submitted text into a Shift: (shift, errors, values).

    `shift` is None when something is wrong; `errors` maps each field to its
    message and `values` is the text to show again. The actual start, end and
    meal are what really happened; blank means "as scheduled". With
    `existing`, the result keeps that shift's id.
    """
    values = {name: form.get(name, "").strip() for name in FORM_FIELDS}
    errors: dict[str, str] = {}
    parsed = {}

    try:
        job_id = UUID(values["job_id"])
    except ValueError:
        errors["job_id"] = "choose a job"
    else:
        if any(job.id == job_id for job in jobs):
            parsed["job_id"] = job_id
        else:
            errors["job_id"] = "choose a job"

    for name, parse in (("day", parse_required_date), ("start", parse_time), ("end", parse_time)):
        try:
            parsed[name] = parse(values[name])
        except ValueError as error:
            errors[name] = str(error)

    try:
        parsed["meal_minutes"] = parse_whole_number(values["meal_minutes"] or "0")
    except ValueError as error:
        errors["meal_minutes"] = str(error)
    else:
        if parsed["meal_minutes"] < 0:
            errors["meal_minutes"] = "cannot be negative"

    if "job_id" in parsed and "day" in parsed:
        job = next(job for job in jobs if job.id == parsed["job_id"])
        if job.is_salaried:
            errors["job_id"] = f"{job.name} is salaried, so it has no shifts"
        elif not job.works_on(parsed["day"]):
            errors["day"] = f"the last day of {job.name} is {long_date(job.end_date)}"

    if "start" in parsed and "end" in parsed:
        span = None
        if parsed["start"] == parsed["end"]:
            errors["end"] = "a shift cannot start and end at the same time"
        else:
            span = minutes_between(parsed["start"], parsed["end"])
        if span is not None and parsed.get("meal_minutes", 0) >= span:
            errors["meal_minutes"] = "the meal break must be shorter than the shift"

    for name in ("actual_start", "actual_end"):
        try:
            parsed[name] = parse_time(values[name]) if values[name] else None
        except ValueError as error:
            errors[name] = str(error)
    try:
        parsed["actual_meal_minutes"] = (
            parse_whole_number(values["actual_meal_minutes"]) if values["actual_meal_minutes"] else None
        )
    except ValueError as error:
        errors["actual_meal_minutes"] = str(error)
    else:
        if (parsed["actual_meal_minutes"] or 0) < 0:
            errors["actual_meal_minutes"] = "cannot be negative"

    if not errors:
        _check_actuals(parsed, errors)
    if errors:
        return None, errors, values

    try:
        if existing is None:
            return Shift(**parsed), {}, values
        return replace(existing, **parsed), {}, values
    except ValueError as error:      # an actual time that no longer fits the new times
        return None, {"end": str(error)}, values


def _check_actuals(parsed: dict, errors: dict[str, str]) -> None:
    """What really happened must still be a shift: it has a length, and the meal fits inside it."""
    worked_start = parsed["actual_start"] or parsed["start"]
    worked_end = parsed["actual_end"] or parsed["end"]
    if worked_start == worked_end:
        errors["actual_end"] = "the actual start and end cannot be the same time"
        return
    meal = parsed["actual_meal_minutes"]
    if meal is None:
        meal = parsed["meal_minutes"]
    if meal >= minutes_between(worked_start, worked_end):
        field = "actual_meal_minutes" if parsed["actual_meal_minutes"] is not None else "actual_end"
        errors[field] = "the meal break must be shorter than the shift"
