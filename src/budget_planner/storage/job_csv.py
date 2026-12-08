from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import UUID

from budget_planner.domain.job import DEFAULT_DAYS_TO_CHECK, Job
from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import DEFAULT_PAY_DAYS, PayDay, PayFrequency
from budget_planner.storage.csv_io import (
    cell,
    line_error,
    parse_field,
    parse_optional_date,
    parse_required_date,
    read_rows,
    write_rows,
)
from budget_planner.storage.entity_list import added, removed, replaced

JOB_REQUIRED_COLUMNS = (
    "id", "name", "hourly_rate", "first_check_date", "frequency",
    "days_from_period_end_to_check", "unpaid_meal_minutes", "tax_percent",
)
# These came later: old files without them still load, and the next save adds them.
JOB_COLUMNS = (*JOB_REQUIRED_COLUMNS, "estimated_hours", "end_date", "annual_salary", "twice_monthly")


def parse_percent(value: str) -> Decimal:
    try:
        return Decimal(value)
    except InvalidOperation:
        raise ValueError(f"not a valid percent: {value!r}") from None


def parse_optional_hours(value: str) -> Decimal | None:
    """Hours as a number; blank means "not set"."""
    if not value:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        raise ValueError(f"not a valid number of hours: {value!r}") from None


def hours_text(hours: Decimal | None) -> str:
    """60 -> "60", 62.50 -> "62.5", None -> "" (no trailing zeros)."""
    return "" if hours is None else format(hours.normalize(), "f")


def parse_whole_number(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise ValueError(f"not a whole number: {value!r}") from None


def parse_pay_frequency(value: str) -> PayFrequency:
    try:
        return PayFrequency(value.strip().lower())
    except ValueError:
        choices = ", ".join(f.value for f in PayFrequency)
        raise ValueError(f"not a way a job can pay: {value!r} (use {choices})") from None


def parse_optional_money(value: str) -> Money | None:
    return Money.from_str(value) if value else None


def parse_pay_days(value: str) -> tuple[PayDay, ...]:
    """"15:15 31:31" is two paydays, each "paid on:work through". Blank means the usual ones."""
    if not value:
        return DEFAULT_PAY_DAYS
    try:
        return tuple(PayDay(*(int(day) for day in pair.split(":", 1))) for pair in value.split())
    except (ValueError, TypeError):
        raise ValueError(f"not twice-a-month paydays: {value!r}") from None


def pay_days_text(pay_days: tuple[PayDay, ...]) -> str:
    return " ".join(f"{p.pay_day}:{p.through_day}" for p in pay_days)


def ensure_job_name_is_free(jobs: list[Job], job: Job) -> None:
    """Raise ValueError if another job has this name (ignoring case)."""
    for other in jobs:
        if other.id != job.id and other.name.casefold() == job.name.casefold():
            raise ValueError(f"a job named {other.name!r} already exists")


def parse_job_row(row: dict) -> Job:
    """A job from a row. The last four columns may be blank (defaults apply)."""
    return Job(
        id=parse_field(row, "id", UUID),
        name=cell(row, "name"),
        hourly_rate=parse_field(row, "hourly_rate", parse_optional_money),
        first_check_date=parse_field(row, "first_check_date", parse_required_date),
        frequency=parse_field(row, "frequency", parse_pay_frequency),
        days_from_period_end_to_check=(
            parse_field(row, "days_from_period_end_to_check", parse_whole_number)
            if cell(row, "days_from_period_end_to_check")
            else DEFAULT_DAYS_TO_CHECK
        ),
        unpaid_meal_minutes=(
            parse_field(row, "unpaid_meal_minutes", parse_whole_number)
            if cell(row, "unpaid_meal_minutes")
            else 0
        ),
        tax_percent=(
            parse_field(row, "tax_percent", parse_percent)
            if cell(row, "tax_percent")
            else Decimal("0")
        ),
        estimated_hours=parse_field(row, "estimated_hours", parse_optional_hours),
        end_date=parse_field(row, "end_date", parse_optional_date),
        annual_salary=parse_field(row, "annual_salary", parse_optional_money),
        pay_days=parse_field(row, "twice_monthly", parse_pay_days),
    )


def job_to_row(job: Job) -> dict[str, str]:
    return {
        "id": str(job.id),
        "name": job.name,
        "hourly_rate": "" if job.hourly_rate is None else format(job.hourly_rate, "f"),
        "first_check_date": job.first_check_date.isoformat(),
        "frequency": job.frequency.value,
        "days_from_period_end_to_check": str(job.days_from_period_end_to_check),
        "unpaid_meal_minutes": str(job.unpaid_meal_minutes),
        "tax_percent": format(job.tax_percent, "f"),
        "estimated_hours": hours_text(job.estimated_hours),
        "end_date": job.end_date.isoformat() if job.end_date else "",
        "annual_salary": "" if job.annual_salary is None else format(job.annual_salary, "f"),
        "twice_monthly": (
            pay_days_text(job.pay_days) if job.frequency is PayFrequency.SEMIMONTHLY else ""
        ),
    }


def load_jobs(csv_path) -> list[Job]:
    """The saved jobs. A missing file just means no jobs yet."""
    if not Path(csv_path).exists():
        return []

    jobs = []
    seen_ids = set()
    seen_names = set()
    for line_number, row in read_rows(csv_path, JOB_REQUIRED_COLUMNS):
        try:
            job = parse_job_row(row)
        except ValueError as error:
            raise line_error(csv_path, line_number, error) from error
        if job.id in seen_ids:
            raise line_error(csv_path, line_number, f"duplicate id {job.id}")
        if job.name.casefold() in seen_names:
            raise line_error(
                csv_path, line_number, f"duplicate name {job.name!r}"
            )
        seen_ids.add(job.id)
        seen_names.add(job.name.casefold())
        jobs.append(job)
    return jobs


def save_jobs(csv_path, jobs: list[Job]) -> None:
    write_rows(csv_path, JOB_COLUMNS, (job_to_row(job) for job in jobs))


def add_job(csv_path, job: Job) -> None:
    jobs = load_jobs(csv_path)
    ensure_job_name_is_free(jobs, job)
    save_jobs(csv_path, added(jobs, job, "job"))


def update_job(csv_path, job: Job) -> None:
    """Replace the saved job that has the same id."""
    jobs = load_jobs(csv_path)
    ensure_job_name_is_free(jobs, job)
    save_jobs(csv_path, replaced(jobs, job, "job"))


def delete_job(csv_path, job_id: UUID) -> None:
    """Remove the job. Its shifts must be dealt with first (see shift_csv)."""
    jobs = load_jobs(csv_path)
    save_jobs(csv_path, removed(jobs, job_id, "job"))
