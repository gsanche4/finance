from dataclasses import dataclass, field
from uuid import UUID, uuid4

NO_CARD = "(no card)"
UNKNOWN_CARD = "(unknown card)"


@dataclass(eq=False)
class Card:
    """A card, known by a nickname such as "Travel card".

    The app has no field for a card number and never stores one.
    """

    nickname: str
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self):
        self.nickname = self.nickname.strip()
        if not self.nickname:
            raise ValueError("card nickname must not be blank")

    # A card is the same card while its id is the same, even if renamed.
    def __eq__(self, other):
        if not isinstance(other, Card):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


def card_label(card_id: UUID | None, cards: list[Card]) -> str:
    """The nickname for a card id, or a placeholder when there is none."""
    if card_id is None:
        return NO_CARD
    for card in cards:
        if card.id == card_id:
            return card.nickname
    return UNKNOWN_CARD


def ensure_nickname_is_free(cards: list[Card], card: Card) -> None:
    """Raise ValueError if another card already has this nickname.

    Nicknames are compared ignoring case. The card itself is ignored, so
    renaming a card to a different capitalisation of its own name is fine.
    """
    for other in cards:
        if other.id != card.id and (
            other.nickname.casefold() == card.nickname.casefold()
        ):
            raise ValueError(f"a card named {other.nickname!r} already exists")
