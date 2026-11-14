from uuid import uuid4

from InquirerPy import inquirer

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck, validate_paycheck_amount
from budget_planner.storage.csv_io import parse_required_date
from budget_planner.storage.paycheck_csv import (
    paycheck_to_row,
    parse_paycheck_row,
)
from budget_planner.ui.prompts import ask_existing_or_new
from budget_planner.ui.validators import validator

NEW_SOURCE = "+ New source"


def _blank_row() -> dict[str, str]:
    return {"id": str(uuid4()), "source": "", "check_date": "", "amount": ""}


def _check_amount(text: str) -> None:
    validate_paycheck_amount(Money.from_str(text))


def _ask_fields(row: dict[str, str], sources: list[str]) -> dict[str, str]:
    """Prompt for every field, checking each answer as it is typed."""
    answers = dict(row)
    answers["source"] = ask_existing_or_new(
        "Where is it from?", sources, row["source"],
        "New source name:", NEW_SOURCE,
    )
    answers["check_date"] = inquirer.text(
        message="Check date (YYYY-MM-DD):", default=row["check_date"],
        validate=validator(parse_required_date),
    ).execute()
    answers["amount"] = inquirer.text(
        message="Amount you receive:",
        default=row["amount"],
        validate=validator(_check_amount),
    ).execute()
    return answers


def prompt_for_paycheck(
    sources: list[str],
    existing: Paycheck | None = None
) -> Paycheck | None:
    """Ask the user for a paycheck; returns None if they give up."""
    row = paycheck_to_row(existing) if existing else _blank_row()
    while True:
        row = _ask_fields(row, sources)
        try:
            return parse_paycheck_row(row)
        except ValueError as error:
            print(f"That paycheck isn't valid: {error}")
            if not inquirer.confirm(message="Try again?", default=True).execute():
                return None
