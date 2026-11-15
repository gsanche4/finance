"""Categories: free text on each expense, plus names added with no expense yet.

A category is known by its name, compared ignoring case ("Utility" and
"utility" are one category). Nothing here reads files.
"""

from dataclasses import dataclass, replace

from budget_planner.domain.expense import Expense


@dataclass(frozen=True)
class CategoryCount:
    name: str
    count: int      # how many expenses use it


def same_category(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


def canonical_category(text: str, known: list[str]) -> str:
    """The spelling already in use when `text` matches a known category ignoring case.

    So typing "Health" when the saved name is "health" files the expense under
    the existing category instead of making a second spelling.
    """
    for name in known:
        if same_category(text, name):
            return name
    return text


def category_counts(
    expenses: list[Expense], extra_names: list[str]
) -> list[CategoryCount]:
    """Every category (used by an expense, or added on its own) with its count.

    A name added on its own sets the spelling; otherwise the first spelling
    found on an expense is used. Sorted by name.
    """
    names: dict[str, str] = {}          # casefolded -> spelling shown
    for name in [*extra_names, *(e.category for e in expenses)]:
        names.setdefault(name.strip().casefold(), name.strip())
    counts = dict.fromkeys(names, 0)
    for expense in expenses:
        counts[expense.category.strip().casefold()] += 1
    rows = [CategoryCount(names[key], counts[key]) for key in names]
    return sorted(rows, key=lambda row: row.name.casefold())


def ensure_category_is_free(name: str, existing: list[str]) -> None:
    """Raises ValueError for a blank name or one that already exists (any case)."""
    if not name.strip():
        raise ValueError("must not be blank")
    if any(same_category(name, other) for other in existing):
        raise ValueError(f"a category named {name.strip()!r} already exists")


def move_expenses(
    expenses: list[Expense], old: str, new: str
) -> list[Expense]:
    """The expenses with every one in category `old` now in category `new`."""
    return [
        replace(expense, category=new.strip())
        if same_category(expense.category, old) else expense
        for expense in expenses
    ]
