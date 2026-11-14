import re
import unittest
from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.ui.expense_detail import expense_detail

from tests.helpers import _create_expense


class TestExpenseDetail(unittest.TestCase):
    def setUp(self):
        self.expense = _create_expense(
            merchant="Phone Co",
            description="Phone bill",
            category="utility",
            amount=Money.from_str("1234.50"),
            frequency=PaymentFrequency.WEEKLY,
            start_date=date(2026, 10, 6),
        )

    def detail(self, next_due=date(2026, 11, 7), card="Travel card") -> str:
        return expense_detail(self.expense, next_due, card)

    def test_title_has_merchant_and_description(self):
        self.assertEqual(self.detail().splitlines()[0], "Phone Co - Phone bill")

    def test_title_is_just_the_merchant_when_there_is_no_description(self):
        self.expense.description = None

        self.assertEqual(self.detail().splitlines()[0], "Phone Co")

    def test_shows_category_amount_and_frequency(self):
        detail = self.detail()

        self.assertIn("utility", detail)
        self.assertIn("$1,234.50", detail)
        self.assertIn("weekly", detail)

    def test_shows_first_and_next_due_dates(self):
        detail = self.detail()

        self.assertIn("10/06/26", detail)
        self.assertIn("11/07/26", detail)

    def test_shows_the_card_label(self):
        self.assertIn("Travel card", self.detail())

    def test_open_ended_expense_says_it_never_ends(self):
        self.assertIn("never", self.detail())

    def test_expense_with_an_end_date_shows_it(self):
        self.expense.end_date = date(2027, 1, 31)

        self.assertIn("01/31/27", self.detail())

    def test_ended_expense_says_there_is_no_next_due_date(self):
        self.assertIn("none (ended)", self.detail(next_due=None))

    def test_labels_are_lined_up(self):
        value_columns = {
            re.match(r"[^:]+:\s*", line).end()
            for line in self.detail().splitlines()[2:]
        }

        self.assertEqual(len(value_columns), 1)


class TestOneTimeExpenseDetail(unittest.TestCase):
    def test_a_one_time_expense_ends_on_its_own_date_not_never(self):
        expense = _create_expense(
            start_date=date(2026, 11, 10), frequency=PaymentFrequency.ONCE
        )

        detail = expense_detail(expense, date(2026, 11, 10), "(no card)")

        self.assertIn("once", detail)
        self.assertNotIn("never", detail)
        self.assertEqual(detail.count("11/10/26"), 3)  # first, last, next
