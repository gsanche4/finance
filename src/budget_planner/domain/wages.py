from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.shift import Shift

_CENT = Decimal("0.01")


def _to_money(amount: Decimal) -> Money:
    return Money(amount.quantize(_CENT, rounding=ROUND_HALF_UP))


def gross_pay(job: Job, paid_minutes: int) -> Money:
    """Hourly rate times the time worked, rounded to the cent once.

    Zero for a salaried job: its pay does not depend on the time worked.
    """
    if job.is_salaried:
        return Money.zero()
    return _to_money(job.hourly_rate.amount * paid_minutes / 60)


def take_home_pay(job: Job, gross: Money) -> Money:
    """What is left of `gross` after the job's estimated tax."""
    return _to_money(gross.amount * job.take_home_percent / 100)


def salary_pay(job: Job, date_range: DateRange) -> Money:
    """One check of a salaried job, rounded to the cent once."""
    share = Decimal(job.employed_days(date_range)) / date_range.days
    return _to_money(job.annual_salary.amount / job.frequency.checks_per_year * share)


@dataclass(frozen=True)
class PeriodPay:
    """What one check is expected to be, worked out from shifts."""

    check_date: date
    date_range: DateRange
    shifts: tuple[Shift, ...]
    paid_minutes: int
    gross: Money
    take_home: Money

    @property
    def paid_hours(self) -> Decimal:
        return Decimal(self.paid_minutes) / 60


def shifts_in_period(job: Job, shifts: list[Shift], date_range: DateRange) -> list[Shift]:
    """This job's shifts that start inside the range, in time order.

    Shifts after the job's last day are left out.
    """
    return sorted(
        (
            s for s in shifts
            if s.job_id == job.id and date_range.contains(s.day) and job.works_on(s.day)
        ),
        key=lambda s: (s.day, s.start),
    )


def period_pay(job: Job, shifts: list[Shift], check_date: date) -> PeriodPay:
    """The pay of the check arriving on `check_date`.

    Hourly: the shifts in its pay period. Salaried: the year's salary split
    over its checks, less any days of the period after the job's last day.
    """
    date_range = job.pay_period(check_date)
    in_period = [] if job.is_salaried else shifts_in_period(job, shifts, date_range)
    minutes = sum(shift.paid_minutes for shift in in_period)
    gross = salary_pay(job, date_range) if job.is_salaried else gross_pay(job, minutes)
    return PeriodPay(
        check_date=check_date,
        date_range=date_range,
        shifts=tuple(in_period),
        paid_minutes=minutes,
        gross=gross,
        take_home=take_home_pay(job, gross),
    )
