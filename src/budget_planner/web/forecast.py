"""What the Forecast page shows and accepts (no Flask in here)."""

from dataclasses import dataclass
from datetime import date

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.confirmation import is_overdue, overdue_occurrences
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.forecast import (
    Forecast,
    ForecastRow,
    forecast_by_check,
    forecast_by_month,
)
from budget_planner.domain.occurrences_in import occurrences_in
from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.web.charts import FlowChart, FlowColumn, flow_chart
from budget_planner.web.formatting import dollars, period

DEFAULT_MONTHS = 12
MAX_MONTHS = 60
GROUPINGS = ("check", "month")


@dataclass(frozen=True)
class BillLine:
    occurrence: ExpenseOccurrence
    overdue: bool


@dataclass(frozen=True)
class RowDetail:
    """One forecast row with what it is made of (opened by clicking the row)."""

    row: ForecastRow
    paychecks: list[Paycheck]
    bills: list[BillLine]


@dataclass(frozen=True)
class ForecastView:
    by: str
    months: int
    date_range: DateRange
    forecast: Forecast
    details: list[RowDetail]
    overdue_bills: list[BillLine]       # unpaid bills no row covers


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
    return text if text in GROUPINGS else GROUPINGS[0]


def forecast_view(
    expenses: list[Expense],
    paychecks: list[Paycheck],
    today: date,
    by: str,
    months: int,
) -> ForecastView:
    """Income and bills over `months` months, by month or by pay check.

    By month: whole calendar months, this one first. By pay check: from today,
    in whole pay windows.
    """
    first_day = today.replace(day=1) if by == "month" else today
    date_range = DateRange.months_from(first_day, months)
    build = forecast_by_check if by == "check" else forecast_by_month
    forecast = build(expenses, paychecks, date_range, today)

    details = [
        RowDetail(
            row=row,
            paychecks=sorted(
                (p for p in paychecks if row.date_range.contains(p.check_date)),
                key=lambda p: p.check_date,
            ),
            bills=[
                BillLine(o, is_overdue(o, today))
                for o in occurrences_in(expenses, row.date_range)
            ],
        )
        for row in forecast.rows
    ]
    ranges = [row.date_range for row in forecast.rows]
    overdue = sorted(
        (
            o for expense in expenses for o in overdue_occurrences(expense, today)
            if not any(r.contains(o.due_date) for r in ranges)
        ),
        key=lambda o: o.due_date,
    )
    return ForecastView(
        by=by, months=months, date_range=date_range, forecast=forecast,
        details=details, overdue_bills=[BillLine(o, True) for o in overdue],
    )


def year_flow_chart(
    expenses: list[Expense], paychecks: list[Paycheck], today: date, year: int
) -> FlowChart:
    """January to December of `year`: income up, expenses down, net as a line.

    Months before this one are pale (they are over), this month and later are
    solid, and the net line turns dashed after this month (it is a projection).
    """
    whole_year = DateRange(date(year, 1, 1), date(year + 1, 1, 1))
    rows = forecast_by_month(expenses, paychecks, whole_year).rows
    columns = []
    for row in rows:
        start = row.date_range.start
        if (start.year, start.month) < (today.year, today.month):
            phase = "past"
        elif (start.year, start.month) == (today.year, today.month):
            phase = "now"
        else:
            phase = "future"
        columns.append(FlowColumn(
            start.strftime("%b"), row.income.amount, row.expenses.amount,
            [
                start.strftime("%B %Y"), f"Income {dollars(row.income)}",
                f"Expenses {dollars(row.expenses)}", f"Net {dollars(row.net)}",
            ],
            phase,
        ))
    return flow_chart(columns)


def chart_years(paychecks: list[Paycheck], today: date) -> list[int]:
    """Years you can look at: each with a paycheck, this one and the next, newest first."""
    return sorted({p.check_date.year for p in paychecks} | {today.year, today.year + 1}, reverse=True)
