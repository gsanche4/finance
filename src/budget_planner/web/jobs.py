"""What the Jobs page shows and accepts (no Flask in here)."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4

from budget_planner.domain.job import Job, PAY_FREQUENCIES
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.storage.csv_io import parse_required_date, parse_required_text
from budget_planner.storage.expense_csv import parse_frequency
from budget_planner.storage.job_csv import (
    ensure_job_name_is_free,
    hours_text,
    job_to_row,
    parse_optional_hours,
    parse_percent,
    parse_whole_number,
)

FORM_FIELDS = (
    "name", "hourly_rate", "frequency", "first_check_date",
    "days_from_period_end_to_check", "unpaid_meal_minutes",
    "tax_percent", "take_home_percent", "estimated_hours",
)
FIELD_LABELS = {
    "name": "Job", "hourly_rate": "Hourly rate", "frequency": "Pays",
    "first_check_date": "First check",
    "days_from_period_end_to_check": "Period ends",
    "unpaid_meal_minutes": "Unpaid meal", "tax_percent": "Tax",
    "take_home_percent": "Take-home", "estimated_hours": "Est. hours",
}
FREQUENCY_LABELS = {
    PaymentFrequency.WEEKLY: "Every week",
    PaymentFrequency.BIWEEKLY: "Every 2 weeks",
}
# What a blank optional cell means.
DEFAULTS = {
    "frequency": "biweekly",
    "days_from_period_end_to_check": "6",
    "unpaid_meal_minutes": "0",
}

_PARSERS = {
    "name": parse_required_text,
    "hourly_rate": Money.from_str,
    "frequency": parse_frequency,
    "first_check_date": parse_required_date,
    "days_from_period_end_to_check": parse_whole_number,
    "unpaid_meal_minutes": parse_whole_number,
    "tax_percent": parse_percent,
    "estimated_hours": parse_optional_hours,
}
# Fields whose limits depend on how often the job pays (a week or two weeks long).
FREQUENCY_DEPENDENT = ("days_from_period_end_to_check", "estimated_hours")
# A job that is valid except for the one field being probed (see _field_problems).
_BASELINE = {
    "name": "x", "hourly_rate": Money.from_str("1"),
    "first_check_date": date(2000, 1, 1), "frequency": PaymentFrequency.BIWEEKLY,
    "days_from_period_end_to_check": 6, "unpaid_meal_minutes": 0,
    "tax_percent": Decimal("0"), "estimated_hours": None,
}


def percent_text(percent: Decimal) -> str:
    """10 -> "10", 12.50 -> "12.5" (no trailing zeros)."""
    return format(percent.normalize(), "f")


@dataclass(frozen=True)
class JobRow:
    job: Job

    @property
    def frequency_label(self) -> str:
        return FREQUENCY_LABELS[self.job.frequency]

    @property
    def period_ends(self) -> str:
        """"Sat, 6 days before check": the last day of a pay period, from the first check."""
        job = self.job
        last_day = job.pay_period(job.first_check_date).end
        weekday = date.fromordinal(last_day.toordinal() - 1).strftime("%a")
        days = job.days_from_period_end_to_check
        return f"{weekday}, {days} day{'s' if days != 1 else ''} before check"

    @property
    def tax_text(self) -> str:
        return percent_text(self.job.tax_percent)

    @property
    def estimated_hours_text(self) -> str:
        """What the table shows: the number you set, or "Average" when it is blank."""
        hours = hours_text(self.job.estimated_hours)
        return f"{hours} h" if hours else "Average"

    @property
    def estimated_hours_value(self) -> str:
        return hours_text(self.job.estimated_hours)

    @property
    def take_home_text(self) -> str:
        return percent_text(self.job.take_home_percent)


def job_rows(jobs: list[Job]) -> list[JobRow]:
    return [JobRow(job) for job in sorted(jobs, key=lambda j: j.name.casefold())]


def form_values_for(job: Job) -> dict[str, str]:
    row = job_to_row(job)
    values = {name: row.get(name, "") for name in FORM_FIELDS}
    values["tax_percent"] = percent_text(job.tax_percent)
    values["take_home_percent"] = percent_text(job.take_home_percent)
    values["estimated_hours"] = hours_text(job.estimated_hours)
    return values


def _field_problems(parsed: dict) -> dict[str, str]:
    """Which parsed field the Job rules refuse, by probing one field at a time."""
    problems = {}
    for name, value in parsed.items():
        probe = dict(_BASELINE)
        probe[name] = value
        if name in FREQUENCY_DEPENDENT and parsed.get("frequency") in PAY_FREQUENCIES:
            probe["frequency"] = parsed["frequency"]
        try:
            Job(**probe)
        except ValueError as error:
            problems[name] = str(error)
    return problems


def check_form(
    form: Mapping[str, str], jobs: list[Job], job_id: UUID | None = None
) -> tuple[Job | None, dict[str, str], dict[str, str]]:
    """Turn submitted text into a Job: (job, errors, values).

    `job` is None when something is wrong; `errors` maps each field to its
    message and `values` is the text to show again. Tax and take-home are two
    ways to say one thing: give either (or both, if they add up to 100).
    """
    values = {name: form.get(name, "").strip().removesuffix("%").strip() for name in FORM_FIELDS}
    for name, default in DEFAULTS.items():
        values[name] = values[name] or default
    errors: dict[str, str] = {}

    if values["take_home_percent"]:
        try:
            tax_from_take_home = Decimal("100") - parse_percent(values["take_home_percent"])
        except ValueError as error:
            errors["take_home_percent"] = str(error)
        else:
            if not values["tax_percent"]:
                values["tax_percent"] = percent_text(tax_from_take_home)
            elif _differs(values["tax_percent"], tax_from_take_home):
                errors["take_home_percent"] = "tax and take-home must add up to 100"

    parsed = {}
    for name, parse in _PARSERS.items():
        if name == "tax_percent" and not values[name]:
            parsed[name] = Decimal("0")
            continue
        try:
            parsed[name] = parse(values[name])
        except (ValueError, InvalidOperation) as error:
            errors[name] = str(error)
    for name, problem in _field_problems(parsed).items():
        errors.setdefault(name, problem)
    if errors:
        return None, errors, values

    try:
        job = Job(id=job_id or uuid4(), **parsed)
    except ValueError as error:        # a rule involving several fields at once
        return None, {"job": str(error)}, values
    try:
        ensure_job_name_is_free(jobs, job)
    except ValueError as error:
        return None, {"name": str(error)}, values
    return job, {}, values


def _differs(tax_text: str, expected: Decimal) -> bool:
    try:
        return parse_percent(tax_text) != expected
    except ValueError:
        return False        # the tax field reports its own problem


def describe_errors(errors: dict[str, str]) -> str:
    """One line naming each problem, for a cell or a new row that has no room beside the field."""
    return "; ".join(f"{FIELD_LABELS.get(name, name)}: {problem}" for name, problem in errors.items())


def edit_cell(
    job: Job, jobs: list[Job], field: str, value: str
) -> tuple[Job | None, str]:
    """Change one field of a job: (new job, "") or (None, problem).

    Goes through the same checks as the add row. Changing the tax rate also
    moves the take-home rate (and the other way round).
    """
    if field not in FORM_FIELDS:
        return None, "that column cannot be edited"
    values = form_values_for(job)
    values[field] = value
    if field == "tax_percent":
        values["take_home_percent"] = ""
    elif field == "take_home_percent":
        values["tax_percent"] = ""
    updated, errors, _ = check_form(values, jobs, job.id)
    if updated is None:
        return None, errors.get(field) or describe_errors(errors)
    return updated, ""
