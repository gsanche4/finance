from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.pay_window import PayWindow
from budget_planner.ui.expense_table import RED, RESET, expense_table
from budget_planner.ui.money_text import dollars
from budget_planner.ui.range_label import range_label

_LABEL_WIDTH = 10
_AMOUNT_WIDTH = 12


def _line(label: str, amount: Money, red_if_negative: bool = False) -> str:
    text = f"{dollars(amount):>{_AMOUNT_WIDTH}}"
    if red_if_negative and amount.amount < 0:
        text = f"{RED}{text}{RESET}"
    return f"  {label:<{_LABEL_WIDTH}}{text}"


def pay_window_summary(window: PayWindow, color: bool = False) -> str:
    """Income, expenses and what is left for one pay window."""
    title = (
        f"Pay window: {range_label(window.date_range)} "
        f"({window.date_range.days} days)"
    )
    lines = [
        title,
        _line("Income", window.income),
        _line("Expenses", window.expenses_total),
        _line("Take home", window.leftover, red_if_negative=color),
    ]
    if window.overdue:
        lines.append(
            f"  (Expenses include {dollars(window.overdue_total)} overdue "
            "from before this window.)"
        )
    return "\n".join(lines)


def pay_window_detail(
    window: PayWindow, color: bool = False, today: date | None = None
) -> str:
    """The summary followed by every expense due in the window.

    Overdue bills carried in from before the window are listed too, first.
    """
    rows = sorted(
        window.overdue + window.occurrences, key=lambda o: o.due_date
    )
    return (
        pay_window_summary(window, color)
        + "\n\n"
        + expense_table(rows, color=color, today=today)
    )
