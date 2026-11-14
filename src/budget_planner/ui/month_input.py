import re
from datetime import date
from budget_planner.domain.date_range import DateRange

_MONTH = re.compile(r"(\d{4})-(\d{1,2})")


def parse_month(text: str, today: date) -> DateRange:
    """A month typed as YYYY-MM; blank means the month `today` is in."""
    text = text.strip()
    if not text:
        return DateRange.month(today.year, today.month)

    match = _MONTH.fullmatch(text)
    if not match:
        raise ValueError("type a month like 2026-11, or leave it blank for this month")
    year, month = int(match.group(1)), int(match.group(2))
    if not 1 <= month <= 12:
        raise ValueError("the month must be between 01 and 12")
    return DateRange.month(year, month)


DEFAULT_MONTHS_AHEAD = 3
MAX_MONTHS_AHEAD = 60


def parse_months_ahead(text: str) -> int:
    """How many months to look ahead; blank means 3."""
    text = text.strip()
    if not text:
        return DEFAULT_MONTHS_AHEAD
    if not text.isdigit():
        raise ValueError("type a whole number of months, like 3")
    months = int(text)
    if not 1 <= months <= MAX_MONTHS_AHEAD:
        raise ValueError(f"the number of months must be between 1 and {MAX_MONTHS_AHEAD}")
    return months
