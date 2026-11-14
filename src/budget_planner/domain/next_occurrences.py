from datetime import date
from budget_planner.domain.confirmation import first_unconfirmed
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence


def next_occurrences(
    expenses: list[Expense],
    today: date
) -> list[ExpenseOccurrence]:
    """The oldest unconfirmed occurrence of each expense, soonest first.

    Overdue ones (due before today) come first. Expenses that have ended or
    are fully paid are left out.
    """
    occurrences = []
    for expense in expenses:
        occurrence = first_unconfirmed(expense, today)
        if occurrence is not None:
            occurrences.append(occurrence)

    return sorted(occurrences, key=lambda o: o.due_date)
