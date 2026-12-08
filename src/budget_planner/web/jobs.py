"""What the Jobs pages show and accept (no Flask in here)."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4

from budget_planner.domain.job import DEFAULT_DAYS_TO_CHECK, Job, JobRuleError
from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import DEFAULT_PAY_DAYS, LAST_DAY, PayDay, PayFrequency
from budget_planner.storage.csv_io import (
    parse_optional_date,
    parse_required_date,
    parse_required_text,
)
from budget_planner.storage.job_csv import (
    ensure_job_name_is_free,
    hours_text,
    job_to_row,
    parse_optional_hours,
    parse_pay_frequency,
    parse_percent,
    parse_whole_number,
)

PAY_TYPES = ("hourly", "salary")
SCHEDULE_FIELDS = ("pay_day_1", "through_day_1", "pay_day_2", "through_day_2")
FORM_FIELDS = (
    "name", "pay_type", "hourly_rate", "annual_salary", "frequency",
    "first_check_date", "period_start", "period_end", *SCHEDULE_FIELDS,
    "unpaid_meal_minutes", "tax_percent", "estimated_hours", "end_date",
)
# What can be changed by clicking it in the table; the rest is on the Edit page.
CELL_FIELDS = (
    "name", "hourly_rate", "annual_salary", "tax_percent", "estimated_hours", "end_date",
)
FIELD_LABELS = {
    "name": "Job", "pay_type": "Paid by", "hourly_rate": "Hourly rate",
    "annual_salary": "Annual salary", "frequency": "How often",
    "first_check_date": "Pay date", "period_start": "Pay period begins",
    "period_end": "Pay period ends", "pay_day_1": "Twice-a-month paydays",
    "unpaid_meal_minutes": "Unpaid meal", "tax_percent": "Tax",
    "estimated_hours": "Est. hours", "end_date": "Last day",
}
FREQUENCY_LABELS = {
    PayFrequency.WEEKLY: "Every week",
    PayFrequency.BIWEEKLY: "Every 2 weeks",
    PayFrequency.SEMIMONTHLY: "Twice a month",
}
# Where a rule the Job refuses is shown, when its name is not a form field.
_RULE_FIELDS = {"pay_days": "pay_day_1", "days_from_period_end_to_check": "first_check_date"}


def blank_form_values() -> dict[str, str]:
    values = {name: "" for name in FORM_FIELDS}
    values.update(pay_type="hourly", frequency="biweekly", unpaid_meal_minutes="0")
    values.update(_schedule_values(DEFAULT_PAY_DAYS))
    return values


def _schedule_values(pay_days) -> dict[str, str]:
    first, second = pay_days
    days = (first.pay_day, first.through_day, second.pay_day, second.through_day)
    return {name: str(day) for name, day in zip(SCHEDULE_FIELDS, days)}


def percent_text(percent: Decimal) -> str:
    """10 -> "10", 12.50 -> "12.5" (no trailing zeros)."""
    return format(percent.normalize(), "f")


def _day_name(day: int) -> str:
    if day == LAST_DAY:
        return "last day"
    suffix = "th" if 10 <= day % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{suffix}"


DAY_CHOICES = [(str(n), _day_name(n)) for n in range(1, LAST_DAY)] + [(str(LAST_DAY), "Last day")]


@dataclass(frozen=True)
class JobRow:
    job: Job
    today: date | None = None

    @property
    def pay_field(self) -> str:
        return "annual_salary" if self.job.is_salaried else "hourly_rate"

    @property
    def pay_amount(self) -> Money:
        return self.job.annual_salary if self.job.is_salaried else self.job.hourly_rate

    @property
    def pay_unit(self) -> str:
        return "/ yr" if self.job.is_salaried else "/ hr"

    @property
    def frequency_label(self) -> str:
        return FREQUENCY_LABELS[self.job.frequency]

    @property
    def schedule_text(self) -> str:
        """How paydays line up with the work they cover."""
        job = self.job
        if job.frequency is PayFrequency.SEMIMONTHLY:
            paid = " and ".join(_day_name(p.pay_day) for p in job.pay_days)
            if all(p.pay_day == p.through_day for p in job.pay_days):
                return f"Paid on the {paid}"
            ends = " and ".join(_day_name(p.through_day) for p in job.pay_days)
            return f"Paid on the {paid}; periods end the {ends}"
        last_day = job.period(0).end - timedelta(days=1)
        days = job.days_from_period_end_to_check
        return f"Periods end {last_day:%a}, {days} day{'s' if days != 1 else ''} before payday"

    @property
    def next_check(self) -> date | None:
        """The next payday from today (the first one when no today is given); None once ended."""
        job = self.job
        n = 0
        if self.today is not None:
            n = max(0, job.calendar.period_number(self.today) - 3)
            while job.check_date(n) < self.today:
                n += 1
        return job.check_date(n) if job.employed_days(job.period(n)) else None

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


def job_rows(jobs: list[Job], today: date | None = None) -> list[JobRow]:
    return [JobRow(job, today) for job in sorted(jobs, key=lambda j: j.name.casefold())]


def form_values_for(job: Job) -> dict[str, str]:
    row = job_to_row(job)
    values = blank_form_values()
    values.update({name: row[name] for name in FORM_FIELDS if name in row})
    values["pay_type"] = "salary" if job.is_salaried else "hourly"
    if job.frequency is PayFrequency.SEMIMONTHLY:
        values.update(_schedule_values(job.pay_days))
    else:
        first = job.period(0)
        values["period_start"] = first.start.isoformat()
        values["period_end"] = (first.end - timedelta(days=1)).isoformat()
    values["tax_percent"] = percent_text(job.tax_percent)
    values["estimated_hours"] = hours_text(job.estimated_hours)
    return values


def _parse(values, errors, name, parse):
    """The parsed value of one field, or None after noting what is wrong with it."""
    try:
        return parse(values[name])
    except (ValueError, InvalidOperation) as error:
        errors[name] = str(error)
        return None


def _lag_from_first_period(values, errors, frequency: PayFrequency) -> int:
    """Days from the first pay period's last day to its check, from the three dates typed."""
    start = _parse(values, errors, "period_start", parse_required_date)
    end = _parse(values, errors, "period_end", parse_required_date)
    check = _parse(values, errors, "first_check_date", parse_required_date)
    step = frequency.step_days
    if start is None or end is None:
        return DEFAULT_DAYS_TO_CHECK
    expected_end = start + timedelta(days=step - 1)
    if end != expected_end:
        length = "one-week" if step == 7 else "two-week"
        errors["period_end"] = (
            f"a {length} pay period starting {start:%m/%d/%y} ends {expected_end:%m/%d/%y}"
        )
    elif check is not None:
        lag = (check - end).days
        if 0 <= lag < step:
            return lag
        errors["first_check_date"] = (
            f"the pay date must be from the period's last day to {step - 1} days after it"
        )
    return DEFAULT_DAYS_TO_CHECK


def check_form(
    form: Mapping[str, str], jobs: list[Job], job_id: UUID | None = None
) -> tuple[Job | None, dict[str, str], dict[str, str]]:
    """Turn submitted text into a Job: (job, errors, values).

    `job` is None when something is wrong; `errors` maps each field to its
    message and `values` is the text to show again. Fields that do not apply to
    the chosen kind of pay or schedule are ignored.
    """
    values = {name: form.get(name, "").strip() for name in FORM_FIELDS}
    values["tax_percent"] = values["tax_percent"].removesuffix("%").strip()
    for name, default in blank_form_values().items():
        if default:
            values[name] = values[name] or default
    errors: dict[str, str] = {}

    fields = {
        "name": _parse(values, errors, "name", parse_required_text),
        "tax_percent": (
            _parse(values, errors, "tax_percent", _tax)
            if values["tax_percent"] else Decimal("0")
        ),
        "end_date": _parse(values, errors, "end_date", parse_optional_date),
        "hourly_rate": None,
    }
    if values["pay_type"] not in PAY_TYPES:
        errors["pay_type"] = "choose hourly or salary"
    elif values["pay_type"] == "salary":
        fields["annual_salary"] = _parse(values, errors, "annual_salary", _salary)
    else:
        fields["hourly_rate"] = _parse(values, errors, "hourly_rate", _rate)
        fields["unpaid_meal_minutes"] = _parse(values, errors, "unpaid_meal_minutes", _meal)
        fields["estimated_hours"] = _parse(values, errors, "estimated_hours", parse_optional_hours)

    frequency = _parse(values, errors, "frequency", parse_pay_frequency)
    fields["frequency"] = frequency
    if frequency is PayFrequency.SEMIMONTHLY:
        fields["first_check_date"] = _parse(values, errors, "first_check_date", parse_required_date)
        days = [_parse(values, errors, name, parse_whole_number) for name in SCHEDULE_FIELDS]
        if None not in days:
            fields["pay_days"] = (PayDay(days[0], days[1]), PayDay(days[2], days[3]))
    elif frequency is not None:
        fields["days_from_period_end_to_check"] = _lag_from_first_period(values, errors, frequency)
        if "first_check_date" not in errors:
            fields["first_check_date"] = parse_required_date(values["first_check_date"])
    if errors:
        return None, errors, values

    try:
        job = Job(id=job_id or uuid4(), **fields)
    except JobRuleError as error:
        return None, {_RULE_FIELDS.get(error.field, error.field): str(error)}, values
    try:
        ensure_job_name_is_free(jobs, job)
    except ValueError as error:
        return None, {"name": str(error)}, values
    return job, {}, values


# Single-field limits are checked while parsing, so every bad box is reported at once.
def _salary(text: str) -> Money:
    """A yearly salary above zero; "$65,000" is welcome."""
    salary = Money.from_str(text.replace("$", "").replace(",", ""))
    if salary.amount <= 0:
        raise ValueError("a salary must be more than zero")
    return salary


def _rate(text: str) -> Money:
    rate = Money.from_str(text)
    if rate.amount <= 0:
        raise ValueError("an hourly rate must be more than zero")
    return rate


def _tax(text: str) -> Decimal:
    percent = parse_percent(text)
    if not Decimal("0") <= percent < Decimal("100"):
        raise ValueError("tax percent must be at least 0 and below 100")
    return percent


def _meal(text: str) -> int:
    minutes = parse_whole_number(text)
    if minutes < 0:
        raise ValueError("unpaid meal minutes cannot be negative")
    return minutes


def describe_errors(errors: dict[str, str]) -> str:
    """One line naming each problem, for a cell that has no room beside the field."""
    return "; ".join(f"{FIELD_LABELS.get(name, name)}: {problem}" for name, problem in errors.items())


def edit_cell(job: Job, jobs: list[Job], field: str, value: str) -> tuple[Job | None, str]:
    """Change one field of a job: (new job, "") or (None, problem).

    Goes through the same checks as the form.
    """
    if field not in CELL_FIELDS:
        return None, "that column cannot be edited"
    values = form_values_for(job)
    values[field] = value
    updated, errors, _ = check_form(values, jobs, job.id)
    if updated is None:
        return None, errors.get(field) or describe_errors(errors)
    return updated, ""
