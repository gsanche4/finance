from pathlib import Path
from uuid import UUID
from budget_planner.domain.card import Card, ensure_nickname_is_free
from budget_planner.storage.csv_io import (
    cell,
    line_error,
    parse_field,
    read_rows,
    write_rows,
)

CARD_COLUMNS = ("id", "nickname")


def parse_card_row(row: dict) -> Card:
    return Card(
        id=parse_field(row, "id", UUID),
        nickname=cell(row, "nickname"),
    )


def load_cards(csv_path) -> list[Card]:
    """The saved cards. A missing file just means no cards yet."""
    if not Path(csv_path).exists():
        return []

    cards = []
    seen_ids = set()
    seen_nicknames = set()

    for line_number, row in read_rows(csv_path, CARD_COLUMNS):
        try:
            card = parse_card_row(row)
        except ValueError as error:
            raise line_error(csv_path, line_number, error) from error

        if card.id in seen_ids:
            raise line_error(csv_path, line_number, f"duplicate id {card.id}")
        if card.nickname.casefold() in seen_nicknames:
            raise line_error(
                csv_path, line_number, f"duplicate nickname {card.nickname!r}"
            )
        seen_ids.add(card.id)
        seen_nicknames.add(card.nickname.casefold())
        cards.append(card)

    return cards


def save_cards(csv_path, cards: list[Card]) -> None:
    write_rows(
        csv_path,
        CARD_COLUMNS,
        ({"id": str(card.id), "nickname": card.nickname} for card in cards),
    )


def add_card(csv_path, card: Card) -> None:
    cards = load_cards(csv_path)
    if card in cards:
        raise ValueError(f"a card with id {card.id} already exists")
    ensure_nickname_is_free(cards, card)
    cards.append(card)
    save_cards(csv_path, cards)


def update_card(csv_path, card: Card) -> None:
    """Replace the saved card that has the same id (for example to rename)."""
    cards = load_cards(csv_path)
    ensure_nickname_is_free(cards, card)
    for index, saved in enumerate(cards):
        if saved.id == card.id:
            cards[index] = card
            save_cards(csv_path, cards)
            return
    raise ValueError(f"no card with id {card.id}")


def delete_card(csv_path, card_id: UUID) -> None:
    """Remove the card. Clear it from expenses first (see unassign_card)."""
    cards = load_cards(csv_path)
    remaining = [card for card in cards if card.id != card_id]
    if len(remaining) == len(cards):
        raise ValueError(f"no card with id {card_id}")
    save_cards(csv_path, remaining)
