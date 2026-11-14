from datetime import date

from budget_planner.domain.confirmation import first_unconfirmed, is_overdue
from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.next_occurrences import next_occurrences
from budget_planner.domain.occurrences_in import occurrences_in
from budget_planner.domain.pay_window import (
    PayWindow,
    check_dates,
    current_pay_window,
)
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.summary import summarize_by_category
from budget_planner.ui.category_summary import category_summary_table
from budget_planner.ui.expense_table import expense_table
from budget_planner.ui.pay_window import pay_window_summary


def _pay_window_section(
    window: PayWindow | None,
    paychecks: list[Paycheck],
    today: date,
    color: bool
) -> str:
    if window is not None:
        return pay_window_summary(window, color)

    dates = check_dates(paychecks)
    if not dates:
        return "Pay window\nNo paychecks entered yet. Add one under Manage Income."
    if today < dates[0]:
        return f"Pay window\nYour first paycheck is on {dates[0]:%m/%d/%y}."
    latest = max(d for d in dates if d <= today)
    return (
        "Pay window\nNo paycheck covers today. The latest was on "
        f"{latest:%m/%d/%y}; add the next one under Manage Income."
    )


def dashboard(
    expenses: list[Expense],
    today: date,
    paychecks: list[Paycheck] | None = None,
    color: bool = False
) -> str:
    """The home screen: what is due next, this month's spending, the pay window.

    Each section is its own block of text, so a new one is one more entry in
    `sections`. With `color`, upcoming expenses due inside the current pay
    window are red.
    """
    paychecks = paychecks or []
    this_month = DateRange.month(today.year, today.month)
    window = current_pay_window(paychecks, expenses, today)
    title = f"Budget dashboard - {today:%A, %B} {today.day}, {today.year}"

    upcoming = next_occurrences(expenses, today)
    overdue_count = sum(1 for o in upcoming if is_overdue(o, today))
    heading = "Upcoming expenses"
    if overdue_count:
        heading += f" ({overdue_count} overdue)"

    untracked = sum(
        1 for e in expenses
        if e.paid_through is None and first_unconfirmed(e, today) is not None
    )
    tracking_hint = ""
    if untracked:
        tracking_hint = (
            f"\n{untracked} bill(s) aren't tracked yet, so a missed payment "
            "won't show here. Open Confirm Paid and choose Start tracking."
        )

    sections = [
        f"{title}\n{'=' * len(title)}",
        f"{heading}\n" + expense_table(
            upcoming,
            highlight=window.date_range if window else None,
            color=color,
            today=today,
        ) + tracking_hint,
        category_summary_table(
            summarize_by_category(occurrences_in(expenses, this_month)),
            this_month,
        ),
        _pay_window_section(window, paychecks, today, color),
    ]
    return "\n\n".join(sections)
