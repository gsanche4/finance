"""What the Expenses page and its form show and accept (no Flask in here)."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from uuid import UUID, uuid4

from budget_planner.domain.card import Card, card_label
from budget_planner.domain.category import canonical_category
from budget_planner.domain.confirmation import first_unconfirmed, is_overdue
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.storage.expense_csv import (
    expense_row_errors,
    expense_to_row,
    parse_expense_row,
)

GROUPINGS = ("none", "category", "card", "merchant")
# What a header can sort by: key -> value of one row (None sorts last, either way).
SORTS = {
    "merchant": lambda r: r.expense.merchant.casefold(),
    "category": lambda r: r.expense.category.casefold(),
    "card": lambda r: r.card_label.casefold(),
    "amount": lambda r: r.expense.amount.amount,
    "repeats": lambda r: list(PaymentFrequency).index(r.expense.frequency),
    "first": lambda r: r.expense.start_date,
    "last": lambda r: r.expense.end_date,
    "next": lambda r: r.next_due,
    "paid": lambda r: r.expense.paid_through,
}
DEFAULT_SORT = "merchant"
FORM_FIELDS = (
    "merchant", "description", "amount", "category", "card_id",
    "frequency", "start_date", "end_date", "paid_through",
)


@dataclass(frozen=True)
class ExpenseRow:
    expense: Expense
    next_due: date | None      # the oldest bill not confirmed as paid
    overdue: bool
    tracked: bool
    card_label: str

    @property
    def finished(self) -> bool:
        """Nothing left to pay: it has ended and every bill is confirmed (or it was never tracked)."""
        return self.next_due is None


@dataclass(frozen=True)
class ExpenseGroup:
    title: str                 # empty when the list is not grouped
    rows: list[ExpenseRow]


@dataclass(frozen=True)
class ExpensesView:
    groups: list[ExpenseGroup]
    grouping: str
    only_untracked: bool
    untracked_count: int
    total_count: int
    finished: bool             # showing only the finished ones
    finished_count: int
    sort: str = DEFAULT_SORT
    direction: str = "asc"

    def params(self, **changes) -> dict:
        """The page's address options for this view, with `changes` applied.

        Options at their default are left out, and a change to None removes one,
        so every link on the page keeps the grouping, side and sort you are on.
        """
        current = {
            "group": self.grouping if self.grouping != "none" else None,
            "filter": "untracked" if self.only_untracked else None,
            "finished": "1" if self.finished else None,
            "sort": self.sort if (self.sort, self.direction) != (DEFAULT_SORT, "asc") else None,
            "dir": self.direction if (self.sort, self.direction) != (DEFAULT_SORT, "asc") else None,
        }
        current.update(changes)
        return {key: value for key, value in current.items() if value is not None}

    def sort_params(self, key: str) -> dict:
        """The options for clicking a column header: sort by it, or flip it if it is the one sorted."""
        flipped = "desc" if (self.sort == key and self.direction == "asc") else "asc"
        if (key, flipped) == (DEFAULT_SORT, "asc"):
            return self.params(sort=None, dir=None)
        return self.params(sort=key, dir=flipped)


def expense_row(expense: Expense, cards: list[Card], today: date) -> ExpenseRow:
    occurrence = first_unconfirmed(expense, today)
    return ExpenseRow(
        expense=expense,
        next_due=occurrence.due_date if occurrence else None,
        overdue=bool(
            occurrence and is_overdue(ExpenseOccurrence(expense, occurrence.due_date), today)
        ),
        tracked=expense.paid_through is not None,
        card_label=card_label(expense.card_id, cards),
    )


def _sorted(rows: list[ExpenseRow], sort: str, direction: str) -> list[ExpenseRow]:
    """Rows ordered by a column; ties by merchant; rows with no value for it come last."""
    key = SORTS[sort]
    by_merchant = sorted(rows, key=lambda r: r.expense.merchant.casefold())
    with_value = [r for r in by_merchant if key(r) is not None]
    without = [r for r in by_merchant if key(r) is None]
    with_value.sort(key=key, reverse=(direction == "desc"))
    return with_value + without


def expenses_view(
    expenses: list[Expense],
    cards: list[Card],
    today: date,
    grouping: str = "none",
    only_untracked: bool = False,
    finished: bool = False,
    sort: str = DEFAULT_SORT,
    direction: str = "asc",
) -> ExpensesView:
    if grouping not in GROUPINGS:
        grouping = "none"
    if sort not in SORTS:
        sort, direction = DEFAULT_SORT, "asc"
    if direction not in ("asc", "desc"):
        direction = "asc"

    rows = [expense_row(expense, cards, today) for expense in expenses]
    untracked_count = sum(
        1 for r in rows if not r.tracked and r.next_due is not None
    )
    finished_count = sum(1 for r in rows if r.finished)
    if only_untracked:
        rows = [r for r in rows if not r.tracked and r.next_due is not None]
    elif finished:
        rows = [r for r in rows if r.finished]
    else:
        rows = [r for r in rows if not r.finished]
    rows = _sorted(rows, sort, direction)

    if grouping == "none":
        groups = [ExpenseGroup("", rows)] if rows else []
    else:
        keyed: dict[str, list[ExpenseRow]] = {}
        for row in rows:
            key = {
                "category": row.expense.category,
                "card": row.card_label,
                "merchant": row.expense.merchant,
            }[grouping]
            keyed.setdefault(key, []).append(row)
        groups = [ExpenseGroup(title, keyed[title]) for title in sorted(keyed, key=str.casefold)]

    return ExpensesView(
        groups=groups,
        grouping=grouping,
        only_untracked=only_untracked,
        untracked_count=untracked_count,
        total_count=len(expenses),
        finished=finished,
        finished_count=finished_count,
        sort=sort,
        direction=direction,
    )


def blank_form_values() -> dict[str, str]:
    values = {name: "" for name in FORM_FIELDS}
    values["frequency"] = "monthly"
    return values


def form_values_for(expense: Expense) -> dict[str, str]:
    row = expense_to_row(expense)
    return {name: row[name] for name in FORM_FIELDS}


def check_form(
    form: Mapping[str, str],
    cards: list[Card],
    expense_id: UUID | None = None,
    categories: list[str] | None = None,
) -> tuple[Expense | None, dict[str, str], dict[str, str]]:
    """Turn submitted form text into an Expense.

    Returns (expense, errors, values): `expense` is None when something is
    wrong, `errors` maps each field to its message, and `values` is the text to
    show again in the form.
    """
    values = {name: form.get(name, "").strip() for name in FORM_FIELDS}
    values["category"] = canonical_category(values["category"], categories or [])
    row = {"id": str(expense_id or uuid4()), **values}

    errors = expense_row_errors(row)
    if values["card_id"] and "card_id" not in errors:
        if not any(str(card.id) == values["card_id"] for card in cards):
            errors["card_id"] = "that card does not exist"
    if errors:
        return None, errors, values

    try:
        return parse_expense_row(row), {}, values
    except ValueError as error:       # rules that compare fields
        return None, {"end_date": str(error)}, values


# ---- click-to-edit cells and mass changes ---------------------------------

CELL_FIELDS = (
    "merchant", "description", "category", "card_id", "amount",
    "frequency", "start_date", "end_date", "paid_through",
)
BULK_LABELS = {
    "merchant": "merchant", "description": "description", "category": "category",
    "card_id": "card", "amount": "amount", "frequency": "repeats",
    "start_date": "first due date", "end_date": "last due date",
    "paid_through": "paid through",
}


def keep_hidden_fields(updated: Expense, original: Expense) -> Expense:
    """Carry over what the form has no field for (icon, merchant link).

    Typing a different merchant name moves the expense to that merchant (found
    or created when it is saved), so the old link is dropped; the same name in
    any case keeps it.
    """
    same_merchant = updated.merchant.strip().casefold() == original.merchant.casefold()
    return replace(
        updated, icon=original.icon,
        merchant_id=original.merchant_id if same_merchant else None,
    )


def edit_cell(
    expense: Expense, field: str, value: str, cards: list[Card],
    categories: list[str] | None = None,
) -> tuple[Expense | None, str]:
    """Change one field of an expense: (new expense, "") or (None, problem).

    Goes through the same checks as the full form, so a cell can never hold
    something the form would refuse.
    """
    if field not in CELL_FIELDS:
        return None, "that column cannot be edited"
    values = form_values_for(expense)
    values[field] = value
    updated, errors, _ = check_form(values, cards, expense.id, categories)
    if updated is None:
        return None, errors.get(field) or next(iter(errors.values()))
    return keep_hidden_fields(updated, expense), ""


def bulk_change(
    expenses: list[Expense],
    ids: set[UUID],
    changes: dict[str, str],
    cards: list[Card],
    categories: list[str] | None = None,
) -> tuple[list[Expense] | None, dict[str, str]]:
    """Set the given fields on the chosen expenses.

    `changes` maps a field name to its new text. Returns (the whole list with
    the changes made, {}) or (None, {field: problem}); nothing is applied unless
    every chosen expense accepts every change.
    """
    if not changes:
        return None, {"form": "Tick at least one field to change."}

    errors: dict[str, str] = {}
    result = []
    for expense in expenses:
        if expense.id in ids:
            for field, value in changes.items():
                updated, problem = edit_cell(expense, field, value, cards, categories)
                if updated is None:
                    errors.setdefault(field, f"{problem} (for {expense.merchant})")
                else:
                    expense = updated
        result.append(expense)
    return (None, errors) if errors else (result, {})
