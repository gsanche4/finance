import re
from datetime import date, time, timedelta
from decimal import Decimal

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.money import Money


def dollars(amount: Money) -> str:
    """"$1,234.50", or "-$12.00" when negative."""
    sign = "-" if amount.amount < 0 else ""
    return f"{sign}${abs(amount.amount):,.2f}"


def short_date(day: date) -> str:
    return day.strftime("%m/%d/%y")


def long_date(day: date) -> str:
    return f"{day:%A, %B} {day.day}, {day.year}"


def month_year(day: date) -> str:
    return day.strftime("%B %Y")


def percent(share: Decimal) -> str:
    return f"{share:.1f}%"


def period(date_range: DateRange) -> str:
    """"November 2026" for a calendar month, otherwise "11/05/26 to 12/04/26".

    A range excludes its end day; the label names the last day inside it,
    which is how people read a period.
    """
    if date_range.is_calendar_month:
        return date_range.start.strftime("%B %Y")
    last = date_range.end - timedelta(days=1)
    if date_range.start.day == 1 and date_range.end.day == 1 and date_range.days > 31:
        return f"{date_range.start:%B %Y} to {last:%B %Y}"
    return f"{short_date(date_range.start)} to {short_date(last)}"


def titled(text: str) -> str:
    """Capitalize each lowercase word for display: "student loan" -> "Student Loan".

    Words that already have a capital ("NJCLASS", "iPhone") are left alone, and
    so are apostrophes ("don't" -> "Don't"). The saved data is not changed.
    """
    def fix(match):
        word = match.group()
        return word[0].upper() + word[1:] if word.islower() else word

    return re.sub(r"[\w']+", fix, text)


def clock(moment: time) -> str:
    """"9a", "5:30p", "12p" (noon) and "12a" (midnight): short enough for a calendar cell."""
    hour = moment.hour % 12 or 12
    minutes = f":{moment.minute:02d}" if moment.minute else ""
    return f"{hour}{minutes}{'a' if moment.hour < 12 else 'p'}"


def hours(minutes: int) -> str:
    """Minutes as hours without trailing zeros: 450 -> "7.5", 480 -> "8", 20 -> "0.33"."""
    return f"{Decimal(minutes) / 60:.2f}".rstrip("0").rstrip(".") or "0"


FILTERS = {
    "titled": titled,
    "period": period,
    "dollars": dollars,
    "short_date": short_date,
    "long_date": long_date,
    "month_year": month_year,
    "percent": percent,
    "clock": clock,
    "hours": hours,
}
