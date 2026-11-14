import unittest
from datetime import date
from decimal import Decimal

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.money import Money
from budget_planner.domain.summary import CategorySummary, CategoryTotal
from budget_planner.ui.category_summary import (
    TABLE_WIDTH,
    category_summary_table,
)

NOVEMBER = DateRange.month(2026, 11)
TOTAL_COLUMN_END = 33   # category 20 + space + total 12
SHARE_COLUMN_END = 42


def _summary(*rows) -> CategorySummary:
    categories = [
        CategoryTotal(name, Money.from_str(total), Decimal(share))
        for name, total, share in rows
    ]
    grand = sum((c.total for c in categories), Money.zero())
    return CategorySummary(categories=categories, grand_total=grand)


class TestCategorySummaryTable(unittest.TestCase):
    def setUp(self):
        self.summary = _summary(
            ("health", "50.00", "43.5"),
            ("utility", "1234.50", "30.4"),
        )

    def lines(self):
        return category_summary_table(self.summary, NOVEMBER).splitlines()

    def test_title_names_the_month(self):
        self.assertEqual(self.lines()[0], "Spending by category: November 2026")

    def test_a_row_shows_the_category_total_and_share(self):
        row = next(l for l in self.lines() if l.startswith("health"))

        self.assertIn("$50.00", row)
        self.assertIn("43.5%", row)

    def test_totals_line_up_under_the_total_header(self):
        lines = self.lines()
        header = lines[1]
        health = next(l for l in lines if l.startswith("health"))
        utility = next(l for l in lines if l.startswith("utility"))

        self.assertTrue(header[:TOTAL_COLUMN_END].endswith("Total"))
        self.assertTrue(health[:TOTAL_COLUMN_END].endswith("$50.00"))
        self.assertTrue(utility[:TOTAL_COLUMN_END].endswith("$1,234.50"))

    def test_shares_line_up_under_the_share_header(self):
        lines = self.lines()

        self.assertTrue(lines[1].endswith("Share"))
        self.assertEqual(len(lines[1]), SHARE_COLUMN_END)
        self.assertTrue(next(l for l in lines if l.startswith("health")).endswith("43.5%"))

    def test_the_last_line_is_the_grand_total_without_a_share(self):
        last = self.lines()[-1]

        self.assertTrue(last.startswith("Total"))
        self.assertTrue(last.endswith("$1,284.50"))
        self.assertNotIn("%", last)

    def test_separator_lines_span_the_table(self):
        separators = [l for l in self.lines() if set(l) == {"-"}]

        self.assertEqual(len(separators), 2)
        self.assertTrue(all(len(l) == TABLE_WIDTH for l in separators))

    def test_no_categories_says_there_is_nothing_in_the_period(self):
        text = category_summary_table(_summary(), NOVEMBER)

        self.assertIn("No expenses in this period.", text)
        self.assertIn("November 2026", text)

    def test_a_long_category_is_cut_without_breaking_the_layout(self):
        summary = _summary(("a category name that is far too long", "5.00", "100.0"))

        row = category_summary_table(summary, NOVEMBER).splitlines()[3]

        self.assertTrue(row.startswith("a category name tha…"))
        self.assertEqual(len(row), SHARE_COLUMN_END)

    def test_a_range_that_is_not_a_month_shows_its_first_and_last_day(self):
        window = DateRange(date(2026, 11, 5), date(2026, 12, 5))

        title = category_summary_table(self.summary, window).splitlines()[0]

        self.assertEqual(title, "Spending by category: 11/05/26 to 12/04/26")


if __name__ == "__main__":
    unittest.main()
