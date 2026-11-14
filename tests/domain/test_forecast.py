import unittest
from datetime import date

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.forecast import forecast_by_check, forecast_by_month
from budget_planner.domain.money import Money
from budget_planner.domain.pay_window import pay_window
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.domain.paycheck import Paycheck

from tests.helpers import _create_expense


def _paycheck(check_date: date, amount: str = "1000.00", source: str = "Acme"):
    return Paycheck(
        source=source, check_date=check_date, amount=Money.from_str(amount)
    )


def _bill(due: date, amount: str = "10.00", merchant: str = "Bill"):
    """A one-time expense due on `due`."""
    return _create_expense(
        start_date=due, frequency=PaymentFrequency.ONCE,
        amount=Money.from_str(amount), merchant=merchant,
    )


def _spans(forecast):
    return [(row.date_range.start, row.date_range.end) for row in forecast.rows]


class TestForecastByMonth(unittest.TestCase):
    def test_one_row_per_calendar_month(self):
        forecast = forecast_by_month(
            [], [], DateRange(date(2026, 11, 1), date(2027, 2, 1))
        )

        self.assertEqual(_spans(forecast), [
            (date(2026, 11, 1), date(2026, 12, 1)),
            (date(2026, 12, 1), date(2027, 1, 1)),
            (date(2027, 1, 1), date(2027, 2, 1)),
        ])

    def test_the_first_and_last_months_are_partial_when_the_range_starts_mid_month(self):
        forecast = forecast_by_month(
            [], [], DateRange(date(2026, 11, 13), date(2027, 1, 13))
        )

        self.assertEqual(_spans(forecast), [
            (date(2026, 11, 13), date(2026, 12, 1)),
            (date(2026, 12, 1), date(2027, 1, 1)),
            (date(2027, 1, 1), date(2027, 1, 13)),
        ])

    def test_a_bill_is_counted_in_the_month_it_falls_due(self):
        bills = [_bill(date(2026, 11, 30), "5.00"), _bill(date(2026, 12, 1), "7.00")]

        forecast = forecast_by_month(
            bills, [], DateRange(date(2026, 11, 1), date(2027, 1, 1))
        )

        self.assertEqual(
            [row.expenses for row in forecast.rows],
            [Money.from_str("5.00"), Money.from_str("7.00")],
        )

    def test_a_paycheck_is_counted_in_the_month_of_its_check_date(self):
        paychecks = [_paycheck(date(2026, 11, 30), "100.00"),
                     _paycheck(date(2026, 12, 1), "200.00")]

        forecast = forecast_by_month(
            [], paychecks, DateRange(date(2026, 11, 1), date(2027, 1, 1))
        )

        self.assertEqual(
            [row.income for row in forecast.rows],
            [Money.from_str("100.00"), Money.from_str("200.00")],
        )

    def test_things_before_the_range_starts_are_not_counted(self):
        forecast = forecast_by_month(
            [_bill(date(2026, 11, 5))], [_paycheck(date(2026, 11, 5))],
            DateRange(date(2026, 11, 13), date(2026, 12, 1)),
        )

        self.assertEqual(forecast.total_income, Money.zero())
        self.assertEqual(forecast.total_expenses, Money.zero())

    def test_things_on_the_range_end_day_are_not_counted(self):
        forecast = forecast_by_month(
            [_bill(date(2026, 12, 1))], [_paycheck(date(2026, 12, 1))],
            DateRange(date(2026, 11, 1), date(2026, 12, 1)),
        )

        self.assertEqual(forecast.total_income, Money.zero())
        self.assertEqual(forecast.total_expenses, Money.zero())

    def test_a_weekly_expense_counts_every_week(self):
        weekly = _create_expense(
            start_date=date(2026, 11, 2), frequency=PaymentFrequency.WEEKLY,
            amount=Money.from_str("10.00"),
        )

        forecast = forecast_by_month(
            [weekly], [], DateRange(date(2026, 11, 1), date(2026, 12, 1))
        )

        # Mondays: 2, 9, 16, 23, 30
        self.assertEqual(forecast.rows[0].expenses, Money.from_str("50.00"))

    def test_a_monthly_expense_appears_every_month_until_it_ends(self):
        monthly = _create_expense(
            start_date=date(2026, 1, 15), end_date=date(2026, 12, 15),
            amount=Money.from_str("20.00"),
        )

        forecast = forecast_by_month(
            [monthly], [], DateRange(date(2026, 11, 1), date(2027, 2, 1))
        )

        self.assertEqual(
            [row.expenses for row in forecast.rows],
            [Money.from_str("20.00"), Money.from_str("20.00"), Money.zero()],
        )

    def test_a_month_with_no_paycheck_shows_zero_income(self):
        forecast = forecast_by_month(
            [_bill(date(2026, 12, 5), "30.00")], [_paycheck(date(2026, 11, 6))],
            DateRange(date(2026, 11, 1), date(2027, 1, 1)),
        )

        self.assertEqual(forecast.rows[1].income, Money.zero())

    def test_each_row_nets_income_minus_expenses(self):
        forecast = forecast_by_month(
            [_bill(date(2026, 11, 10), "30.00")], [_paycheck(date(2026, 11, 6), "100.00")],
            DateRange(date(2026, 11, 1), date(2026, 12, 1)),
        )

        self.assertEqual(forecast.rows[0].net, Money.from_str("70.00"))

    def test_a_row_can_be_negative(self):
        forecast = forecast_by_month(
            [_bill(date(2026, 11, 10), "30.00")], [],
            DateRange(date(2026, 11, 1), date(2026, 12, 1)),
        )

        self.assertEqual(forecast.rows[0].net, Money.from_str("-30.00"))

    def test_totals_add_up_the_rows(self):
        forecast = forecast_by_month(
            [_bill(date(2026, 11, 10), "30.00"), _bill(date(2026, 12, 10), "20.50")],
            [_paycheck(date(2026, 11, 6), "100.00"), _paycheck(date(2026, 12, 4), "40.00")],
            DateRange(date(2026, 11, 1), date(2027, 1, 1)),
        )

        self.assertEqual(forecast.total_income, Money.from_str("140.00"))
        self.assertEqual(forecast.total_expenses, Money.from_str("50.50"))
        self.assertEqual(forecast.total_net, Money.from_str("89.50"))

    def test_an_empty_range_has_no_rows_and_zero_totals(self):
        forecast = forecast_by_month(
            [_bill(date(2026, 11, 10))], [], DateRange(date(2026, 11, 1), date(2026, 11, 1))
        )

        self.assertEqual(forecast.rows, [])
        self.assertEqual(forecast.total_net, Money.zero())


class TestForecastByCheck(unittest.TestCase):
    def setUp(self):
        self.paychecks = [
            _paycheck(date(2026, 11, 6), "1000.00"),
            _paycheck(date(2026, 11, 20), "1100.00"),
            _paycheck(date(2026, 12, 4), "1200.00"),
        ]

    def test_one_row_per_window_that_overlaps_the_range(self):
        forecast = forecast_by_check(
            [], self.paychecks, DateRange(date(2026, 11, 13), date(2026, 12, 13))
        )

        self.assertEqual(_spans(forecast), [
            (date(2026, 11, 6), date(2026, 11, 20)),
            (date(2026, 11, 20), date(2026, 12, 4)),
            (date(2026, 12, 4), date(2027, 1, 4)),
        ])

    def test_windows_are_whole_not_cut_at_the_edges_of_the_range(self):
        forecast = forecast_by_check(
            [], self.paychecks, DateRange(date(2026, 11, 13), date(2026, 11, 14))
        )

        self.assertEqual(_spans(forecast), [(date(2026, 11, 6), date(2026, 11, 20))])

    def test_a_window_that_ended_before_the_range_is_left_out(self):
        forecast = forecast_by_check(
            [], self.paychecks, DateRange(date(2026, 11, 20), date(2026, 12, 4))
        )

        self.assertEqual(_spans(forecast), [(date(2026, 11, 20), date(2026, 12, 4))])

    def test_a_window_that_starts_on_the_range_end_day_is_left_out(self):
        forecast = forecast_by_check(
            [], self.paychecks, DateRange(date(2026, 11, 6), date(2026, 11, 20))
        )

        self.assertEqual(_spans(forecast), [(date(2026, 11, 6), date(2026, 11, 20))])

    def test_each_row_matches_the_pay_window_for_that_check(self):
        bills = [_bill(date(2026, 11, 10), "40.00"), _bill(date(2026, 11, 25), "60.00")]

        forecast = forecast_by_check(
            bills, self.paychecks, DateRange(date(2026, 11, 6), date(2026, 12, 4))
        )

        for row, check in zip(forecast.rows, [date(2026, 11, 6), date(2026, 11, 20)]):
            window = pay_window(check, self.paychecks, bills)
            self.assertEqual(row.income, window.income)
            self.assertEqual(row.expenses, window.expenses_total)

    def test_a_bill_on_a_check_date_goes_to_the_window_that_starts_there(self):
        forecast = forecast_by_check(
            [_bill(date(2026, 11, 20), "40.00")], self.paychecks,
            DateRange(date(2026, 11, 6), date(2026, 12, 4)),
        )

        self.assertEqual(
            [row.expenses for row in forecast.rows],
            [Money.zero(), Money.from_str("40.00")],
        )

    def test_the_last_window_covers_one_month(self):
        forecast = forecast_by_check(
            [], self.paychecks, DateRange(date(2026, 12, 10), date(2027, 1, 1))
        )

        self.assertEqual(_spans(forecast), [(date(2026, 12, 4), date(2027, 1, 4))])

    def test_a_later_paycheck_outside_the_range_still_ends_the_window(self):
        forecast = forecast_by_check(
            [], self.paychecks, DateRange(date(2026, 11, 8), date(2026, 11, 9))
        )

        self.assertEqual(forecast.rows[0].date_range.end, date(2026, 11, 20))

    def test_paychecks_on_the_same_day_make_one_row_with_their_income_added(self):
        paychecks = self.paychecks + [_paycheck(date(2026, 11, 6), "300.00", "Side gig")]

        forecast = forecast_by_check(
            [], paychecks, DateRange(date(2026, 11, 6), date(2026, 11, 7))
        )

        self.assertEqual(len(forecast.rows), 1)
        self.assertEqual(forecast.rows[0].income, Money.from_str("1300.00"))

    def test_periods_beyond_the_last_paycheck_do_not_appear(self):
        forecast = forecast_by_check(
            [], self.paychecks, DateRange(date(2027, 3, 1), date(2027, 4, 1))
        )

        self.assertEqual(forecast.rows, [])

    def test_with_no_paychecks_there_are_no_rows(self):
        forecast = forecast_by_check(
            [_bill(date(2026, 11, 10))], [], DateRange(date(2026, 11, 1), date(2026, 12, 1))
        )

        self.assertEqual(forecast.rows, [])

    def test_an_empty_range_has_no_rows(self):
        forecast = forecast_by_check(
            [], self.paychecks, DateRange(date(2026, 11, 10), date(2026, 11, 10))
        )

        self.assertEqual(forecast.rows, [])

    def test_totals_add_up_the_rows(self):
        bills = [_bill(date(2026, 11, 10), "40.00"), _bill(date(2026, 11, 25), "60.00")]

        forecast = forecast_by_check(
            bills, self.paychecks, DateRange(date(2026, 11, 6), date(2026, 12, 4))
        )

        self.assertEqual(forecast.total_income, Money.from_str("2100.00"))
        self.assertEqual(forecast.total_expenses, Money.from_str("100.00"))
        self.assertEqual(forecast.total_net, Money.from_str("2000.00"))


def _late_weekly():
    """Weekly $10, due 10/23, 10/30, 11/6, 11/13, 11/20 ...; paid through 10/16."""
    return _create_expense(
        start_date=date(2026, 10, 2), frequency=PaymentFrequency.WEEKLY,
        amount=Money.from_str("10.00"), paid_through=date(2026, 10, 16),
    )


class TestForecastOverdue(unittest.TestCase):
    TODAY = date(2026, 11, 13)

    def test_by_month_adds_the_unpaid_past_bills_as_a_separate_amount(self):
        forecast = forecast_by_month(
            [_late_weekly()], [], DateRange(self.TODAY, date(2026, 12, 1)), self.TODAY
        )

        # Overdue: 10/23, 10/30, 11/6 (before today). Rows: 11/13 and 11/20, 11/27.
        self.assertEqual(forecast.overdue, Money.from_str("30.00"))
        self.assertEqual(forecast.rows[0].expenses, Money.from_str("30.00"))

    def test_the_totals_include_the_overdue_amount(self):
        forecast = forecast_by_month(
            [_late_weekly()], [_paycheck(date(2026, 11, 20), "100.00")],
            DateRange(self.TODAY, date(2026, 12, 1)), self.TODAY,
        )

        self.assertEqual(forecast.total_expenses, Money.from_str("60.00"))
        self.assertEqual(forecast.total_net, Money.from_str("40.00"))

    def test_without_today_there_is_no_overdue_amount(self):
        forecast = forecast_by_month(
            [_late_weekly()], [], DateRange(self.TODAY, date(2026, 12, 1))
        )

        self.assertEqual(forecast.overdue, Money.zero())

    def test_nothing_confirmed_means_no_overdue_amount(self):
        untracked = _create_expense(
            start_date=date(2026, 10, 2), frequency=PaymentFrequency.WEEKLY,
        )

        forecast = forecast_by_month(
            [untracked], [], DateRange(self.TODAY, date(2026, 12, 1)), self.TODAY
        )

        self.assertEqual(forecast.overdue, Money.zero())

    def test_by_check_does_not_count_overdue_bills_a_window_already_covers(self):
        paychecks = [_paycheck(date(2026, 11, 6)), _paycheck(date(2026, 11, 20))]

        forecast = forecast_by_check(
            [_late_weekly()], paychecks,
            DateRange(self.TODAY, date(2026, 11, 20)), self.TODAY,
        )

        # The window 11/6-11/19 holds the overdue 11/6; only 10/23 and 10/30 are outside.
        self.assertEqual(forecast.overdue, Money.from_str("20.00"))

    def test_by_check_rows_are_unchanged_by_the_overdue_amount(self):
        paychecks = [_paycheck(date(2026, 11, 6)), _paycheck(date(2026, 11, 20))]

        with_today = forecast_by_check(
            [_late_weekly()], paychecks, DateRange(self.TODAY, date(2026, 11, 20)), self.TODAY
        )
        without = forecast_by_check(
            [_late_weekly()], paychecks, DateRange(self.TODAY, date(2026, 11, 20))
        )

        self.assertEqual(with_today.rows, without.rows)


if __name__ == "__main__":
    unittest.main()
