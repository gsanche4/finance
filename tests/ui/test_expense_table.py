import unittest
from datetime import date

from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.money import Money
from budget_planner.domain.date_range import DateRange
from budget_planner.ui.expense_table import (
    HIGHLIGHT_NOTE,
    RED,
    RESET,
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


class TestHighlighting(unittest.TestCase):
    WINDOW = DateRange(date(2026, 11, 1), date(2026, 11, 15))

    def setUp(self):
        self.inside = _occurrence(merchant="Inside", due_date=date(2026, 11, 14))
        self.on_the_end_day = _occurrence(merchant="OnEnd", due_date=date(2026, 11, 15))
        self.before = _occurrence(merchant="Before", due_date=date(2026, 10, 31))

    def table(self, color=True, highlight=WINDOW):
        return expense_table(
            [self.inside, self.on_the_end_day, self.before],
            highlight=highlight, color=color,
        ).splitlines()

    def line_for(self, lines, merchant):
        return next(l for l in lines if merchant in l)

    def test_a_row_due_inside_the_range_is_red(self):
        line = self.line_for(self.table(), "Inside")

        self.assertTrue(line.startswith(RED))
        self.assertTrue(line.endswith(RESET))

    def test_the_range_end_day_is_not_highlighted(self):
        self.assertNotIn(RED, self.line_for(self.table(), "OnEnd"))

    def test_a_row_before_the_range_is_not_highlighted(self):
        self.assertNotIn(RED, self.line_for(self.table(), "Before"))

    def test_without_color_nothing_is_highlighted(self):
        self.assertNotIn("\x1b", "\n".join(self.table(color=False)))

    def test_without_a_range_nothing_is_highlighted(self):
        self.assertNotIn("\x1b", "\n".join(self.table(highlight=None)))

    def test_the_legend_is_shown_only_when_a_row_is_highlighted(self):
        with_row = "\n".join(self.table())
        without = expense_table([self.before], highlight=self.WINDOW, color=True)

        self.assertIn(HIGHLIGHT_NOTE, with_row)
        self.assertNotIn(HIGHLIGHT_NOTE, without)

    def test_the_colored_row_is_as_wide_as_the_plain_row(self):
        colored = self.line_for(self.table(), "Inside")
        plain = self.line_for(self.table(color=False), "Inside")

        self.assertEqual(colored.replace(RED, "").replace(RESET, ""), plain)

    def test_a_negative_amount_keeps_its_minus_sign_in_the_table(self):
        row = expense_table([_occurrence(amount="-5.00")]).splitlines()[2]

        self.assertIn("-$5.00", row)



class TestOverdueMarker(unittest.TestCase):
    TODAY = date(2026, 11, 13)

    def occurrence(self, due, merchant="Loan", paid_through=date(2026, 10, 7)):
        expense = _create_expense(
            merchant=merchant, amount=Money.from_str("66.99"),
            start_date=date(2026, 10, 7), paid_through=paid_through,
        )
        return ExpenseOccurrence(expense=expense, due_date=due)

    def lines(self, occurrences, **kwargs):
        return expense_table(occurrences, **kwargs).splitlines()

    def test_a_past_due_unconfirmed_bill_is_marked_overdue(self):
        row = self.lines([self.occurrence(date(2026, 11, 7))], today=self.TODAY)[2]

        self.assertTrue(row.endswith("  OVERDUE"))

    def test_a_bill_due_today_is_not_marked(self):
        row = self.lines([self.occurrence(self.TODAY)], today=self.TODAY)[2]

        self.assertNotIn("OVERDUE", row)

    def test_a_bill_due_later_is_not_marked(self):
        row = self.lines([self.occurrence(date(2026, 12, 7))], today=self.TODAY)[2]

        self.assertNotIn("OVERDUE", row)

    def test_a_confirmed_bill_is_not_marked(self):
        row = self.lines(
            [self.occurrence(date(2026, 11, 7), paid_through=date(2026, 11, 7))],
            today=self.TODAY,
        )[2]

        self.assertNotIn("OVERDUE", row)

    def test_nothing_is_marked_when_today_is_not_given(self):
        row = self.lines([self.occurrence(date(2026, 11, 7))])[2]

        self.assertNotIn("OVERDUE", row)

    def test_an_explanation_is_added_only_when_a_row_is_marked(self):
        marked = "\n".join(self.lines([self.occurrence(date(2026, 11, 7))], today=self.TODAY))
        clean = "\n".join(self.lines([self.occurrence(date(2026, 12, 7))], today=self.TODAY))

        self.assertIn("not confirmed as paid", marked)
        self.assertNotIn("not confirmed as paid", clean)

    def test_the_marked_row_is_red_only_when_color_is_on(self):
        late = [self.occurrence(date(2026, 11, 7))]

        self.assertTrue(self.lines(late, today=self.TODAY, color=True)[2].startswith(RED))
        self.assertNotIn("\x1b", "\n".join(self.lines(late, today=self.TODAY)))

    def test_the_total_still_counts_the_overdue_bill(self):
        text = expense_table([self.occurrence(date(2026, 11, 7))], today=self.TODAY)

        self.assertTrue(text.splitlines()[-2].endswith("$66.99"))

    def test_grouped_tables_mark_overdue_rows_too(self):
        text = grouped_expense_table(
            {"misc": [self.occurrence(date(2026, 11, 7))]}, today=self.TODAY
        )

        self.assertIn("OVERDUE", text)
