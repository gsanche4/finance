"""Which due dates are still unpaid, and confirming that one was paid.

An expense remembers `paid_through`, the last due date confirmed as paid.
Everything after it is unconfirmed. Unconfirmed due dates before today are
overdue, and stay that way until they are confirmed.
"""

from dataclasses import replace
from datetime import date, timedelta
from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.schedule import (
    first_occurrence_on_or_after,
    last_occurrence_on_or_before,
    occurrences_between,
)


def first_unconfirmed(
    expense: Expense, today: date
) -> ExpenseOccurrence | None:
    """The oldest occurrence not confirmed as paid, or None if none is left.

    It can be in the past (overdue). With nothing confirmed yet, the expense
    counts as up to date, so this is its first occurrence on or after today.
    """
    if expense.paid_through is None:
        return first_occurrence_on_or_after(expense, today)
    return first_occurrence_on_or_after(
        expense, expense.paid_through + timedelta(days=1)
    )


def is_overdue(occurrence: ExpenseOccurrence, today: date) -> bool:
    """True if this occurrence is past due and not confirmed as paid."""
    paid_through = occurrence.expense.paid_through
    return (
        paid_through is not None
        and paid_through < occurrence.due_date < today
    )


def overdue_occurrences(
    expense: Expense, today: date
) -> list[ExpenseOccurrence]:
    """Every occurrence due before today that is not confirmed as paid."""
    if expense.paid_through is None:
        return []
    first_day = expense.paid_through + timedelta(days=1)
    if first_day >= today:
        return []
    return occurrences_between(expense, DateRange(first_day, today))


def confirm_paid(expense: Expense, today: date) -> Expense:
    """The expense with its oldest unconfirmed occurrence marked as paid."""
    current = first_unconfirmed(expense, today)
    if current is None:
        raise ValueError("there is nothing left to confirm for this expense")
    return replace(expense, paid_through=current.due_date)


def confirm_all_overdue(expense: Expense, today: date) -> Expense:
    """The expense with every overdue occurrence marked as paid."""
    overdue = overdue_occurrences(expense, today)
    if not overdue:
        return expense
    return replace(expense, paid_through=overdue[-1].due_date)


def last_confirmed(expense: Expense) -> ExpenseOccurrence | None:
    """The most recent occurrence confirmed as paid, or None if there is none."""
    if expense.paid_through is None:
        return None
    return last_occurrence_on_or_before(expense, expense.paid_through)


def unconfirm_last(expense: Expense) -> Expense:
    """The expense with its most recently confirmed payment marked unpaid again.

    This undoes `confirm_paid`, and can be repeated to go back further. Going
    back past the first bill leaves the expense tracked with nothing paid.
    """
    confirmed = last_confirmed(expense)
    if confirmed is None:
        raise ValueError("no payment has been confirmed for this expense")
    earlier = last_occurrence_on_or_before(
        expense, confirmed.due_date - timedelta(days=1)
    )
    if earlier is None:
        paid_through = expense.start_date - timedelta(days=1)
    else:
        paid_through = earlier.due_date
    return replace(expense, paid_through=paid_through)


def start_tracking(expense: Expense, today: date) -> Expense:
    """Count every bill before today as paid, and watch for missed ones after.

    Without this an expense is "up to date" forever, so a bill nobody
    confirmed would never show as overdue. An expense that is already
    tracked is returned unchanged.
    """
    if expense.paid_through is not None:
        return expense
    earlier = last_occurrence_on_or_before(expense, today - timedelta(days=1))
    if earlier is None:
        paid_through = expense.start_date - timedelta(days=1)
    else:
        paid_through = earlier.due_date
    return replace(expense, paid_through=paid_through)
