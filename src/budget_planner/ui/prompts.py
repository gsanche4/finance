from collections.abc import Callable
from typing import TypeVar

from InquirerPy import inquirer
from InquirerPy.base.control import Choice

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
