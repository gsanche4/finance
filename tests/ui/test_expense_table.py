import unittest
from datetime import date

from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.money import Money
from budget_planner.ui.expense_table import (
    TABLE_WIDTH,
    expense_table,
    grouped_expense_table,
)

from tests.helpers import _create_expense

AMOUNT_COLUMN_END = 49  # the Amount column ends here in header, rows and total


def _occurrence(
    merchant="Phone Co", category="utility", amount="35.00",
    due_date=date(2026, 11, 7),
) -> ExpenseOccurrence:
    expense = _create_expense(
        merchant=merchant, category=category, amount=Money.from_str(amount)
    )
    return ExpenseOccurrence(expense=expense, due_date=due_date)


class TestExpenseTable(unittest.TestCase):
    def test_no_occurrences_returns_a_message(self):
        self.assertEqual(expense_table([]), "No expenses found.")

    def test_has_a_header_a_row_and_a_total(self):
        lines = expense_table([_occurrence()]).splitlines()

        self.assertIn("Merchant", lines[0])
        self.assertIn("Phone Co", lines[2])
        self.assertTrue(lines[-1].startswith("Total"))

    def test_row_shows_dollars_and_a_month_day_year_date(self):
        row = expense_table([_occurrence()]).splitlines()[2]

        self.assertIn("$35.00", row)
        self.assertIn("11/07/26", row)

    def test_amounts_line_up_under_the_amount_header(self):
        lines = expense_table([
            _occurrence(amount="5.00"),
            _occurrence(amount="1234.50"),
        ]).splitlines()
        header, rows, total = lines[0], lines[2:4], lines[-1]

        self.assertTrue(header[:AMOUNT_COLUMN_END].endswith("Amount"))
        self.assertTrue(rows[0][:AMOUNT_COLUMN_END].endswith("$5.00"))
        self.assertTrue(rows[1][:AMOUNT_COLUMN_END].endswith("$1,234.50"))
        self.assertEqual(len(total), AMOUNT_COLUMN_END)

    def test_every_row_is_as_wide_as_the_header(self):
        lines = expense_table([_occurrence(), _occurrence(merchant="B")]).splitlines()

        self.assertEqual(len(lines[0]), TABLE_WIDTH)
        self.assertEqual(len(lines[2]), TABLE_WIDTH)
        self.assertEqual(len(lines[3]), TABLE_WIDTH)

    def test_long_merchant_and_category_are_cut_without_breaking_the_layout(self):
        row = expense_table([
            _occurrence(merchant="A Very Long Merchant Name Indeed Corp",
                        category="groceries and household")
        ]).splitlines()[2]

        self.assertEqual(len(row), TABLE_WIDTH)
        self.assertIn("…", row)

    def test_total_is_the_exact_sum_of_the_amounts(self):
        table = expense_table([
            _occurrence(amount="0.10"), _occurrence(amount="0.20"),
        ])

        self.assertTrue(table.splitlines()[-1].endswith("$0.30"))


class TestGroupedExpenseTable(unittest.TestCase):
    def setUp(self):
        self.groups = {
            "health": [_occurrence(merchant="Dentist", category="health")],
            "utility": [
                _occurrence(merchant="Phone", category="utility"),
                _occurrence(merchant="Power", category="utility"),
            ],
        }

    def test_no_groups_returns_a_message(self):
        self.assertEqual(grouped_expense_table({}), "No expenses found.")

    def test_groups_that_are_all_empty_return_a_message(self):
        self.assertEqual(grouped_expense_table({"utility": []}), "No expenses found.")

    def test_each_group_has_a_heading_followed_by_its_rows(self):
        lines = grouped_expense_table(self.groups).splitlines()

        heading = lines.index("[health]")
        self.assertIn("Dentist", lines[heading + 1])
        heading = lines.index("[utility]")
        self.assertIn("Phone", lines[heading + 1])
        self.assertIn("Power", lines[heading + 2])

    def test_has_one_grand_total_across_all_groups(self):
        table = grouped_expense_table(self.groups)

        self.assertEqual(table.count("Total"), 1)
        self.assertTrue(table.splitlines()[-1].endswith("$105.00"))

    def test_empty_group_in_the_middle_still_shows_its_neighbours(self):
        groups = {"a": [_occurrence(merchant="One")], "b": [],
                  "c": [_occurrence(merchant="Two")]}

        table = grouped_expense_table(groups)

        self.assertIn("One", table)
        self.assertIn("Two", table)
