from datetime import timedelta
from budget_planner.domain.date_range import DateRange


def range_label(date_range: DateRange) -> str:
    """"November 2026" for a calendar month, otherwise "11/05/26 to 12/04/26".

    The range itself excludes its end day; the label names the last day
    inside it, which is how people read a period.
    """
    if date_range.is_calendar_month:
        return date_range.start.strftime("%B %Y")
    first = date_range.start.strftime("%m/%d/%y")
    last = (date_range.end - timedelta(days=1)).strftime("%m/%d/%y")
    return f"{first} to {last}"
