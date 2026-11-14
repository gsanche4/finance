from dataclasses import dataclass
from datetime import date
from dateutil.relativedelta import relativedelta


@dataclass(frozen=True)
class DateRange:
    """The days from `start` up to, but not including, `end`.

    Half-open, so a range that ends where the next one starts never counts
    a day twice: a pay window from one check date to the next is
    DateRange(check, next_check).
    """

    start: date
    end: date

    def __post_init__(self):
        if self.end < self.start:
            raise ValueError("a date range cannot end before it starts")

    @classmethod
    def month(cls, year: int, month: int) -> "DateRange":
        start = date(year, month, 1)
        return cls(start, start + relativedelta(months=1))

    @classmethod
    def months_from(cls, start: date, months: int) -> "DateRange":
        """`months` calendar months starting on `start`."""
        return cls(start, start + relativedelta(months=months))

    @property
    def days(self) -> int:
        return (self.end - self.start).days

    @property
    def is_calendar_month(self) -> bool:
        return (
            self.start.day == 1
            and self.end == self.start + relativedelta(months=1)
        )

    def calendar_months(self) -> list["DateRange"]:
        """The range cut at month boundaries, in order.

        The first and last pieces are partial when the range does not start
        on the 1st or end on a 1st.
        """
        pieces = []
        current = self.start
        while current < self.end:
            next_month = current.replace(day=1) + relativedelta(months=1)
            piece_end = min(next_month, self.end)
            pieces.append(DateRange(current, piece_end))
            current = piece_end
        return pieces

    def contains(self, day: date) -> bool:
        return self.start <= day < self.end
