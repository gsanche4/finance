from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from datetime import date, timedelta


def first_occurrence_on_or_after(
    expense: Expense, day: date
) -> ExpenseOccurrence | None:
    """First occurrence on or after `day`, or None if the expense has ended.

    A one-time expense has a single occurrence, on its start date.

    Every date is computed from start_date (start + n * step), never from
    the previous date.
    """
    if not expense.frequency.repeats:
        if expense.start_date < day:
            return None
        return ExpenseOccurrence(expense=expense, due_date=expense.start_date)

    step = expense.frequency.step
    occurrence_number = expense.frequency.whole_periods_between(
        expense.start_date, day
    )
    due_date = expense.start_date + step * occurrence_number

    while due_date < day:
        occurrence_number += 1
        due_date = expense.start_date + step * occurrence_number

    if expense.end_date and due_date > expense.end_date:
        return None

    return ExpenseOccurrence(expense=expense, due_date=due_date)


def last_occurrence_on_or_before(
    expense: Expense, day: date
) -> ExpenseOccurrence | None:
    """The latest occurrence on or before `day`, or None if none has happened.

    An expense that has ended has its final occurrence as its last one.
    """
    if expense.end_date is not None and day > expense.end_date:
        day = expense.end_date
    if day < expense.start_date:
        return None
    if not expense.frequency.repeats:
        return ExpenseOccurrence(expense=expense, due_date=expense.start_date)

    step = expense.frequency.step
    occurrence_number = expense.frequency.whole_periods_between(
        expense.start_date, day
    )
    return ExpenseOccurrence(
        expense=expense,
        due_date=expense.start_date + step * occurrence_number,
    )


def occurrences_between(
    expense: Expense,
    date_range: DateRange
) -> list[ExpenseOccurrence]:
    """All occurrences of one expense inside the range.

    The range's end day is not included, like everywhere else.
    """
    occurrences = []
    occurrence = first_occurrence_on_or_after(
        expense, max(expense.start_date, date_range.start)
    )

    while occurrence and date_range.contains(occurrence.due_date):
        occurrences.append(occurrence)
        occurrence = first_occurrence_on_or_after(
            expense, occurrence.due_date + timedelta(days=1)
        )

    return occurrences
