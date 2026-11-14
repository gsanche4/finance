from budget_planner.domain.date_range import DateRange
from budget_planner.domain.forecast import Forecast
from budget_planner.domain.money import Money
from budget_planner.ui.expense_table import RED, RESET
from budget_planner.ui.money_text import dollars
from budget_planner.ui.range_label import range_label

PERIOD_WIDTH = 22
AMOUNT_WIDTH = 12
TABLE_WIDTH = PERIOD_WIDTH + 3 * (AMOUNT_WIDTH + 1)
NOTE = "Income counts only the paychecks you have entered."


def _amount(amount: Money, color: bool = False, red_if_negative: bool = False) -> str:
    text = f"{dollars(amount):>{AMOUNT_WIDTH}}"
    if color and red_if_negative and amount.amount < 0:
        return f"{RED}{text}{RESET}"
    return text


def _line(label: str, income: Money, expenses: Money, net: Money, color: bool) -> str:
    return (
        f"{label:<{PERIOD_WIDTH}} {_amount(income)} {_amount(expenses)} "
        f"{_amount(net, color, red_if_negative=True)}"
    )


def forecast_table(
    forecast: Forecast,
    date_range: DateRange,
    by_check: bool,
    color: bool = False
) -> str:
    """Rows of income, expenses and what is left, with totals."""
    grouping = "check" if by_check else "month"
    title = f"Forecast by {grouping}: {range_label(date_range)}"
    if not forecast.rows:
        return (
            f"{title}\nNo pay windows in this period. "
            "Enter paychecks under Manage Income."
        )

    lines = [
        title,
        f"{'Period':<{PERIOD_WIDTH}} {'Income':>{AMOUNT_WIDTH}} "
        f"{'Expenses':>{AMOUNT_WIDTH}} {'Net':>{AMOUNT_WIDTH}}",
        "-" * TABLE_WIDTH,
    ]
    if forecast.overdue.amount > 0:
        lines.append(_line(
            "Overdue (unpaid)", Money.zero(), forecast.overdue,
            Money.zero() - forecast.overdue, color,
        ))
    for row in forecast.rows:
        lines.append(_line(
            range_label(row.date_range), row.income, row.expenses, row.net, color
        ))
    lines.append("-" * TABLE_WIDTH)
    lines.append(_line(
        "Total", forecast.total_income, forecast.total_expenses,
        forecast.total_net, color,
    ))
    lines.append(NOTE)
    return "\n".join(lines)
