"""What the Cards pages show and accept (no Flask in here)."""

from dataclasses import dataclass
from uuid import UUID

from budget_planner.domain.card import Card
from budget_planner.domain.expense import Expense


@dataclass(frozen=True)
class CardRow:
    card: Card
    count: int          # how many expenses use it


def card_rows(cards: list[Card], expenses: list[Expense]) -> list[CardRow]:
    """Every card with its number of expenses, by nickname."""
    counts: dict[UUID, int] = {}
    for expense in expenses:
        counts[expense.card_id] = counts.get(expense.card_id, 0) + 1
    rows = [CardRow(card, counts.get(card.id, 0)) for card in cards]
    return sorted(rows, key=lambda row: row.card.nickname.casefold())


def check_nickname(
    text: str, cards: list[Card], card_id: UUID | None = None
) -> tuple[str, str]:
    """(clean nickname, problem); the problem is blank when it is fine.

    A nickname is all the app knows about a card, and it must be unique ignoring
    case. The card being renamed may keep its own name.
    """
    nickname = text.strip()
    if not nickname:
        return nickname, "must not be blank"
    for other in cards:
        if other.id != card_id and other.nickname.casefold() == nickname.casefold():
            return nickname, f"a card named {other.nickname!r} already exists"
    return nickname, ""
