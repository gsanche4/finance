"""What the Pay windows page shows (no Flask in here)."""

from dataclasses import dataclass
from datetime import date

from budget_planner.domain.confirmation import is_overdue
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.pay_window import (
    PayWindow,
    check_dates,
    current_pay_window,
    pay_window,
)
from budget_planner.domain.paycheck import Paycheck


@dataclass(frozen=True)
class WindowRow:
    occurrence: ExpenseOccurrence
    overdue: bool
    carried: bool       # an unpaid bill from before the window, counted in it


@dataclass(frozen=True)
class PayWindowsView:
    check_dates: list[date]       # newest first, for the picker
    selected: date | None
    window: PayWindow | None
    rows: list[WindowRow]
    earlier: date | None          # the check before the selected one
    later: date | None            # the check after it
    is_current: bool


def default_check_date(
    paychecks: list[Paycheck], expenses: list[Expense], today: date
) -> date | None:
    """The check that starts today's window, else the newest check, else None."""
    current = current_pay_window(paychecks, expenses, today)
    if current is not None:
        return current.date_range.start
    dates = check_dates(paychecks)
    return dates[-1] if dates else None


def pay_windows_view(
    expenses: list[Expense],
    paychecks: list[Paycheck],
    today: date,
    selected: date | None,
) -> PayWindowsView:
    """The window that starts on `selected` (which must be a check date)."""
    dates = check_dates(paychecks)
    if selected is None or selected not in dates:
        return PayWindowsView(sorted(dates, reverse=True), None, None, [], None, None, False)

    current = current_pay_window(paychecks, expenses, today)
    is_current = current is not None and current.date_range.start == selected
    window = current if is_current else pay_window(selected, paychecks, expenses)

    rows = [WindowRow(o, overdue=is_overdue(o, today), carried=True) for o in window.overdue]
    rows += [
        WindowRow(o, overdue=is_overdue(o, today), carried=False)
        for o in window.occurrences
    ]
    position = dates.index(selected)
    return PayWindowsView(
        check_dates=sorted(dates, reverse=True),
        selected=selected,
        window=window,
        rows=rows,
        earlier=dates[position - 1] if position > 0 else None,
        later=dates[position + 1] if position + 1 < len(dates) else None,
        is_current=is_current,
    )
