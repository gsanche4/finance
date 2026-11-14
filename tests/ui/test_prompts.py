import unittest

from budget_planner.domain.card import Card
from budget_planner.domain.expense import Expense
from budget_planner.ui.prompts import choose_one

from tests.helpers import _create_expense
from tests.ui.helpers import FakeInquirer


class TestChooseOne(unittest.TestCase):
    def test_returns_the_chosen_expense_itself_not_a_dict(self):
        expenses = [_create_expense(merchant="A"), _create_expense(merchant="B")]

        with FakeInquirer("B"):
            chosen = choose_one("Which?", expenses, lambda e: e.merchant)

        self.assertIsInstance(chosen, Expense)
        self.assertIs(chosen, expenses[1])

    def test_returns_the_chosen_card_itself_not_a_dict(self):
        cards = [Card(nickname="One"), Card(nickname="Two")]

        with FakeInquirer("One"):
            chosen = choose_one("Which?", cards, lambda c: c.nickname)

        self.assertIsInstance(chosen, Card)
        self.assertIs(chosen, cards[0])

    def test_cancel_returns_none(self):
        with FakeInquirer("Cancel"):
            chosen = choose_one("Which?", [Card(nickname="One")], lambda c: c.nickname)

        self.assertIsNone(chosen)

    def test_choices_are_named_by_the_describe_function(self):
        cards = [Card(nickname="One")]

        with FakeInquirer("Card: One") as fake:
            choose_one("Which?", cards, lambda c: f"Card: {c.nickname}")

        self.assertEqual(fake.messages, ["Which?"])
