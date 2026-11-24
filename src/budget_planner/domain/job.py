from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency

# How often an employer can pay: every 7 or every 14 days.
PAY_FREQUENCIES = (PaymentFrequency.WEEKLY, PaymentFrequency.BIWEEKLY)

# A Friday check usually pays for work through the Saturday before it.
DEFAULT_DAYS_TO_CHECK = 6


@dataclass(eq=False)
class Job:
    """An hourly job: the rate, and the employer's own pay calendar.

    Check dates are `first_check_date + n * step`. Each check pays for the
    pay period that ended `days_from_period_end_to_check` days earlier: with
    a Friday check and the default 6, the period's last day is the Saturday
    before. Pay periods are the same length as the pay frequency and touch
    each other, so every day belongs to exactly one period.

    `tax_percent` is the share taken out of each check (10 means you keep
    90%). It is an estimate, 0 by default.

    `estimated_hours` is what you expect to work in a pay period, used to
    estimate a pay period that has no shifts yet. Blank (None) means "use my
    average of recent finished periods".
    """

    name: str
    hourly_rate: Money
    first_check_date: date
    frequency: PaymentFrequency = PaymentFrequency.BIWEEKLY
    days_from_period_end_to_check: int = DEFAULT_DAYS_TO_CHECK
    unpaid_meal_minutes: int = 0
    tax_percent: Decimal = Decimal("0")
    estimated_hours: Decimal | None = None
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self):
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("job name must not be blank")
        if self.hourly_rate.amount <= 0:
            raise ValueError("an hourly rate must be more than zero")
        if self.frequency not in PAY_FREQUENCIES:
            raise ValueError("a job is paid weekly or biweekly")
        if not 0 <= self.days_from_period_end_to_check < self.step_days:
            raise ValueError(
                "days from the end of the pay period to the check must be "
                f"between 0 and {self.step_days - 1}"
            )
        if self.unpaid_meal_minutes < 0:
            raise ValueError("unpaid meal minutes cannot be negative")
        if not Decimal("0") <= self.tax_percent < Decimal("100"):
            raise ValueError("tax percent must be at least 0 and below 100")
        if self.estimated_hours is not None and not (
            0 < self.estimated_hours <= self.step_days * 24
        ):
            raise ValueError(
                "estimated hours must be more than 0 and fit inside a pay period"
            )

    # A job is the same job while its id is the same, even if edited.
    def __eq__(self, other):
        if not isinstance(other, Job):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)

    @property
    def step_days(self) -> int:
        return self.frequency.step.days

    @property
    def take_home_percent(self) -> Decimal:
        return Decimal("100") - self.tax_percent

    def check_date(self, n: int) -> date:
        """The n-th check date; the first one is n = 0."""
        return self.first_check_date + timedelta(days=self.step_days * n)

    def pay_period(self, check_date: date) -> DateRange:
        """The days of work a check pays for (the end day is not included)."""
        end = check_date - timedelta(days=self.days_from_period_end_to_check - 1)
        return DateRange(end - timedelta(days=self.step_days), end)

    def check_date_for(self, day: date) -> date | None:
        """The check date that pays for work done on `day`.

        None for a day before the first pay period (the job's first check
        is the earliest one).
        """
        first_period = self.pay_period(self.first_check_date)
        n = (day - first_period.start).days // self.step_days
        if n < 0:
            return None
        return self.check_date(n)

    def check_dates_between(self, date_range: DateRange) -> list[date]:
        """Every check date inside the range, in order."""
        dates = []
        n = max(0, (date_range.start - self.first_check_date).days // self.step_days)
        while self.check_date(n) < date_range.end:
            if date_range.contains(self.check_date(n)):
                dates.append(self.check_date(n))
            n += 1
        return dates
