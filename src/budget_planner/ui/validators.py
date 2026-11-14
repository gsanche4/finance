from collections.abc import Callable

from prompt_toolkit.validation import ValidationError, Validator

from budget_planner.domain.card import Card, ensure_nickname_is_free


class _CheckValidator(Validator):
    """Shows the check's error message under the prompt, as you type."""

    def __init__(self, check: Callable[[str], object]):
        self._check = check

    def validate(self, document):
        try:
            self._check(document.text.strip())
        except ValueError as error:
            raise ValidationError(
                message=str(error), cursor_position=len(document.text)
            ) from None


def validator(check: Callable[[str], object]) -> Validator:
    """A prompt validator that accepts the text unless `check` raises ValueError."""
    return _CheckValidator(check)


def card_nickname_check(
    cards: list[Card],
    renaming: Card | None = None
) -> Callable[[str], None]:
    def check(text: str) -> None:
        candidate = Card(
            nickname=text, id=renaming.id if renaming else Card(nickname="x").id
        )
        ensure_nickname_is_free(cards, candidate)
    return check
