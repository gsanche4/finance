import re
import unittest
from datetime import date

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.forecast import Forecast, ForecastRow
from budget_planner.domain.money import Money
from budget_planner.ui.expense_table import RED
from budget_planner.ui.forecast_table import NOTE, TABLE_WIDTH, forecast_table

RANGE = DateRange(date(2026, 11, 13), date(2027, 2, 13))
AMOUNT_END = 22 + 13   # the Income column ends here
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _row(start, end, income, expenses) -> ForecastRow:
    return ForecastRow(
        date_range=DateRange(start, end),
        income=Money.from_str(income),
        expenses=Money.from_str(expenses),
    )


def _forecast() -> Forecast:
    return Forecast(rows=[
        _row(date(2026, 11, 13), date(2026, 12, 1), "0.00", "210.00"),
        _row(date(2026, 12, 1), date(2027, 1, 1), "1550.00", "320.00"),
    ])


class TestForecastTable(unittest.TestCase):
    def lines(self, by_check=False, color=False):
        return forecast_table(_forecast(), RANGE, by_check, color).splitlines()

    def test_title_names_the_grouping_and_the_range(self):
        self.assertEqual(
            self.lines()[0], "Forecast by month: 11/13/26 to 02/12/27"
        )
        self.assertTrue(self.lines(by_check=True)[0].startswith("Forecast by check:"))

    def test_has_a_header_one_line_per_row_and_a_total(self):
        lines = self.lines()

        self.assertIn("Period", lines[1])
        self.assertIn("Income", lines[1])
        self.assertIn("Expenses", lines[1])
        self.assertIn("Net", lines[1])
        self.assertTrue(lines[-2].startswith("Total"))

    def test_a_partial_month_shows_its_dates_and_a_full_month_its_name(self):
        lines = self.lines()

        self.assertTrue(lines[3].startswith("11/13/26 to 11/30/26"))
        self.assertTrue(lines[4].startswith("December 2026"))

    def test_each_row_shows_income_expenses_and_net(self):
        december = self.lines()[4]

        self.assertIn("$1,550.00", december)
        self.assertIn("$320.00", december)
        self.assertIn("$1,230.00", december)

    def test_a_negative_net_has_a_minus_sign(self):
        self.assertIn("-$210.00", self.lines()[3])

    def test_the_total_row_adds_the_rows(self):
        total = self.lines()[-2]

        self.assertIn("$1,550.00", total)
        self.assertIn("$530.00", total)
        self.assertIn("$1,020.00", total)

    def test_amount_columns_line_up_on_their_right_edges(self):
        lines = self.lines()
        header, row, total = lines[1], lines[4], lines[-2]

        for line in (header, row, total):
            self.assertEqual(len(line), TABLE_WIDTH)
        self.assertTrue(header[:AMOUNT_END].endswith("Income"))
        self.assertTrue(row[:AMOUNT_END].endswith("$1,550.00"))

    def test_ends_with_the_note_about_entered_paychecks(self):
        self.assertEqual(self.lines()[-1], NOTE)

    def test_negative_net_is_red_only_when_color_is_on(self):
        colored = "\n".join(self.lines(color=True))
        plain = "\n".join(self.lines(color=False))

        self.assertIn(RED, colored)
        self.assertNotIn("\x1b", plain)

    def test_coloring_does_not_change_the_visible_text(self):
        self.assertEqual(
            ANSI.sub("", "\n".join(self.lines(color=True))),
            "\n".join(self.lines(color=False)),
        )

    def test_no_rows_says_there_are_no_pay_windows(self):
        text = forecast_table(Forecast(rows=[]), RANGE, by_check=True)

        self.assertIn("No pay windows in this period.", text)
        self.assertIn("Manage Income", text)

    def test_a_check_window_row_shows_its_whole_dates(self):
        forecast = Forecast(rows=[
            _row(date(2026, 11, 6), date(2026, 11, 20), "1200.00", "85.00"),
        ])

        row = forecast_table(forecast, RANGE, by_check=True).splitlines()[3]

        self.assertTrue(row.startswith("11/06/26 to 11/19/26"))


class TestOverdueRow(unittest.TestCase):
    def forecast(self, overdue):
        return Forecast(
            rows=[_row(date(2026, 11, 13), date(2026, 12, 1), "1000.00", "200.00")],
            overdue=Money.from_str(overdue),
        )

    def lines(self, overdue="50.00"):
        return forecast_table(self.forecast(overdue), RANGE, by_check=False).splitlines()

    def test_unpaid_past_bills_get_their_own_first_row(self):
        row = self.lines()[3]

        self.assertTrue(row.startswith("Overdue (unpaid)"))
        self.assertIn("$50.00", row)
        self.assertIn("-$50.00", row)

    def test_the_total_includes_the_overdue_amount(self):
        total = self.lines()[-2]

        self.assertIn("$250.00", total)
        self.assertIn("$750.00", total)

    def test_without_overdue_bills_there_is_no_such_row(self):
        text = "\n".join(self.lines(overdue="0.00"))

        self.assertNotIn("Overdue", text)


if __name__ == "__main__":
    unittest.main()
