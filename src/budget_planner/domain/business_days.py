"""Which days a bank pays on: not weekends, not Federal Reserve holidays.

The holidays are worked out from their rules, so there is no list to keep up
to date. As the Federal Reserve observes them: one on a Sunday moves to the
Monday; one on a Saturday is not moved (banks are open the Friday before).
"""

from datetime import date, timedelta

MONDAY, THURSDAY, SATURDAY, SUNDAY = 0, 3, 5, 6


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """The n-th (1 = first) such weekday of a month."""
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    """The last such weekday of a month (any month but December)."""
    last = date(year, month + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def federal_reserve_holidays(year: int) -> set[date]:
    """The weekdays of `year` on which the Federal Reserve is closed."""
    fixed = (
        date(year, 1, 1),       # New Year's Day
        date(year, 6, 19),      # Juneteenth
        date(year, 7, 4),       # Independence Day
        date(year, 11, 11),     # Veterans Day
        date(year, 12, 25),     # Christmas
    )
    holidays = {
        day + timedelta(days=1) if day.weekday() == SUNDAY else day
        for day in fixed
        if day.weekday() != SATURDAY
    }
    holidays |= {
        _nth_weekday(year, 1, MONDAY, 3),       # Martin Luther King Jr. Day
        _nth_weekday(year, 2, MONDAY, 3),       # Washington's Birthday
        _last_weekday(year, 5, MONDAY),         # Memorial Day
        _nth_weekday(year, 9, MONDAY, 1),       # Labor Day
        _nth_weekday(year, 10, MONDAY, 2),      # Columbus Day
        _nth_weekday(year, 11, THURSDAY, 4),    # Thanksgiving
    }
    return holidays


def is_business_day(day: date) -> bool:
    return day.weekday() < SATURDAY and day not in federal_reserve_holidays(day.year)


def business_day_on_or_before(day: date) -> date:
    """`day` itself, or the closest business day before it (when payday moves)."""
    while not is_business_day(day):
        day -= timedelta(days=1)
    return day
