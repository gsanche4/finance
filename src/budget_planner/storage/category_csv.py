"""Categories added without an expense, in data/categories.csv (`name`).

Categories that expenses use need no entry here: this file only keeps the
ones that would otherwise vanish for having no expense yet. A missing file
means none.
"""

from pathlib import Path

from budget_planner.domain.category import (
    ensure_category_is_free,
    move_expenses,
    same_category,
)
from budget_planner.storage.csv_io import cell, line_error, read_rows, write_rows
from budget_planner.storage.expense_csv import load_expenses, save_expenses

CATEGORY_COLUMNS = ("name",)


def load_categories(csv_path) -> list[str]:
    if not Path(csv_path).exists():
        return []
    names: list[str] = []
    for line_number, row in read_rows(csv_path, CATEGORY_COLUMNS):
        name = cell(row, "name")
        if not name:
            raise line_error(csv_path, line_number, "name: must not be blank")
        if any(same_category(name, other) for other in names):
            raise line_error(csv_path, line_number, f"duplicate category {name!r}")
        names.append(name)
    return names


def save_categories(csv_path, names: list[str]) -> None:
    write_rows(csv_path, CATEGORY_COLUMNS, ({"name": name} for name in names))


def _used_names(expenses_path) -> list[str]:
    return [e.category for e in load_expenses(expenses_path)]


def add_category(expenses_path, categories_path, name: str) -> str:
    """Add a category with no expenses yet; returns the cleaned name."""
    stored = load_categories(categories_path)
    ensure_category_is_free(name, [*stored, *_used_names(expenses_path)])
    save_categories(categories_path, [*stored, name.strip()])
    return name.strip()


def rename_category(expenses_path, categories_path, old: str, new: str) -> int:
    """Give a category a new name everywhere; returns how many expenses changed.

    Changing only the capitals of the same name is allowed. Any other name
    that already exists is refused (deleting one and moving its expenses is
    how two categories are combined).
    """
    stored = load_categories(categories_path)
    others = [
        name for name in [*stored, *_used_names(expenses_path)]
        if not same_category(name, old)
    ]
    ensure_category_is_free(new, others)

    expenses = load_expenses(expenses_path)
    changed = sum(1 for e in expenses if same_category(e.category, old))
    # Expenses first: if this stops half-way the old name is still listed.
    if changed:
        save_expenses(expenses_path, move_expenses(expenses, old, new))
    save_categories(categories_path, [
        new.strip() if same_category(name, old) else name for name in stored
    ])
    return changed


def delete_category_moving_expenses(
    expenses_path, categories_path, name: str, move_to: str | None
) -> int:
    """Delete a category; its expenses go to `move_to`. Returns how many moved.

    `move_to` is needed only when expenses use the category. Raises ValueError,
    changing nothing, if it is missing, is the same category, or does not exist.
    """
    stored = load_categories(categories_path)
    expenses = load_expenses(expenses_path)
    count = sum(1 for e in expenses if same_category(e.category, name))
    if count:
        if not move_to:
            raise ValueError("choose a category to move the expenses to")
        if same_category(move_to, name):
            raise ValueError("choose a different category to move the expenses to")
        known = [*stored, *(e.category for e in expenses)]
        target = next((n for n in known if same_category(n, move_to)), None)
        if target is None:
            raise ValueError(f"no category named {move_to!r}")
        save_expenses(expenses_path, move_expenses(expenses, name, target))
    save_categories(
        categories_path, [n for n in stored if not same_category(n, name)]
    )
    return count
