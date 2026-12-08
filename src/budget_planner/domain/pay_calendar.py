"""When an employer pays, and which days of work each check covers.

Check number 0 is a job's first check. Each calendar answers two questions for
check `n`: the payday as scheduled (`nominal_check`, before weekends and
holidays move it) and the pay period it covers (`period`, end day not
included). Periods touch each other, so every day belongs to exactly one.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum

from budget_planner.domain.date_range import DateRange

# As a day of the month, 31 always means "the last day".
LAST_DAY = 31


class PayFrequency(Enum):
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    SEMIMONTHLY = "semimonthly"

    @property
    def checks_per_year(self) -> int:
        return {"weekly": 52, "biweekly": 26, "semimonthly": 24}[self.value]

    @property
    def step_days(self) -> int | None:
        """The days between checks; None when it depends on the month."""
        return {"weekly": 7, "biweekly": 14, "semimonthly": None}[self.value]


@dataclass(frozen=True)
class PayDay:
    """One of the two monthly paydays: paid on `pay_day`, for work through `through_day`.

    The work is through the latest `through_day` that is not after the payday,
    so "paid on the 1st through the 31st" means through the end of last month.
    """

    pay_day: int
    through_day: int


# Paid on the 15th for the 1st-15th, and on the last day for the rest of the month.
DEFAULT_PAY_DAYS = (PayDay(15, 15), PayDay(LAST_DAY, LAST_DAY))


@dataclass(frozen=True)
class EveryFewDays:
    """Weekly or every two weeks: `lag` days pass from a period's last day to its check."""

    first_check_date: date
    step_days: int
    lag: int

    def nominal_check(self, n: int) -> date:
        return self.first_check_date + timedelta(days=self.step_days * n)

    def period(self, n: int) -> DateRange:
        end = self.nominal_check(n) - timedelta(days=self.lag - 1)
        return DateRange(end - timedelta(days=self.step_days), end)

    def period_number(self, day: date) -> int:
        """Which check covers work on `day` (negative before the first period)."""
        return (day - self.period(0).start).days // self.step_days


def _day_of_month(month_index: int, day: int) -> date:
    """Day `day` of a month counted as year * 12 + month - 1, clamped to its length."""
    year, month = divmod(month_index, 12)
    return date(year, month + 1, min(day, calendar.monthrange(year, month + 1)[1]))


class TwiceMonthly:
    """Two paydays a month, on days the employer chooses."""

    # How far a payday moved off a weekend or holiday can sit from the scheduled one.
    _MOVED_BY = timedelta(days=4)

    def __init__(self, first_check_date: date, pay_days: tuple[PayDay, PayDay]):
        self.pay_days = tuple(sorted(pay_days, key=lambda p: p.pay_day))
        month = first_check_date.year * 12 + first_check_date.month - 1
        self._base_month = month - 1
        # Check 0 is the first scheduled payday that `first_check_date` can be.
        offset = 0
        while self._pay_date(offset) < first_check_date - self._MOVED_BY:
            offset += 1
        self._offset = offset

    def _slot(self, event: int) -> tuple[int, PayDay]:
        months, which = divmod(event, 2)
        return self._base_month + months, self.pay_days[which]

    def _pay_date(self, event: int) -> date:
        month, slot = self._slot(event)
        return _day_of_month(month, slot.pay_day)

    def _last_day_covered(self, event: int) -> date:
        month, slot = self._slot(event)
        covered = _day_of_month(month, slot.through_day)
        if covered > _day_of_month(month, slot.pay_day):
            covered = _day_of_month(month - 1, slot.through_day)
        return covered

    def nominal_check(self, n: int) -> date:
        return self._pay_date(self._offset + n)

    def period(self, n: int) -> DateRange:
        event = self._offset + n
        return DateRange(
            self._last_day_covered(event - 1) + timedelta(days=1),
            self._last_day_covered(event) + timedelta(days=1),
        )

    def period_number(self, day: date) -> int:
        month = day.year * 12 + day.month - 1
        n = (month - self._base_month) * 2 - self._offset
        while self._last_day_covered(self._offset + n - 1) >= day:
            n -= 1
        while self._last_day_covered(self._offset + n) < day:
            n += 1
        return n

    @staticmethod
    def problem_with(pay_days: tuple[PayDay, ...]) -> str | None:
        """Why these two paydays cannot make a schedule, or None when they can."""
        if len(pay_days) != 2:
            return "twice a month needs two paydays"
        if any(not 1 <= d <= LAST_DAY for p in pay_days for d in (p.pay_day, p.through_day)):
            return "days of the month go from 1 to 31"
        first, second = (p.pay_day for p in pay_days)
        apart = abs(first - second)
        if min(apart, LAST_DAY - apart) < 7:
            return "the two paydays must be at least a week apart"
        trial = TwiceMonthly(date(2027, 1, 1), pay_days)
        ends = [trial._last_day_covered(event) for event in range(100)]    # four years
        if any(later <= earlier for earlier, later in zip(ends, ends[1:])):
            return "each check must cover a later stretch of work than the one before"
        return None
