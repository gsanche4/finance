from uuid import uuid4

from InquirerPy import inquirer
from InquirerPy.base.control import Choice

from budget_planner.domain.card import Card
from budget_planner.domain.expense import Expense
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.storage.csv_io import (
    parse_optional_date,
    parse_required_date,
    parse_required_text,
)
from budget_planner.storage.expense_csv import (
    expense_to_row,
    parse_expense_row,
)
from budget_planner.ui.prompts import ask_existing_or_new
from budget_planner.ui.validators import validator

NEW_CATEGORY = "+ New category"
NO_CARD_CHOICE = "(no card)"


def _blank_row() -> dict[str, str]:
    return {
        "id": str(uuid4()),
        "start_date": "",
        "end_date": "",
        "frequency": PaymentFrequency.MONTHLY.value,
        "category": "",
        "merchant": "",
        "description": "",
        "amount": "",
        "card_id": "",
        "paid_through": "",
    }


def _end_date_check(start_text: str):
    start = parse_required_date(start_text)

    def check(text: str) -> None:
        end = parse_optional_date(text)
        if end is not None and end < start:
            raise ValueError("can't be before the first due date")

    return check


def _ask_category(categories: list[str], current: str) -> str:
    return ask_existing_or_new(
        "Category:", categories, current, "New category name:", NEW_CATEGORY
    )


def _ask_card(cards: list[Card], current_id: str) -> str:
    """The id of the chosen card as text, or "" for no card."""
    if not cards:
        return ""

    choices = [Choice(value="", name=NO_CARD_CHOICE)]
    choices += [
        Choice(value=str(card.id), name=card.nickname)
        for card in sorted(cards, key=lambda c: c.nickname.casefold())
    ]
    known_ids = {str(card.id) for card in cards}
    default = current_id if current_id in known_ids else ""
    return inquirer.select(
        message="Which card pays for it?", choices=choices, default=default
    ).execute()


def _ask_fields(
    row: dict[str, str],
    categories: list[str],
    cards: list[Card],
    editing: bool
) -> dict[str, str]:
    """Prompt for every field, showing the current value as the default.

    Each answer is checked as soon as it is entered, so a mistake is fixed
    right there instead of after the whole form.
    """
    answers = dict(row)
    answers["merchant"] = inquirer.text(
        message="Merchant:", default=row["merchant"],
        validate=validator(parse_required_text),
    ).execute()
    answers["description"] = inquirer.text(
        message="Description (optional):", default=row["description"]
    ).execute()
    answers["amount"] = inquirer.text(
        message="Amount:", default=row["amount"],
        validate=validator(Money.from_str),
    ).execute()
    answers["category"] = _ask_category(categories, row["category"])
    answers["card_id"] = _ask_card(cards, row["card_id"])
    answers["frequency"] = inquirer.select(
        message="How often?",
        choices=[frequency.value for frequency in PaymentFrequency],
        default=row["frequency"],
    ).execute()
    answers["start_date"] = inquirer.text(
        message="First due date (YYYY-MM-DD):", default=row["start_date"],
        validate=validator(parse_required_date),
    ).execute()
    answers["end_date"] = inquirer.text(
        message="Last due date (YYYY-MM-DD, blank if it never ends):",
        default=row["end_date"],
        validate=validator(_end_date_check(answers["start_date"])),
    ).execute()
    if editing:
        answers["paid_through"] = inquirer.text(
            message=(
                "Paid through (last due date you paid, YYYY-MM-DD; "
                "blank if none confirmed):"
            ),
            default=row["paid_through"],
            validate=validator(parse_optional_date),
        ).execute()
    return answers


def prompt_for_expense(
    categories: list[str],
    cards: list[Card],
    existing: Expense | None = None
) -> Expense | None:
    """Ask the user for an expense; returns None if they give up.

    Fields are checked as they are typed. The finished answers still go
    through the same parser the CSV loader uses, as a last safety net.
    """
    row = expense_to_row(existing) if existing else _blank_row()
    while True:
        row = _ask_fields(row, categories, cards, editing=existing is not None)
        try:
            return parse_expense_row(row)
        except ValueError as error:
            print(f"That expense isn't valid: {error}")
            if not inquirer.confirm(message="Try again?", default=True).execute():
                return None
