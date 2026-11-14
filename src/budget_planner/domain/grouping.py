from collections.abc import Callable
from budget_planner.domain.expense_occurrence import ExpenseOccurrence


def group_by(
    occurrences: list[ExpenseOccurrence],
    key: Callable[[ExpenseOccurrence], str]
) -> dict[str, list[ExpenseOccurrence]]:
    """Group occurrences by `key`.

    Groups are in alphabetical order; each group keeps the input order.
    """
    groups: dict[str, list[ExpenseOccurrence]] = {}
    for occurrence in occurrences:
        groups.setdefault(key(occurrence), []).append(occurrence)
    return dict(sorted(groups.items()))
