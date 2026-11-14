from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.schedule import occurrences_between


def occurrences_in(
    expenses: list[Expense],
    date_range: DateRange
) -> list[ExpenseOccurrence]:
    """Every occurrence of every expense inside the range, soonest first.

    Occurrences on the same day keep the order of `expenses`.
    """
    found = []
    for expense in expenses:
        found.extend(occurrences_between(expense, date_range))
    return sorted(found, key=lambda occurrence: occurrence.due_date)
