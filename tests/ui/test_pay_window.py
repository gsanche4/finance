import re
import unittest
from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.pay_window import pay_window
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.domain.paycheck import Paycheck
from budget_planner.ui.expense_table import RED
from budget_planner.ui.pay_window import pay_window_detail, pay_window_summary

from tests.helpers import _create_expense

NOV_6 = date(2026, 11, 6)
NOV_20 = date(2026, 11, 20)
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _window(income="1200.00", bills=("85.00",)):
    paychecks = [
        Paycheck(source="Acme", check_date=NOV_6, amount=Money.from_str(income)),
        Paycheck(source="Acme", check_date=NOV_20, amount=Money.from_str("1.00")),
    ]
    expenses = [
        _create_expense(
            start_date=date(2026, 11, 7 + index), frequency=PaymentFrequency.ONCE,
            amount=Money.from_str(amount), merchant=f"Bill {index}",
        )
        for index, amount in enumerate(bills)
    ]
    return pay_window(NOV_6, paychecks, expenses)


class TestSummary(unittest.TestCase):
    def test_title_names_the_dates_and_length(self):
        title = pay_window_summary(_window()).splitlines()[0]

        self.assertEqual(title, "Pay window: 11/06/26 to 11/19/26 (14 days)")

    def test_shows_income_expenses_and_take_home(self):
        text = pay_window_summary(_window())

        self.assertRegex(text, r"Income\s+\$1,200\.00")
        self.assertRegex(text, r"Expenses\s+\$85\.00")
        self.assertRegex(text, r"Take home\s+\$1,115\.00")

    def test_amounts_line_up_on_their_right_edge(self):
        lines = pay_window_summary(_window()).splitlines()[1:]

        self.assertEqual({len(line) for line in lines}, {24})

    def test_a_negative_take_home_shows_a_minus_sign(self):
        text = pay_window_summary(_window(income="50.00"))

        self.assertRegex(text, r"Take home\s+-\$35\.00")

    def test_a_window_without_bills_takes_home_the_whole_income(self):
        text = pay_window_summary(_window(bills=()))

        self.assertRegex(text, r"Expenses\s+\$0\.00")
        self.assertRegex(text, r"Take home\s+\$1,200\.00")

    def test_negative_take_home_is_red_only_when_color_is_on(self):
        window = _window(income="50.00")

        self.assertIn(RED, pay_window_summary(window, color=True))
        self.assertNotIn("\x1b", pay_window_summary(window, color=False))

    def test_positive_take_home_is_never_red(self):
        self.assertNotIn("\x1b", pay_window_summary(_window(), color=True))


class TestDetail(unittest.TestCase):
    def test_starts_with_the_summary_and_lists_the_expenses_due(self):
        text = pay_window_detail(_window(bills=("40.00", "45.00")))

        self.assertTrue(text.startswith("Pay window: 11/06/26"))
        self.assertIn("Bill 0", text)
        self.assertIn("Bill 1", text)
        self.assertLess(text.index("Take home"), text.index("Merchant"))

    def test_without_expenses_it_says_none_were_found(self):
        self.assertIn("No expenses found.", pay_window_detail(_window(bills=())))

    def test_plain_text_has_no_color_codes(self):
        self.assertEqual(ANSI.sub("", pay_window_detail(_window())), pay_window_detail(_window()))


class TestCarriedOverdue(unittest.TestCase):
    TODAY = date(2026, 11, 13)

    def window(self):
        from budget_planner.domain.pay_window import current_pay_window
        late = _create_expense(
            merchant="NJCLASS", amount=Money.from_str("66.99"),
            start_date=date(2026, 10, 7), paid_through=date(2026, 10, 7),
        )
        paychecks = [
            Paycheck(source="Acme", check_date=date(2026, 11, 10), amount=Money.from_str("1000.00")),
            Paycheck(source="Acme", check_date=date(2026, 11, 24), amount=Money.from_str("1.00")),
        ]
        return current_pay_window(paychecks, [late], self.TODAY)

    def test_the_summary_says_how_much_of_the_expenses_is_overdue(self):
        text = pay_window_summary(self.window())

        self.assertIn("(Expenses include $66.99 overdue from before this window.)", text)

    def test_the_summary_has_no_note_without_carried_bills(self):
        self.assertNotIn("overdue", pay_window_summary(_window()))

    def test_the_detail_lists_the_carried_bill_with_a_marker(self):
        text = pay_window_detail(self.window(), today=self.TODAY)

        row = next(l for l in text.splitlines() if "NJCLASS" in l)
        self.assertTrue(row.endswith("OVERDUE"))
        self.assertIn("11/07/26", row)

    def test_take_home_already_has_the_overdue_bill_taken_out(self):
        text = pay_window_summary(self.window())

        self.assertRegex(text, r"Take home\s+\$933\.01")


if __name__ == "__main__":
    unittest.main()
