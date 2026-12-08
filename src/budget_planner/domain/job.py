from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from budget_planner.domain.business_days import business_day_on_or_before
from budget_planner.domain.date_range import DateRange
from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import (
    DEFAULT_PAY_DAYS,
    EveryFewDays,
    PayDay,
    PayFrequency,
    TwiceMonthly,
)

# A Friday check usually pays for work through the Saturday before it.
DEFAULT_DAYS_TO_CHECK = 6


class JobRuleError(ValueError):
    """A rule a job breaks; `field` names the setting at fault, so a form can point at it."""

    def __init__(self, field_name: str, message: str):
        super().__init__(message)
        self.field = field_name


@dataclass(eq=False)
class Job:
    """A job: what it pays, and the employer's own pay calendar.

    It pays either by the hour (`hourly_rate`, worked out from shifts) or a
    salary (`annual_salary`, split evenly over the year's checks). Exactly one
    of the two is set.

    Weekly and every-two-weeks jobs are paid every 7 or 14 days from
    `first_check_date`, each check for the period that ended
    `days_from_period_end_to_check` days earlier: with a Friday check and the
    default 6, the period's last day is the Saturday before. Twice-a-month jobs
    use their two `pay_days` instead. A payday on a weekend or a Federal
    Reserve holiday moves to the business day before.

    `tax_percent` is the share taken out of each check (10 means you keep
    90%). It is an estimate, 0 by default.

    `estimated_hours` is what you expect to work in a pay period, used to
    estimate a pay period that has no shifts yet. Blank (None) means "use my
    average of recent finished periods".

    `end_date` is the last day you work this job (inclusive, like an expense's
    end date). Blank (None) means it is ongoing. Nothing is expected for work
    after it.
    """

    name: str
    hourly_rate: Money | None
    first_check_date: date
    frequency: PayFrequency = PayFrequency.BIWEEKLY
    days_from_period_end_to_check: int = DEFAULT_DAYS_TO_CHECK
    unpaid_meal_minutes: int = 0
    tax_percent: Decimal = Decimal("0")
    estimated_hours: Decimal | None = None
    end_date: date | None = None
    annual_salary: Money | None = None
    pay_days: tuple[PayDay, ...] = DEFAULT_PAY_DAYS
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self):
        self.name = self.name.strip()
        if not self.name:
            raise JobRuleError("name", "job name must not be blank")
        if (self.hourly_rate is None) == (self.annual_salary is None):
            raise JobRuleError("hourly_rate", "a job has either an hourly rate or an annual salary")
        if self.hourly_rate is not None and self.hourly_rate.amount <= 0:
            raise JobRuleError("hourly_rate", "an hourly rate must be more than zero")
        if self.annual_salary is not None and self.annual_salary.amount <= 0:
            raise JobRuleError("annual_salary", "a salary must be more than zero")
        if not isinstance(self.frequency, PayFrequency):
            raise JobRuleError("frequency", "a job is paid weekly, biweekly or twice a month")
        if self.frequency is PayFrequency.SEMIMONTHLY:
            problem = TwiceMonthly.problem_with(self.pay_days)
            if problem:
                raise JobRuleError("pay_days", problem)
        elif not 0 <= self.days_from_period_end_to_check < self.frequency.step_days:
            raise JobRuleError(
                "days_from_period_end_to_check",
                "days from the end of the pay period to the check must be "
                f"between 0 and {self.frequency.step_days - 1}",
            )
        if self.unpaid_meal_minutes < 0:
            raise JobRuleError("unpaid_meal_minutes", "unpaid meal minutes cannot be negative")
        if not Decimal("0") <= self.tax_percent < Decimal("100"):
            raise JobRuleError("tax_percent", "tax percent must be at least 0 and below 100")
        if self.estimated_hours is not None and not (
            0 < self.estimated_hours <= self.longest_period_days * 24
        ):
            raise JobRuleError(
                "estimated_hours",
                "estimated hours must be more than 0 and fit inside a pay period",
            )
        if self.end_date is not None and self.end_date < self.period(0).start:
            raise JobRuleError("end_date", "the last day cannot be before the first pay period")

    # A job is the same job while its id is the same, even if edited.
    def __eq__(self, other):
        if not isinstance(other, Job):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)

    @property
    def is_salaried(self) -> bool:
        return self.annual_salary is not None

    @property
    def take_home_percent(self) -> Decimal:
        return Decimal("100") - self.tax_percent

    @property
    def calendar(self) -> EveryFewDays | TwiceMonthly:
        if self.frequency is PayFrequency.SEMIMONTHLY:
            return TwiceMonthly(self.first_check_date, self.pay_days)
        return EveryFewDays(
            self.first_check_date, self.frequency.step_days, self.days_from_period_end_to_check
        )

    @property
    def longest_period_days(self) -> int:
        if self.frequency is not PayFrequency.SEMIMONTHLY:
            return self.frequency.step_days
        pay_calendar = self.calendar
        return max(pay_calendar.period(n).days for n in range(24))

    def works_on(self, day: date) -> bool:
        """False after the job's last day."""
        return self.end_date is None or day <= self.end_date

    def employed_days(self, period: DateRange) -> int:
        """How many days of a pay period fall on or before the last day."""
        if self.end_date is None:
            return period.days
        return max(0, min(period.days, (self.end_date - period.start).days + 1))

    def check_date(self, n: int) -> date:
        """The day the n-th check arrives; the first one is n = 0."""
        return business_day_on_or_before(self.calendar.nominal_check(n))

    def period(self, n: int) -> DateRange:
        """The days of work the n-th check pays for (the end day is not included)."""
        return self.calendar.period(n)

    def check_number(self, check_date: date) -> int:
        """Which check arrives on `check_date`; ValueError if none does."""
        near = self.calendar.period_number(check_date)
        for n in range(max(0, near - 4), near + 3):
            if self.check_date(n) == check_date:
                return n
        raise ValueError(f"{self.name} has no check on {check_date.isoformat()}")

    def pay_period(self, check_date: date) -> DateRange:
        """The days of work the check arriving on `check_date` pays for."""
        return self.period(self.check_number(check_date))

    def check_date_for(self, day: date) -> date | None:
        """The check date that pays for work done on `day`.

        None for a day before the first pay period (the job's first check
        is the earliest one).
        """
        n = self.calendar.period_number(day)
        return self.check_date(n) if n >= 0 else None

    def check_dates_between(self, date_range: DateRange) -> list[date]:
        """Every check date inside the range, in order."""
        dates = []
        n = max(0, self.calendar.period_number(date_range.start) - 4)
        while self.check_date(n) < date_range.end:
            if date_range.contains(self.check_date(n)):
                dates.append(self.check_date(n))
            n += 1
        return dates
