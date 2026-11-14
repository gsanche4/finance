from dataclasses import dataclass, field, replace
from datetime import date
from budget_planner.domain.confirmation import overdue_occurrences
from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.money import Money
from budget_planner.domain.occurrences_in import occurrences_in
from budget_planner.domain.paycheck import Paycheck


@dataclass(frozen=True)
class PayWindow:
    """The days from one check date until the next, and what happens in them."""

    date_range: DateRange
    paychecks: list[Paycheck]
    income: Money
    occurrences: list[ExpenseOccurrence]
    expenses_total: Money
    # Overdue bills from before the window that were carried into it. Only
    # the current window has any; `expenses_total` already includes them.
    overdue: list[ExpenseOccurrence] = field(default_factory=list)

    @property
    def overdue_total(self) -> Money:
        return sum((o.expense.amount for o in self.overdue), Money.zero())

    @property
    def leftover(self) -> Money:
        """Income minus expenses; negative when the bills outweigh the pay."""
        return self.income - self.expenses_total


def check_dates(paychecks: list[Paycheck]) -> list[date]:
    """Each distinct check date once, earliest first."""
    return sorted({paycheck.check_date for paycheck in paychecks})


def pay_window(
    check_date: date,
    paychecks: list[Paycheck],
    expenses: list[Expense]
) -> PayWindow:
    """The window that starts on `check_date`.

    It runs until the next later check date. With no later check it covers
    one month. The check date itself is inside the window, the next check
    date is not, so a bill due on a check date belongs to the new window.
    """
    later_checks = [d for d in check_dates(paychecks) if d > check_date]
    if later_checks:
        date_range = DateRange(check_date, later_checks[0])
    else:
        date_range = DateRange.months_from(check_date, 1)

    in_window = [p for p in paychecks if date_range.contains(p.check_date)]
    occurrences = occurrences_in(expenses, date_range)
    return PayWindow(
        date_range=date_range,
        paychecks=in_window,
        income=sum((p.amount for p in in_window), Money.zero()),
        occurrences=occurrences,
        expenses_total=sum(
            (o.expense.amount for o in occurrences), Money.zero()
        ),
    )


def current_pay_window(
    paychecks: list[Paycheck],
    expenses: list[Expense],
    today: date
) -> PayWindow | None:
    """The window that contains `today`, or None if no paycheck covers it.

    That happens before the first paycheck, or when the newest paycheck is
    more than a month old and the next one has not been entered yet. Overdue
    bills from before the window are added to its expenses.
    """
    started = [d for d in check_dates(paychecks) if d <= today]
    if not started:
        return None
    window = pay_window(max(started), paychecks, expenses)
    if not window.date_range.contains(today):
        return None

    # Unpaid bills from before the window still have to be paid out of this
    # pay, so they count here. Overdue bills inside the window already do.
    carried = sorted(
        (
            occurrence
            for expense in expenses
            for occurrence in overdue_occurrences(expense, today)
            if occurrence.due_date < window.date_range.start
        ),
        key=lambda occurrence: occurrence.due_date,
    )
    carried_total = sum((o.expense.amount for o in carried), Money.zero())
    return replace(
        window,
        overdue=carried,
        expenses_total=window.expenses_total + carried_total,
    )
