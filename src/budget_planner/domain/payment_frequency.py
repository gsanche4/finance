from datetime import date
from enum import Enum
from dateutil.relativedelta import relativedelta


class PaymentFrequency(Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"      # every 14 days
    MONTHLY = "monthly"
    YEARLY = "yearly"
    ONCE = "once"

    @property
    def repeats(self) -> bool:
        return self is not PaymentFrequency.ONCE

    @property
    def step(self) -> relativedelta:
        if not self.repeats:
            raise ValueError("a one-time expense has no repeat step")
        return _STEPS[self]

    def whole_periods_between(self, start: date, day: date) -> int:
        """How many whole periods fit between `start` and `day`.

        Exactly the count of due dates that fit: with n = this, the n-th due
        date (start + step * n) is on or before `day` and the next one is
        after it. It is 0 when `day` is not after `start`. This lets a
        schedule jump straight to a date instead of counting up from the
        start.
        """
        if day <= start or not self.repeats:
            return 0
        if self is PaymentFrequency.DAILY:
            return (day - start).days
        if self is PaymentFrequency.WEEKLY:
            return (day - start).days // 7
        if self is PaymentFrequency.BIWEEKLY:
            return (day - start).days // 14
        gap = relativedelta(day, start)
        if self is PaymentFrequency.MONTHLY:
            return gap.years * 12 + gap.months
        return gap.years


_STEPS = {
    PaymentFrequency.DAILY: relativedelta(days=1),
    PaymentFrequency.WEEKLY: relativedelta(weeks=1),
    PaymentFrequency.BIWEEKLY: relativedelta(weeks=2),
    PaymentFrequency.MONTHLY: relativedelta(months=1),
    PaymentFrequency.YEARLY: relativedelta(years=1),
}
