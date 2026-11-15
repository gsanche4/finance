from dataclasses import replace
from uuid import UUID
from budget_planner.domain.expense import Expense
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.storage.csv_io import (
    CsvDataError,
    cell,
    line_error,
    parse_field,
    parse_icon_name,
    parse_optional_date,
    parse_required_date,
    parse_required_text,
    read_rows,
    write_rows,
)
from budget_planner.storage.entity_list import added, removed, replaced

# merchant, card_id, paid_through, icon and merchant_id are optional when
# reading, so older files still load. They are always written, so the first
# save upgrades an old file. A linked expense (it has a merchant_id) keeps its
# name and icon in merchants.csv only, so its merchant and icon cells are blank.
REQUIRED_COLUMNS = (
    "id", "start_date", "end_date", "frequency",
    "category", "description", "amount",
)
EXPENSE_COLUMNS = (
    "id", "start_date", "end_date", "frequency", "category", "merchant",
    "description", "amount", "card_id", "paid_through", "icon", "merchant_id",
)

ExpenseCsvError = CsvDataError



def parse_frequency(value: str) -> PaymentFrequency:
    return PaymentFrequency(value.lower())


def _parse_optional_uuid(value: str) -> UUID | None:
    if not value:
        return None
    return UUID(value)


_FIELD_PARSERS = {
    "id": UUID,
    "start_date": parse_required_date,
    "end_date": parse_optional_date,
    "frequency": parse_frequency,
    "category": parse_required_text,
    "merchant": str,
    "amount": Money.from_str,
    "card_id": _parse_optional_uuid,
    "paid_through": parse_optional_date,
    "icon": parse_icon_name,
    "merchant_id": _parse_optional_uuid,
}


def expense_row_errors(row: dict) -> dict[str, str]:
    """What is wrong with each field of a row, by column name.

    Checks every field on its own, so a form can show all its mistakes at
    once. Empty when every field is fine (rules that compare two fields, like
    the end date coming after the start date, are checked when the Expense is
    built).
    """
    errors = {}
    try:
        _merchant_name(row)
    except ValueError as error:
        errors["merchant"] = str(error).removeprefix("merchant: ")
    for column, parse in _FIELD_PARSERS.items():
        if column == "merchant":
            continue
        try:
            parse_field(row, column, parse)
        except ValueError as error:
            errors[column] = str(error).removeprefix(f"{column}: ")
    return errors


def _merchant_name(row: dict) -> str:
    """The name in the row; blank is fine only when a merchant record has it."""
    name = cell(row, "merchant")
    if not name and not cell(row, "merchant_id"):
        raise ValueError("merchant: must not be blank")
    return name


def parse_expense_row(row: dict) -> Expense:
    return Expense(
        id=parse_field(row, "id", UUID),
        start_date=parse_field(row, "start_date", parse_required_date),
        end_date=parse_field(row, "end_date", parse_optional_date),
        frequency=parse_field(row, "frequency", parse_frequency),
        category=parse_field(row, "category", parse_required_text),
        merchant=_merchant_name(row),
        description=cell(row, "description") or None,
        amount=parse_field(row, "amount", Money.from_str),
        card_id=parse_field(row, "card_id", _parse_optional_uuid),
        paid_through=parse_field(row, "paid_through", parse_optional_date),
        icon=parse_field(row, "icon", parse_icon_name),
        merchant_id=parse_field(row, "merchant_id", _parse_optional_uuid),
    )


def load_expenses(csv_path) -> list[Expense]:
    expenses = []
    seen_ids = set()

    for line_number, row in read_rows(csv_path, REQUIRED_COLUMNS):
        try:
            expense = parse_expense_row(row)
        except ValueError as error:
            raise line_error(csv_path, line_number, error) from error

        if expense.id in seen_ids:
            raise line_error(
                csv_path, line_number, f"duplicate id {expense.id}"
            )
        seen_ids.add(expense.id)
        expenses.append(expense)

    return expenses


def expense_to_row(expense: Expense) -> dict[str, str]:
    """The text form of an expense, using the CSV column names."""
    return {
        "id": str(expense.id),
        "start_date": expense.start_date.isoformat(),
        "end_date": expense.end_date.isoformat() if expense.end_date else "",
        "frequency": expense.frequency.value,
        "category": expense.category,
        "merchant": expense.merchant,
        "description": expense.description or "",
        "amount": format(expense.amount, "f"),
        "card_id": str(expense.card_id) if expense.card_id else "",
        "paid_through": (
            expense.paid_through.isoformat() if expense.paid_through else ""
        ),
        "icon": expense.icon or "",
        "merchant_id": str(expense.merchant_id) if expense.merchant_id else "",
    }


def _stored_row(expense: Expense) -> dict[str, str]:
    """The row as saved: a linked expense leaves its merchant and icon cells
    blank, because merchants.csv is where they live and they can never disagree."""
    row = expense_to_row(expense)
    if expense.merchant_id is not None:
        row["merchant"] = ""
        row["icon"] = ""
    return row


def save_expenses(csv_path, expenses: list[Expense]) -> None:
    write_rows(
        csv_path,
        EXPENSE_COLUMNS,
        (_stored_row(expense) for expense in expenses),
    )


def add_expense(csv_path, expense: Expense) -> None:
    expenses = load_expenses(csv_path)
    save_expenses(csv_path, added(expenses, expense, "expense"))


def update_expense(csv_path, expense: Expense) -> None:
    """Replace the saved expense that has the same id."""
    expenses = load_expenses(csv_path)
    save_expenses(csv_path, replaced(expenses, expense, "expense"))


def delete_expense(csv_path, expense_id: UUID) -> None:
    expenses = load_expenses(csv_path)
    save_expenses(csv_path, removed(expenses, expense_id, "expense"))


def unassign_card(csv_path, card_id: UUID) -> int:
    """Clear the card on every expense that uses it; returns how many."""
    expenses = load_expenses(csv_path)
    updated = [
        replace(expense, card_id=None) if expense.card_id == card_id else expense
        for expense in expenses
    ]
    changed = sum(1 for expense in expenses if expense.card_id == card_id)
    if changed:
        save_expenses(csv_path, updated)
    return changed
