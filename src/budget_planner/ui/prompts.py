from collections.abc import Callable
from typing import TypeVar

from InquirerPy import inquirer
from InquirerPy.base.control import Choice

from budget_planner.storage.csv_io import parse_required_text
from budget_planner.ui.validators import validator

T = TypeVar("T")

_CANCEL = -1


def choose_one(
    message: str,
    items: list[T],
    describe: Callable[[T], str]
) -> T | None:
    """Let the user pick one of `items`, or Cancel (returns None).

    Each choice carries the item's position, not the item itself.
    InquirerPy turns Choice values into plain dicts with dataclasses.asdict,
    which would turn an Expense or a Card into a dict.
    """
    choices = [
        Choice(value=position, name=describe(item))
        for position, item in enumerate(items)
    ]
    choices.append(Choice(value=_CANCEL, name="Cancel"))
    picked = inquirer.select(message=message, choices=choices).execute()
    if picked == _CANCEL:
        return None
    return items[picked]


def ask_existing_or_new(
    message: str,
    options: list[str],
    current: str,
    new_message: str,
    new_label: str
) -> str:
    """Pick one of the existing options, or type a new one.

    Offering what already exists keeps "Utility" and "utility" from
    becoming two different things.
    """
    if not options:
        return inquirer.text(
            message=message, default=current,
            validate=validator(parse_required_text),
        ).execute()

    default = current if current in options else None
    choice = inquirer.select(
        message=message, choices=sorted(options) + [new_label], default=default
    ).execute()
    if choice == new_label:
        return inquirer.text(
            message=new_message, validate=validator(parse_required_text)
        ).execute()
    return choice
