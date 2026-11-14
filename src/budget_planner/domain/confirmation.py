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
