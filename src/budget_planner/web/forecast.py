"""What the Forecast page shows and accepts (no Flask in here)."""

from dataclasses import dataclass
from datetime import date

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.forecast import (
    Forecast,
    forecast_by_check,
    forecast_by_month,
)
from budget_planner.domain.paycheck import Paycheck

DEFAULT_MONTHS = 3
MAX_MONTHS = 60
GROUPINGS = ("month", "check")


@dataclass(frozen=True)
class ForecastView:
    by: str
    months: int
    date_range: DateRange
    forecast: Forecast


def parse_months(text: str) -> tuple[int, str]:
    """(months, problem): blank means the default; the problem is blank when fine."""
    text = text.strip()
    if not text:
        return DEFAULT_MONTHS, ""
    problem = f"Enter a whole number of months from 1 to {MAX_MONTHS}."
    try:
        months = int(text)
    except ValueError:
        return DEFAULT_MONTHS, problem
    if not 1 <= months <= MAX_MONTHS:
        return DEFAULT_MONTHS, problem
    return months, ""


def parse_grouping(text: str) -> str:
    return text if text in GROUPINGS else "month"


def forecast_view(
    expenses: list[Expense],
    paychecks: list[Paycheck],
    today: date,
    by: str,
    months: int,
) -> ForecastView:
    """Income and bills from today over `months` months, by month or by pay check."""
    date_range = DateRange.months_from(today, months)
    build = forecast_by_check if by == "check" else forecast_by_month
    return ForecastView(
        by=by, months=months, date_range=date_range,
        forecast=build(expenses, paychecks, date_range, today),
    )
