import contextlib
import io
import unittest
from datetime import date

from budget_planner.domain.card import Card
from budget_planner.ui.view_expenses import Grouping, view_expenses

from tests.helpers import _create_expense

TODAY = date(2026, 10, 21)


def _printed(**kwargs) -> str:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        view_expenses(today=TODAY, **kwargs)
    return buffer.getvalue()


class TestViewExpenses(unittest.TestCase):
    def setUp(self):
        self.expenses = [
            _create_expense(merchant="Phone", category="utility",
                            start_date=date(2026, 9, 25)),
            _create_expense(merchant="Dentist", category="health",
                            start_date=date(2026, 9, 22)),
        ]

    def test_prints_expenses_soonest_first_without_headings_by_default(self):
        output = _printed(expenses=self.expenses)

        self.assertLess(output.index("Dentist"), output.index("Phone"))
        self.assertNotIn("[health]", output)

    def test_groups_by_category_when_asked(self):
        output = _printed(expenses=self.expenses, grouping=Grouping.CATEGORY)

        self.assertIn("[health]", output)
        self.assertIn("[utility]", output)

    def test_empty_list_prints_a_message(self):
        self.assertIn("No expenses found.", _printed(expenses=[]))

    def test_groups_by_card_with_a_heading_for_expenses_without_one(self):
        travel = Card(nickname="Travel card")
        self.expenses[0].card_id = travel.id

        output = _printed(
            expenses=self.expenses, cards=[travel], grouping=Grouping.CARD
        )

        self.assertIn("[Travel card]", output)
        self.assertIn("[(no card)]", output)

    def test_expense_with_a_deleted_card_is_grouped_as_unknown(self):
        self.expenses[0].card_id = Card(nickname="Gone").id

        output = _printed(
            expenses=self.expenses, cards=[], grouping=Grouping.CARD
        )

        self.assertIn("[(unknown card)]", output)

