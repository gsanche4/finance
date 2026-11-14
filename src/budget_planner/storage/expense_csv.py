from dataclasses import replace
from datetime import date
from uuid import UUID
from budget_planner.domain.expense import Expense
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.storage.csv_io import (
    CsvDataError,
    cell,
    line_error,
    parse_field,
    read_rows,
    write_rows,
)

# card_id is optional when reading, so files from before cards existed still
# load. It is always written, so the first save upgrades an old file.
REQUIRED_COLUMNS = (
    "id", "start_date", "end_date", "frequency",
    "category", "merchant", "description", "amount",
)
EXPENSE_COLUMNS = REQUIRED_COLUMNS + ("card_id",)

ExpenseCsvError = CsvDataError


def parse_optional_date(value: str) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def _parse_optional_uuid(value: str) -> UUID | None:
    if not value:
        return None
    return UUID(value)


def parse_required_text(value: str) -> str:
    if not value:
        raise ValueError("must not be blank")
    return value


def parse_required_date(value: str) -> date:
    return date.fromisoformat(value)


def parse_frequency(value: str) -> PaymentFrequency:
    return PaymentFrequency(value.lower())


def parse_expense_row(row: dict) -> Expense:
    return Expense(
        id=parse_field(row, "id", UUID),
        start_date=parse_field(row, "start_date", parse_required_date),
        end_date=parse_field(row, "end_date", parse_optional_date),
        frequency=parse_field(row, "frequency", parse_frequency),
        category=parse_field(row, "category", parse_required_text),
        merchant=parse_field(row, "merchant", parse_required_text),
        description=cell(row, "description") or None,
        amount=parse_field(row, "amount", Money.from_str),
        card_id=parse_field(row, "card_id", _parse_optional_uuid),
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
    }


def save_expenses(csv_path, expenses: list[Expense]) -> None:
    write_rows(
        csv_path,
        EXPENSE_COLUMNS,
        (expense_to_row(expense) for expense in expenses),
    )


def add_expense(csv_path, expense: Expense) -> None:
    expenses = load_expenses(csv_path)
    if expense in expenses:
        raise ValueError(f"an expense with id {expense.id} already exists")
    expenses.append(expense)
    save_expenses(csv_path, expenses)


def update_expense(csv_path, expense: Expense) -> None:
    """Replace the saved expense that has the same id."""
    expenses = load_expenses(csv_path)
    for index, saved in enumerate(expenses):
        if saved.id == expense.id:
            expenses[index] = expense
            save_expenses(csv_path, expenses)
            return
    raise ValueError(f"no expense with id {expense.id}")


def delete_expense(csv_path, expense_id: UUID) -> None:
    expenses = load_expenses(csv_path)
    remaining = [expense for expense in expenses if expense.id != expense_id]
    if len(remaining) == len(expenses):
        raise ValueError(f"no expense with id {expense_id}")
    save_expenses(csv_path, remaining)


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
