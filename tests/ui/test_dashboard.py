import unittest
from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.ui.dashboard import dashboard
from budget_planner.ui.expense_table import RED

from tests.helpers import _create_expense

TODAY = date(2026, 11, 13)  # a Friday


def _expenses():
    return [
        _create_expense(merchant="Phone Co", category="utility",
                        amount=Money.from_str("35.00"), start_date=date(2026, 1, 7)),
        _create_expense(merchant="Dentist", category="health",
                        amount=Money.from_str("50.00"), start_date=date(2026, 1, 15)),
    ]


class TestDashboard(unittest.TestCase):
    def test_header_names_the_day(self):
        text = dashboard(_expenses(), TODAY)

        self.assertTrue(text.startswith("Budget dashboard - Friday, November 13, 2026"))

    def test_day_of_month_has_no_leading_zero(self):
        text = dashboard(_expenses(), date(2026, 11, 3))

        self.assertIn("Tuesday, November 3, 2026", text)

    def test_sections_appear_in_order(self):
        text = dashboard(_expenses(), TODAY)

        self.assertLess(text.index("Budget dashboard"), text.index("Upcoming expenses"))
        self.assertLess(text.index("Upcoming expenses"), text.index("Spending by category"))

    def test_upcoming_expenses_are_listed_soonest_first_and_not_grouped(self):
        text = dashboard(_expenses(), TODAY)

        self.assertLess(text.index("Dentist"), text.index("Phone Co"))
        self.assertNotIn("[health]", text)

    def test_category_summary_is_for_the_month_of_today(self):
        text = dashboard(_expenses(), TODAY)

        self.assertIn("Spending by category: November 2026", text)
        self.assertIn("$85.00", text)

    def test_the_month_follows_today(self):
        text = dashboard(_expenses(), date(2026, 12, 31))

        self.assertIn("Spending by category: December 2026", text)

    def test_a_weekly_expense_counts_every_week_in_the_summary_but_once_in_the_list(self):
        weekly = _create_expense(
            merchant="Market", category="groceries",
            amount=Money.from_str("40.00"), start_date=date(2026, 10, 5),
            frequency=PaymentFrequency.WEEKLY,
        )

        text = dashboard([weekly], TODAY)

        # Mondays in November 2026: 2, 9, 16, 23, 30
        self.assertIn("$200.00", text)
        self.assertEqual(text.count("Market"), 1)

    def test_an_ended_expense_appears_in_neither_section(self):
        ended = _create_expense(
            merchant="Old gym", start_date=date(2026, 1, 1), end_date=date(2026, 3, 1)
        )

        text = dashboard([ended], TODAY)

        self.assertNotIn("Old gym", text)

    def test_with_no_expenses_both_sections_say_so(self):
        text = dashboard([], TODAY)

        self.assertIn("No expenses found.", text)
        self.assertIn("No expenses in this period.", text)


def _paycheck(check_date: date, amount: str = "1200.00") -> Paycheck:
    return Paycheck(
        source="Acme", check_date=check_date, amount=Money.from_str(amount)
    )


class TestPayWindowSection(unittest.TestCase):
    def setUp(self):
        self.paychecks = [_paycheck(date(2026, 11, 6)), _paycheck(date(2026, 11, 20))]
        self.expenses = _expenses() + [
            _create_expense(merchant="Gym", category="fitness",
                            amount=Money.from_str("29.99"), start_date=date(2026, 1, 20)),
        ]

    def test_shows_the_window_that_contains_today(self):
        text = dashboard(self.expenses, TODAY, self.paychecks)

        self.assertIn("Pay window: 11/06/26 to 11/19/26 (14 days)", text)
        self.assertRegex(text, r"Income\s+\$1,200\.00")

    def test_counts_only_bills_due_inside_the_window(self):
        text = dashboard(self.expenses, TODAY, self.paychecks)

        # Phone is due 11/07 and Dentist 11/15; Gym is due 11/20, the next check.
        self.assertRegex(text, r"Expenses\s+\$85\.00")
        self.assertRegex(text, r"Take home\s+\$1,115\.00")

    def test_comes_after_the_category_summary(self):
        text = dashboard(self.expenses, TODAY, self.paychecks)

        self.assertLess(text.index("Spending by category"), text.index("Pay window:"))

    def test_without_paychecks_it_says_how_to_add_one(self):
        text = dashboard(self.expenses, TODAY)

        self.assertIn("No paychecks entered yet. Add one under Manage Income.", text)

    def test_before_the_first_paycheck_it_says_when_it_arrives(self):
        text = dashboard(self.expenses, TODAY, [_paycheck(date(2026, 12, 1))])

        self.assertIn("Your first paycheck is on 12/01/26.", text)

    def test_when_the_latest_paycheck_is_too_old_it_asks_for_the_next_one(self):
        text = dashboard(self.expenses, TODAY, [_paycheck(date(2026, 10, 1))])

        self.assertIn("No paycheck covers today. The latest was on 10/01/26", text)

    def test_the_other_sections_still_show_without_a_window(self):
        text = dashboard(self.expenses, TODAY)

        self.assertIn("Upcoming expenses", text)
        self.assertIn("Spending by category: November 2026", text)


class TestHighlighting(unittest.TestCase):
    def setUp(self):
        self.paychecks = [_paycheck(date(2026, 11, 6)), _paycheck(date(2026, 11, 20))]

    def lines(self, color):
        text = dashboard(_expenses(), TODAY, self.paychecks, color=color)
        return text.splitlines()

    def test_the_bill_due_inside_the_window_is_red_when_color_is_on(self):
        lines = self.lines(color=True)

        dentist = next(l for l in lines if "Dentist" in l and "$50.00" in l and "11/15/26" in l)
        self.assertTrue(dentist.startswith(RED))

    def test_a_bill_due_after_the_window_is_not_red(self):
        lines = self.lines(color=True)

        phone = next(l for l in lines if l.startswith("Phone Co") or "Phone Co" in l)
        self.assertNotIn(RED, phone)

    def test_a_legend_explains_the_red_rows(self):
        self.assertTrue(any("Red: due in the current pay window" in l
                            for l in self.lines(color=True)))

    def test_without_color_there_are_no_escape_codes_or_legend(self):
        text = dashboard(_expenses(), TODAY, self.paychecks, color=False)

        self.assertNotIn("\x1b", text)
        self.assertNotIn("Red:", text)

    def test_with_no_current_window_nothing_is_red(self):
        text = dashboard(_expenses(), TODAY, [], color=True)

        self.assertNotIn(RED, text)


class TestOverdueOnTheDashboard(unittest.TestCase):
    def setUp(self):
        self.late = _create_expense(
            merchant="NJCLASS", category="loan", amount=Money.from_str("66.99"),
            start_date=date(2026, 10, 7), paid_through=date(2026, 10, 7),
        )

    def test_the_heading_counts_overdue_bills(self):
        text = dashboard([self.late], TODAY)

        self.assertIn("Upcoming expenses (1 overdue)", text)

    def test_the_overdue_bill_is_listed_with_its_missed_date_and_a_marker(self):
        row = next(l for l in dashboard([self.late], TODAY).splitlines() if "NJCLASS" in l)

        self.assertIn("11/07/26", row)
        self.assertTrue(row.endswith("OVERDUE"))

    def test_it_is_listed_before_bills_that_are_not_late(self):
        upcoming = _create_expense(merchant="Phone Co", start_date=date(2026, 1, 15))

        text = dashboard([upcoming, self.late], TODAY)

        self.assertLess(text.index("NJCLASS"), text.index("Phone Co"))

    def test_without_overdue_bills_the_heading_has_no_count(self):
        text = dashboard(_expenses(), TODAY)

        self.assertIn("Upcoming expenses\n", text)
        self.assertNotIn("overdue", text)

    def test_the_pay_window_carries_an_overdue_bill_from_before_the_window(self):
        paychecks = [_paycheck(date(2026, 11, 10)), _paycheck(date(2026, 11, 24))]

        text = dashboard([self.late], TODAY, paychecks)

        self.assertIn("(Expenses include $66.99 overdue from before this window.)", text)
        self.assertRegex(text, r"Expenses\s+\$66\.99")

    def test_an_overdue_bill_inside_the_window_is_counted_once_without_a_note(self):
        paychecks = [_paycheck(date(2026, 11, 6)), _paycheck(date(2026, 11, 20))]

        text = dashboard([self.late], TODAY, paychecks)

        self.assertNotIn("from before this window", text)
        self.assertRegex(text, r"Expenses\s+\$66\.99")

    def test_an_overdue_row_is_red_when_color_is_on(self):
        row = next(l for l in dashboard([self.late], TODAY, color=True).splitlines()
                   if "NJCLASS" in l)

        self.assertTrue(row.startswith(RED))


if __name__ == "__main__":
    unittest.main()


class TestTrackingHint(unittest.TestCase):
    def test_untracked_bills_are_counted_in_a_hint_under_the_list(self):
        text = dashboard(_expenses(), TODAY)

        self.assertIn("2 bill(s) aren't tracked yet", text)
        self.assertIn("Confirm Paid", text)

    def test_the_hint_is_part_of_the_upcoming_section(self):
        text = dashboard(_expenses(), TODAY)

        self.assertLess(text.index("Upcoming expenses"), text.index("aren't tracked"))
        self.assertLess(text.index("aren't tracked"), text.index("Spending by category"))

    def test_tracked_bills_are_not_counted(self):
        tracked = _create_expense(
            merchant="Tracked", start_date=date(2026, 1, 7), paid_through=date(2026, 11, 7)
        )

        self.assertNotIn("aren't tracked", dashboard([tracked], TODAY))

    def test_only_the_untracked_ones_are_counted(self):
        tracked = _create_expense(
            merchant="Tracked", start_date=date(2026, 1, 7), paid_through=date(2026, 11, 7)
        )
        untracked = _create_expense(merchant="Loose", start_date=date(2026, 1, 15))

        self.assertIn("1 bill(s) aren't tracked", dashboard([tracked, untracked], TODAY))

    def test_an_ended_expense_is_not_worth_tracking(self):
        ended = _create_expense(start_date=date(2026, 1, 7), end_date=date(2026, 3, 7))

        self.assertNotIn("aren't tracked", dashboard([ended], TODAY))

    def test_no_expenses_no_hint(self):
        self.assertNotIn("aren't tracked", dashboard([], TODAY))

