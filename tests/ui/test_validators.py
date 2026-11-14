import unittest
from dataclasses import replace

from prompt_toolkit.document import Document
from prompt_toolkit.validation import ValidationError

from budget_planner.domain.card import Card
from budget_planner.domain.money import Money
from budget_planner.ui.validators import card_nickname_check, validator


def _validate(check, text: str):
    validator(check).validate(Document(text))


class TestValidator(unittest.TestCase):
    def test_accepts_text_the_check_accepts(self):
        _validate(Money.from_str, "12.50")

    def test_rejects_text_the_check_rejects_with_its_message(self):
        with self.assertRaises(ValidationError) as context:
            _validate(Money.from_str, "abc")

        self.assertIn("not a valid money amount", context.exception.message)

    def test_whitespace_around_the_text_is_ignored(self):
        _validate(Money.from_str, "  12.50  ")

    def test_error_points_at_the_end_of_the_text(self):
        with self.assertRaises(ValidationError) as context:
            _validate(Money.from_str, "abc")

        self.assertEqual(context.exception.cursor_position, 3)


class TestCardNicknameCheck(unittest.TestCase):
    def setUp(self):
        self.travel = Card(nickname="Travel")
        self.cards = [self.travel, Card(nickname="Everyday")]

    def test_new_nickname_is_accepted(self):
        _validate(card_nickname_check(self.cards), "Gas card")

    def test_blank_nickname_is_rejected(self):
        with self.assertRaises(ValidationError):
            _validate(card_nickname_check(self.cards), "   ")

    def test_used_nickname_is_rejected_ignoring_case(self):
        with self.assertRaises(ValidationError) as context:
            _validate(card_nickname_check(self.cards), "TRAVEL")

        self.assertIn("already exists", context.exception.message)

    def test_a_card_being_renamed_may_keep_its_own_nickname(self):
        _validate(card_nickname_check(self.cards, renaming=self.travel), "TRAVEL")

    def test_a_card_being_renamed_cannot_take_another_cards_nickname(self):
        with self.assertRaises(ValidationError):
            _validate(card_nickname_check(self.cards, renaming=self.travel), "everyday")

    def test_checking_does_not_change_the_cards(self):
        before = [replace(card) for card in self.cards]

        _validate(card_nickname_check(self.cards), "Gas card")

        self.assertEqual(self.cards, before)
