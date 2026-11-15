"""What the Expenses page and its form show and accept (no Flask in here)."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from uuid import UUID, uuid4

from budget_planner.domain.card import Card, card_label
from budget_planner.domain.confirmation import first_unconfirmed, is_overdue
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.storage.expense_csv import (
    expense_row_errors,
    expense_to_row,
    parse_expense_row,
)

GROUPINGS = ("none", "category", "card")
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


def _sort_key(row: ExpenseRow):
    # Soonest first (overdue come first); expenses with nothing left go last.
    return (row.next_due is None, row.next_due or date.max, row.expense.merchant.casefold())


def expenses_view(
    expenses: list[Expense],
    cards: list[Card],
    today: date,
    grouping: str = "none",
    only_untracked: bool = False,
    finished: bool = False,
) -> ExpensesView:
    if grouping not in GROUPINGS:
        grouping = "none"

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
    rows.sort(key=_sort_key)

    if grouping == "none":
        groups = [ExpenseGroup("", rows)] if rows else []
    else:
        keyed: dict[str, list[ExpenseRow]] = {}
        for row in rows:
            key = row.expense.category if grouping == "category" else row.card_label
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
) -> tuple[Expense | None, dict[str, str], dict[str, str]]:
    """Turn submitted form text into an Expense.

    Returns (expense, errors, values): `expense` is None when something is
    wrong, `errors` maps each field to its message, and `values` is the text to
    show again in the form.
    """
    values = {name: form.get(name, "").strip() for name in FORM_FIELDS}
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
    expense: Expense, field: str, value: str, cards: list[Card]
) -> tuple[Expense | None, str]:
    """Change one field of an expense: (new expense, "") or (None, problem).

    Goes through the same checks as the full form, so a cell can never hold
    something the form would refuse.
    """
    if field not in CELL_FIELDS:
        return None, "that column cannot be edited"
    values = form_values_for(expense)
    values[field] = value
    updated, errors, _ = check_form(values, cards, expense.id)
    if updated is None:
        return None, errors.get(field) or next(iter(errors.values()))
    return keep_hidden_fields(updated, expense), ""


def bulk_change(
    expenses: list[Expense],
    ids: set[UUID],
    changes: dict[str, str],
    cards: list[Card],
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
                updated, problem = edit_cell(expense, field, value, cards)
                if updated is None:
                    errors.setdefault(field, f"{problem} (for {expense.merchant})")
                else:
                    expense = updated
        result.append(expense)
    return (None, errors) if errors else (result, {})
