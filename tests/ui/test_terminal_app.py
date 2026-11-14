import contextlib
import io
import tempfile
import unittest
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
from pathlib import Path
from uuid import UUID

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.money import Money
from budget_planner.storage.card_csv import load_cards
from budget_planner.domain.confirmation import first_unconfirmed, overdue_occurrences
from budget_planner.storage.expense_csv import load_expenses
from budget_planner.storage.paycheck_csv import load_paychecks
from budget_planner.ui.expense_form import NEW_CATEGORY
from budget_planner.ui.terminal_app import TerminalApp

from tests.ui.helpers import KEEP, FakeInquirer

EXPENSES_HEADER = (
    "id,start_date,end_date,frequency,category,merchant,description,amount,card_id\n"
)
PAID_HEADER = EXPENSES_HEADER.rstrip("\n") + ",paid_through\n"
PHONE = "11111111-1111-4111-8111-111111111111"
DENTIST = "22222222-2222-4222-8222-222222222222"
GYM = "33333333-3333-4333-8333-333333333333"
EVERYDAY = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
TRAVEL = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
PAY_A = "aaaa0001-0000-4000-8000-000000000001"
PAY_B = "aaaa0002-0000-4000-8000-000000000002"

PHONE_NAME = "Phone Co - Phone ($35.00)"
DENTIST_NAME = "Dentist - health ($50.00)"
GYM_NAME = "Gym - Monthly ($29.99)"


class TerminalAppTestCase(unittest.TestCase):
    """A TerminalApp on throwaway data: three expenses and two cards."""

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        directory = Path(temp_dir.name)
        self.expenses_path = directory / "expenses.csv"
        self.cards_path = directory / "cards.csv"
        self.expenses_path.write_text(
            EXPENSES_HEADER
            + f"{PHONE},2026-01-07,,monthly,utility,Phone Co,Phone,35.00,{EVERYDAY}\n"
            + f"{DENTIST},2026-01-15,,monthly,health,Dentist,,50.00,\n"
            + f"{GYM},2026-01-20,,monthly,fitness,Gym,Monthly,29.99,{EVERYDAY}\n",
            encoding="utf-8",
        )
        self.cards_path.write_text(
            f"id,nickname\n{EVERYDAY},Everyday card\n{TRAVEL},Travel card\n",
            encoding="utf-8",
        )
        # Two paychecks around today: a 14-day window that contains today.
        today = date.today()
        self.paychecks_path = directory / "paychecks.csv"
        self.paychecks_path.write_text(
            "id,source,check_date,amount\n"
            f"{PAY_A},Acme,{today - timedelta(days=3)},1200.00\n"
            f"{PAY_B},Acme,{today + timedelta(days=11)},1250.00\n",
            encoding="utf-8",
        )
        self.app = TerminalApp(
            self.expenses_path, self.cards_path, self.paychecks_path
        )

    def run_action(self, action, *answers) -> str:
        """Run `action` with scripted answers; returns what it printed."""
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), FakeInquirer(*answers):
            action()
        return printed.getvalue()

    def expense(self, expense_id: str):
        return next(e for e in load_expenses(self.expenses_path)
                    if str(e.id) == expense_id)

    def card_ids(self):
        return {str(c.id): c.nickname for c in load_cards(self.cards_path)}


class TestViewExpenseDetails(TerminalAppTestCase):
    def test_shows_the_expense_with_its_card_nickname(self):
        output = self.run_action(self.app.show_expense_details, PHONE_NAME)

        self.assertIn("Phone Co - Phone", output)
        self.assertIn("Everyday card", output)

    def test_expense_without_a_card_says_so(self):
        output = self.run_action(self.app.show_expense_details, DENTIST_NAME)

        self.assertIn("(no card)", output)

    def test_cancelling_shows_nothing(self):
        output = self.run_action(self.app.show_expense_details, "Cancel")

        self.assertEqual(output.strip(), "")


class TestViewUpcomingExpenses(TerminalAppTestCase):
    def test_grouped_by_card_shows_a_heading_per_card(self):
        output = self.run_action(self.app.show_upcoming_expenses, "By card")

        self.assertIn("[Everyday card]", output)
        self.assertIn("[(no card)]", output)

    def test_grouped_by_category_shows_a_heading_per_category(self):
        output = self.run_action(self.app.show_upcoming_expenses, "By category")

        self.assertIn("[fitness]", output)
        self.assertIn("[utility]", output)


class TestAddExpense(TerminalAppTestCase):
    def test_new_expense_is_saved_with_its_card(self):
        self.run_action(
            self.app.add_expense,
            "Car wash", "Weekly", "12.00", NEW_CATEGORY, "auto",
            "Travel card", "weekly", "2026-11-02", "",
        )

        added = load_expenses(self.expenses_path)[-1]
        self.assertEqual(added.merchant, "Car wash")
        self.assertEqual(added.card_id, UUID(TRAVEL))
        self.assertEqual(len(load_expenses(self.expenses_path)), 4)

    def test_the_existing_expenses_are_kept(self):
        self.run_action(
            self.app.add_expense,
            "Car wash", "", "12.00", "health", "(no card)",
            "monthly", "2026-11-02", "",
        )

        merchants = [e.merchant for e in load_expenses(self.expenses_path)]
        self.assertEqual(merchants, ["Phone Co", "Dentist", "Gym", "Car wash"])


class TestEditExpense(TerminalAppTestCase):
    def test_changing_the_amount_keeps_everything_else(self):
        output = self.run_action(
            self.app.edit_expense,
            PHONE_NAME, KEEP, KEEP, "40.00", KEEP, KEEP, KEEP, KEEP, KEEP, KEEP,
        )

        edited = self.expense(PHONE)
        self.assertEqual(edited.amount, Money.from_str("40.00"))
        self.assertEqual(edited.card_id, UUID(EVERYDAY))
        self.assertEqual(edited.category, "utility")
        self.assertEqual(edited.start_date, date(2026, 1, 7))
        self.assertIn("Updated", output)

    def test_the_card_can_be_changed(self):
        self.run_action(
            self.app.edit_expense,
            PHONE_NAME, KEEP, KEEP, KEEP, KEEP, "Travel card",
            KEEP, KEEP, KEEP, KEEP,
        )

        self.assertEqual(self.expense(PHONE).card_id, UUID(TRAVEL))

    def test_the_card_can_be_removed(self):
        self.run_action(
            self.app.edit_expense,
            PHONE_NAME, KEEP, KEEP, KEEP, KEEP, "(no card)", KEEP, KEEP, KEEP, KEEP,
        )

        self.assertIsNone(self.expense(PHONE).card_id)

    def test_the_position_in_the_file_is_kept(self):
        self.run_action(
            self.app.edit_expense,
            DENTIST_NAME, KEEP, KEEP, "60.00", KEEP, KEEP, KEEP, KEEP, KEEP, KEEP,
        )

        merchants = [e.merchant for e in load_expenses(self.expenses_path)]
        self.assertEqual(merchants, ["Phone Co", "Dentist", "Gym"])

    def test_cancelling_changes_nothing(self):
        before = self.expenses_path.read_text()

        self.run_action(self.app.edit_expense, "Cancel")

        self.assertEqual(self.expenses_path.read_text(), before)


class TestDeleteExpense(TerminalAppTestCase):
    def test_confirming_removes_only_that_expense(self):
        output = self.run_action(self.app.delete_expense, DENTIST_NAME, True)

        merchants = [e.merchant for e in load_expenses(self.expenses_path)]
        self.assertEqual(merchants, ["Phone Co", "Gym"])
        self.assertIn("Deleted", output)

    def test_declining_keeps_everything(self):
        before = self.expenses_path.read_text()

        output = self.run_action(self.app.delete_expense, DENTIST_NAME, False)

        self.assertEqual(self.expenses_path.read_text(), before)
        self.assertIn("Nothing was deleted", output)

    def test_cancelling_at_the_picker_keeps_everything(self):
        before = self.expenses_path.read_text()

        self.run_action(self.app.delete_expense, "Cancel")

        self.assertEqual(self.expenses_path.read_text(), before)


class TestCards(TerminalAppTestCase):
    def test_adding_a_card(self):
        self.run_action(self.app.add_card, "Gas card")

        self.assertIn("Gas card", self.card_ids().values())
        self.assertEqual(len(self.card_ids()), 3)

    def test_adding_the_first_card_creates_the_file(self):
        self.cards_path.unlink()

        self.run_action(self.app.add_card, "Gas card")

        self.assertEqual(list(self.card_ids().values()), ["Gas card"])

    def test_renaming_a_card_keeps_it_on_its_expenses(self):
        self.run_action(self.app.rename_card, "Everyday card", "Daily driver")

        self.assertEqual(self.card_ids()[EVERYDAY], "Daily driver")
        self.assertEqual(self.expense(PHONE).card_id, UUID(EVERYDAY))
        details = self.run_action(self.app.show_expense_details, PHONE_NAME)
        self.assertIn("Daily driver", details)

    def test_deleting_a_card_clears_it_from_its_expenses(self):
        with contextlib.redirect_stdout(io.StringIO()), FakeInquirer(
            "Everyday card", True
        ) as fake:
            self.app.delete_card()

        self.assertIn("2 expense(s)", fake.messages[-1])
        self.assertNotIn(EVERYDAY, self.card_ids())
        self.assertIn(TRAVEL, self.card_ids())
        self.assertIsNone(self.expense(PHONE).card_id)
        self.assertIsNone(self.expense(GYM).card_id)

    def test_declining_to_delete_a_card_keeps_it_and_its_expenses(self):
        self.run_action(self.app.delete_card, "Everyday card", False)

        self.assertIn(EVERYDAY, self.card_ids())
        self.assertEqual(self.expense(PHONE).card_id, UUID(EVERYDAY))

    def test_deleting_a_card_nobody_uses_does_not_touch_the_expenses(self):
        before = self.expenses_path.read_text()

        self.run_action(self.app.delete_card, "Travel card", True)

        self.assertNotIn(TRAVEL, self.card_ids())
        self.assertEqual(self.expenses_path.read_text(), before)

    def test_with_no_cards_the_picker_says_so(self):
        self.cards_path.unlink()

        output = self.run_action(self.app.rename_card)

        self.assertIn("no cards yet", output)


class TestCategorySummary(TerminalAppTestCase):
    MONTH = "Which month? (YYYY-MM, blank for this month)"

    def test_shows_each_category_with_its_total_and_share_for_the_month(self):
        output = self.run_action(self.app.show_category_summary, "2026-11")

        self.assertIn("Spending by category: November 2026", output)
        self.assertIn("health", output)
        self.assertIn("$50.00", output)
        self.assertIn("43.5%", output)
        self.assertIn("$114.99", output)

    def test_biggest_category_is_listed_first(self):
        output = self.run_action(self.app.show_category_summary, "2026-11")

        self.assertLess(output.index("health"), output.index("utility"))
        self.assertLess(output.index("utility"), output.index("fitness"))

    def test_blank_means_the_current_month(self):
        output = self.run_action(self.app.show_category_summary, "")

        self.assertIn(date.today().strftime("%B %Y"), output)

    def test_a_month_before_any_expense_started_has_nothing_to_show(self):
        output = self.run_action(self.app.show_category_summary, "2025-01")

        self.assertIn("No expenses in this period.", output)

    def test_the_month_prompt_refuses_text_that_is_not_a_month(self):
        with FakeInquirer("2026-11") as fake:
            with contextlib.redirect_stdout(io.StringIO()):
                self.app.show_category_summary()
        validator = fake.validators[self.MONTH]

        from prompt_toolkit.document import Document
        from prompt_toolkit.validation import ValidationError
        for text in ["nope", "2026-13", "11/2026"]:
            with self.subTest(text=text):
                with self.assertRaises(ValidationError):
                    validator.validate(Document(text))

    def test_a_broken_expenses_file_prints_a_message(self):
        self.expenses_path.unlink()

        output = self.run_action(self.app.show_category_summary)

        self.assertIn("Could not load expenses", output)

    def test_the_menu_offers_the_summary(self):
        output = self.run_action(
            self.app.show_main_menu, "Category Summary", "2026-11"
        )

        self.assertIn("Spending by category", output)


class TestDashboard(TerminalAppTestCase):
    def test_the_dashboard_is_shown_when_the_app_starts(self):
        output = self.run_action(self.app.run, "Exit")

        self.assertIn("Budget dashboard", output)
        self.assertIn("Upcoming expenses", output)
        self.assertIn(
            f"Spending by category: {date.today():%B %Y}", output
        )

    def test_it_lists_the_expenses_and_this_months_totals_without_any_clicks(self):
        output = self.run_action(self.app.run, "Exit")

        self.assertIn("Phone Co", output)
        self.assertIn("Dentist", output)
        self.assertIn("Total", output)

    def test_it_is_shown_again_each_time_the_menu_comes_back(self):
        output = self.run_action(
            self.app.run, "Manage Cards", "Back", "Exit"
        )

        self.assertEqual(output.count("Budget dashboard"), 2)

    def test_it_reflects_a_change_made_during_the_session(self):
        output = self.run_action(
            self.app.run,
            "Manage Expenses", "Delete an expense", DENTIST_NAME, True,
            "Back", "Exit",
        )

        first, second = output.split("Budget dashboard")[1:3]
        self.assertIn("Dentist", first)
        self.assertNotIn("Dentist", second.split("Deleted")[0])

    def test_a_broken_expenses_file_still_lets_the_menu_open(self):
        self.expenses_path.unlink()

        output = self.run_action(self.app.run, "Exit")

        self.assertIn("Could not load expenses", output)
        self.assertNotIn("Budget dashboard", output)
        self.assertFalse(self.app.running)


class PayWindowTestCase(TerminalAppTestCase):
    """Three one-time bills around a window that runs from three days ago."""

    def setUp(self):
        super().setUp()
        today = date.today()
        self.window_start = today - timedelta(days=3)
        self.next_check = today + timedelta(days=11)
        self.expenses_path.write_text(
            EXPENSES_HEADER
            + f"{PHONE},{today - timedelta(days=10)},,once,misc,Before,,10.00,\n"
            + f"{DENTIST},{today + timedelta(days=5)},,once,rent,Landlord,,100.00,\n"
            + f"{GYM},{today + timedelta(days=20)},,once,misc,Later,,7.00,\n",
            encoding="utf-8",
        )

    def first_check(self) -> str:
        return f"{self.window_start:%m/%d/%y} - income $1,200.00"

    def second_check(self) -> str:
        return f"{self.next_check:%m/%d/%y} - income $1,250.00"


class TestViewPayWindow(PayWindowTestCase):
    def test_shows_income_expenses_and_take_home(self):
        output = self.run_action(self.app.show_pay_window, self.first_check())

        self.assertRegex(output, r"Income\s+\$1,200\.00")
        self.assertRegex(output, r"Expenses\s+\$100\.00")
        self.assertRegex(output, r"Take home\s+\$1,100\.00")

    def test_lists_only_the_bills_due_inside_the_window(self):
        output = self.run_action(self.app.show_pay_window, self.first_check())

        self.assertIn("Landlord", output)
        self.assertNotIn("Before", output)
        self.assertNotIn("Later", output)

    def test_the_window_ends_the_day_before_the_next_paycheck(self):
        output = self.run_action(self.app.show_pay_window, self.first_check())

        last_day = self.next_check - timedelta(days=1)
        self.assertIn(
            f"{self.window_start:%m/%d/%y} to {last_day:%m/%d/%y} (14 days)", output
        )

    def test_the_last_paycheck_has_a_one_month_window(self):
        output = self.run_action(self.app.show_pay_window, self.second_check())

        self.assertIn("Later", output)
        self.assertRegex(output, r"Expenses\s+\$7\.00")
        self.assertRegex(output, r"Income\s+\$1,250\.00")

    def test_cancelling_shows_nothing(self):
        output = self.run_action(self.app.show_pay_window, "Cancel")

        self.assertEqual(output.strip(), "")

    def test_with_no_paychecks_it_says_so(self):
        self.paychecks_path.unlink()

        output = self.run_action(self.app.show_pay_window)

        self.assertIn("There are no paychecks yet", output)

    def test_a_broken_paychecks_file_prints_a_message(self):
        self.paychecks_path.write_text("id,source\n", encoding="utf-8")

        output = self.run_action(self.app.show_pay_window)

        self.assertIn("Could not load paychecks", output)

    def test_the_menu_offers_it(self):
        output = self.run_action(
            self.app.show_main_menu, "View Pay Window", self.first_check()
        )

        self.assertIn("Pay window:", output)


class TestForecast(PayWindowTestCase):
    MONTHS = "How many months ahead? (1-60, blank for 3)"

    def test_by_check_shows_each_pay_window_with_totals(self):
        output = self.run_action(self.app.show_forecast, "1", "By check")

        self.assertIn("Forecast by check", output)
        self.assertIn("$1,200.00", output)
        self.assertIn("$100.00", output)
        self.assertIn("$1,250.00", output)
        self.assertIn("$7.00", output)
        total = next(l for l in output.splitlines() if l.startswith("Total"))
        self.assertIn("$2,450.00", total)
        self.assertIn("$107.00", total)
        self.assertIn("$2,343.00", total)

    def test_by_month_counts_entered_paychecks_and_bills_in_the_period(self):
        output = self.run_action(self.app.show_forecast, "1", "By month")

        self.assertIn("Forecast by month", output)
        total = next(l for l in output.splitlines() if l.startswith("Total"))
        # Only the second paycheck (in 11 days) and the two bills ahead are in range.
        self.assertIn("$1,250.00", total)
        self.assertIn("$107.00", total)
        self.assertIn("$1,143.00", total)

    def test_blank_months_means_three(self):
        output = self.run_action(self.app.show_forecast, "", "By month")

        lines = output.splitlines()
        dashes = [i for i, line in enumerate(lines) if set(line) == {"-"}]
        data_rows = lines[dashes[0] + 1 : dashes[1]]
        expected = DateRange.months_from(date.today(), 3).calendar_months()
        self.assertEqual(len(data_rows), len(expected))

    def test_the_months_prompt_refuses_bad_numbers(self):
        with FakeInquirer("1", "By month") as fake:
            with contextlib.redirect_stdout(io.StringIO()):
                self.app.show_forecast()
        validator = fake.validators[self.MONTHS]

        from prompt_toolkit.document import Document
        from prompt_toolkit.validation import ValidationError
        for text in ["abc", "0", "61"]:
            with self.subTest(text=text):
                with self.assertRaises(ValidationError):
                    validator.validate(Document(text))

    def test_without_paychecks_by_check_says_to_enter_some(self):
        self.paychecks_path.unlink()

        output = self.run_action(self.app.show_forecast, "1", "By check")

        self.assertIn("No pay windows in this period", output)

    def test_without_paychecks_by_month_still_shows_the_bills(self):
        self.paychecks_path.unlink()

        output = self.run_action(self.app.show_forecast, "1", "By month")

        total = next(l for l in output.splitlines() if l.startswith("Total"))
        self.assertIn("$107.00", total)

    def test_a_broken_expenses_file_prints_a_message(self):
        self.expenses_path.unlink()

        output = self.run_action(self.app.show_forecast)

        self.assertIn("Could not load expenses", output)

    def test_a_broken_paychecks_file_prints_a_message(self):
        self.paychecks_path.write_text("id,source\n", encoding="utf-8")

        output = self.run_action(self.app.show_forecast)

        self.assertIn("Could not load paychecks", output)

    def test_the_menu_offers_it(self):
        output = self.run_action(
            self.app.show_main_menu, "Forecast", "1", "By month"
        )

        self.assertIn("Forecast by month", output)

    def test_the_output_has_no_color_codes_when_not_on_a_terminal(self):
        output = self.run_action(self.app.show_forecast, "1", "By check")

        self.assertNotIn("\x1b", output)


class TestDashboardPayWindow(PayWindowTestCase):
    def test_the_dashboard_shows_the_current_pay_window(self):
        output = self.run_action(self.app.run, "Exit")

        self.assertIn("Pay window:", output)
        self.assertRegex(output, r"Take home\s+\$1,100\.00")

    def test_without_paychecks_the_dashboard_says_how_to_add_one(self):
        self.paychecks_path.unlink()

        output = self.run_action(self.app.run, "Exit")

        self.assertIn("No paychecks entered yet", output)
        self.assertIn("Upcoming expenses", output)

    def test_a_broken_paychecks_file_does_not_stop_the_dashboard(self):
        self.paychecks_path.write_text("id,source\n", encoding="utf-8")

        output = self.run_action(self.app.run, "Exit")

        self.assertIn("Could not load paychecks", output)
        self.assertIn("Upcoming expenses", output)

    def test_the_output_has_no_color_codes_when_not_on_a_terminal(self):
        output = self.run_action(self.app.run, "Exit")

        self.assertNotIn("\x1b", output)


class TestManageIncome(TerminalAppTestCase):
    def paychecks(self):
        return load_paychecks(self.paychecks_path)

    def acme_check(self, paycheck_id: str) -> str:
        paycheck = next(p for p in self.paychecks() if str(p.id) == paycheck_id)
        return f"{paycheck.check_date:%m/%d/%y} - Acme (${paycheck.amount:,.2f})"

    def test_adding_a_paycheck_with_a_new_source(self):
        self.run_action(
            self.app.add_paycheck,
            "+ New source", "Freelance", "2027-01-15", "300.50",
        )

        added = self.paychecks()[-1]
        self.assertEqual(added.source, "Freelance")
        self.assertEqual(added.check_date, date(2027, 1, 15))
        self.assertEqual(len(self.paychecks()), 3)

    def test_adding_a_paycheck_from_an_existing_source(self):
        self.run_action(
            self.app.add_paycheck, "Acme", "2027-01-15", "1300.00",
        )

        self.assertEqual(self.paychecks()[-1].source, "Acme")

    def test_adding_the_first_paycheck_creates_the_file(self):
        self.paychecks_path.unlink()

        self.run_action(self.app.add_paycheck, "Acme", "2027-01-15", "1300.00")

        self.assertEqual(len(self.paychecks()), 1)

    def test_editing_the_amount_keeps_the_rest_and_the_position(self):
        output = self.run_action(
            self.app.edit_paycheck, self.acme_check(PAY_A), KEEP, KEEP, "1300.00",
        )

        edited = self.paychecks()[0]
        self.assertEqual(str(edited.id), PAY_A)
        self.assertEqual(edited.amount, Money.from_str("1300.00"))
        self.assertEqual(edited.source, "Acme")
        self.assertIn("Updated", output)

    def test_cancelling_the_picker_changes_nothing(self):
        before = self.paychecks_path.read_text()

        self.run_action(self.app.edit_paycheck, "Cancel")

        self.assertEqual(self.paychecks_path.read_text(), before)

    def test_deleting_removes_only_that_paycheck(self):
        output = self.run_action(
            self.app.delete_paycheck, self.acme_check(PAY_A), True
        )

        self.assertEqual([str(p.id) for p in self.paychecks()], [PAY_B])
        self.assertIn("Deleted", output)

    def test_declining_to_delete_keeps_everything(self):
        before = self.paychecks_path.read_text()

        output = self.run_action(
            self.app.delete_paycheck, self.acme_check(PAY_A), False
        )

        self.assertEqual(self.paychecks_path.read_text(), before)
        self.assertIn("Nothing was deleted", output)

    def test_with_no_paychecks_the_picker_says_so(self):
        self.paychecks_path.unlink()

        output = self.run_action(self.app.edit_paycheck)

        self.assertIn("There are no paychecks yet", output)

    def test_the_submenu_returns_on_back(self):
        self.run_action(self.app.show_main_menu, "Manage Income", "Back")

        self.assertTrue(self.app.running)

    def test_the_most_recent_paycheck_is_offered_first(self):
        with contextlib.redirect_stdout(io.StringIO()), FakeInquirer("Cancel") as fake:
            self.app.edit_paycheck()

        offered = fake.offered["Which paycheck do you want to edit?"]
        self.assertEqual(offered[0], self.acme_check(PAY_B))
        self.assertEqual(offered[-1], "Cancel")


class ConfirmPaidTestCase(TerminalAppTestCase):
    """A weekly bill with two missed payments, and a bill that is not yet due."""

    def setUp(self):
        super().setUp()
        self.today = date.today()
        start = self.today - timedelta(days=20)
        self.expenses_path.write_text(
            PAID_HEADER
            + f"{GYM},{start},,weekly,misc,Late Weekly,,10.00,,{start}\n"
            + f"{DENTIST},{self.today + timedelta(days=5)},,monthly,misc,"
              "Upcoming Monthly,,20.00,,\n",
            encoding="utf-8",
        )
        self.first_missed = self.today - timedelta(days=13)
        self.second_missed = self.today - timedelta(days=6)

    def late_label(self, due: date) -> str:
        return f"{due:%m/%d/%y}  Late Weekly - misc ($10.00)  OVERDUE"

    def upcoming_label(self) -> str:
        return f"{self.today + timedelta(days=5):%m/%d/%y}  Upcoming Monthly - misc ($20.00)"

    MARK_ALL = "Mark all 2 overdue bill(s) as paid"
    TRACK = "Start tracking 1 bill(s): count everything before today as paid"

    def paid_through(self, expense_id: str):
        return self.expense(expense_id).paid_through


class TestConfirmPaid(ConfirmPaidTestCase):
    def test_the_list_offers_mark_all_then_each_bill_soonest_first(self):
        with contextlib.redirect_stdout(io.StringIO()), FakeInquirer("Cancel") as fake:
            self.app.show_confirm_paid()

        self.assertEqual(
            fake.offered["Which bill is paid?"],
            [self.TRACK, self.MARK_ALL, self.late_label(self.first_missed),
             self.upcoming_label(), "Cancel"],
        )

    def test_confirming_the_oldest_missed_bill_marks_it_paid(self):
        output = self.run_action(
            self.app.show_confirm_paid, self.late_label(self.first_missed), "Cancel"
        )

        self.assertEqual(self.paid_through(GYM), self.first_missed)
        self.assertIn("Confirmed Late Weekly - misc ($10.00)", output)
        self.assertIn(f"Next due {self.second_missed:%m/%d/%y}.", output)

    def test_the_next_missed_bill_can_be_confirmed_right_after(self):
        output = self.run_action(
            self.app.show_confirm_paid,
            self.late_label(self.first_missed),
            self.late_label(self.second_missed),
            "Cancel",
        )

        self.assertEqual(self.paid_through(GYM), self.second_missed)
        self.assertIn(f"Next due {self.today + timedelta(days=1):%m/%d/%y}.", output)

    def test_mark_all_confirms_every_missed_bill_but_not_the_upcoming_one(self):
        output = self.run_action(self.app.show_confirm_paid, self.MARK_ALL, "Cancel")

        self.assertEqual(self.paid_through(GYM), self.second_missed)
        self.assertIsNone(self.paid_through(DENTIST))
        self.assertIn("Marked 2 overdue bill(s) as paid.", output)

    def test_after_mark_all_the_option_is_gone(self):
        with contextlib.redirect_stdout(io.StringIO()), FakeInquirer(
            self.MARK_ALL, "Cancel"
        ) as fake:
            self.app.show_confirm_paid()

        self.assertFalse(any(
            name.startswith("Mark all") for name in fake.offered["Which bill is paid?"]
        ))

    def test_a_bill_that_is_not_due_yet_can_be_paid_ahead(self):
        output = self.run_action(
            self.app.show_confirm_paid, self.upcoming_label(), "Cancel"
        )

        due = self.today + timedelta(days=5)
        self.assertEqual(self.paid_through(DENTIST), due)
        self.assertIn(f"Next due {due + relativedelta(months=1):%m/%d/%y}.", output)

    def test_cancelling_straight_away_changes_nothing(self):
        before = self.expenses_path.read_text()

        self.run_action(self.app.show_confirm_paid, "Cancel")

        self.assertEqual(self.expenses_path.read_text(), before)

    def test_with_no_expenses_there_is_nothing_to_confirm(self):
        self.expenses_path.write_text(PAID_HEADER, encoding="utf-8")

        output = self.run_action(self.app.show_confirm_paid)

        self.assertIn("There is nothing to confirm.", output)

    def test_a_broken_expenses_file_prints_a_message(self):
        self.expenses_path.unlink()

        output = self.run_action(self.app.show_confirm_paid)

        self.assertIn("Could not load expenses", output)

    def test_the_menu_offers_it(self):
        self.run_action(self.app.show_main_menu, "Confirm Paid", "Cancel")

    def test_other_fields_of_the_expense_are_untouched(self):
        self.run_action(
            self.app.show_confirm_paid, self.late_label(self.first_missed), "Cancel"
        )

        confirmed = self.expense(GYM)
        self.assertEqual(confirmed.merchant, "Late Weekly")
        self.assertEqual(confirmed.amount, Money.from_str("10.00"))


class TestStartTracking(ConfirmPaidTestCase):
    def test_it_counts_everything_before_today_as_paid_for_untracked_bills(self):
        output = self.run_action(self.app.show_confirm_paid, self.TRACK, "Cancel")

        # The monthly bill starts in 5 days, so it is tracked from its first bill.
        self.assertEqual(
            self.paid_through(DENTIST), self.today + timedelta(days=4)
        )
        self.assertIn("Now tracking 1 bill(s).", output)

    def test_bills_that_were_already_tracked_are_left_alone(self):
        before = self.paid_through(GYM)

        self.run_action(self.app.show_confirm_paid, self.TRACK, "Cancel")

        self.assertEqual(self.paid_through(GYM), before)

    def test_the_option_is_gone_once_everything_is_tracked(self):
        with contextlib.redirect_stdout(io.StringIO()), FakeInquirer(
            self.TRACK, "Cancel"
        ) as fake:
            self.app.show_confirm_paid()

        self.assertFalse(any(
            name.startswith("Start tracking")
            for name in fake.offered["Which bill is paid?"]
        ))

    def test_the_dashboard_stops_nagging_afterwards(self):
        self.assertIn("aren't tracked yet", self.run_action(self.app.run, "Exit"))

        self.run_action(self.app.show_confirm_paid, self.TRACK, "Cancel")

        self.app.running = True        # the first run quit the app
        self.assertNotIn("aren't tracked yet", self.run_action(self.app.run, "Exit"))


class TestUndoPaid(ConfirmPaidTestCase):
    def last_paid_label(self, name: str, due: date) -> str:
        return f"{name} - misc ($10.00) - last paid {due:%m/%d/%y}"

    def test_only_bills_with_a_confirmed_payment_are_offered(self):
        with contextlib.redirect_stdout(io.StringIO()), FakeInquirer("Cancel") as fake:
            self.app.show_undo_paid()

        start = self.today - timedelta(days=20)
        self.assertEqual(
            fake.offered["Whose last confirmed payment do you want to undo?"],
            [self.last_paid_label("Late Weekly", start), "Cancel"],
        )

    def test_undoing_marks_the_payment_unpaid_again(self):
        start = self.today - timedelta(days=20)

        output = self.run_action(
            self.app.show_undo_paid, self.last_paid_label("Late Weekly", start)
        )

        self.assertEqual(self.paid_through(GYM), start - timedelta(days=1))
        self.assertIn(f"Undid {start:%m/%d/%y}", output)
        self.assertIn("it is unpaid again", output)

    def test_after_undoing_the_bill_is_overdue_again(self):
        start = self.today - timedelta(days=20)
        self.run_action(self.app.show_undo_paid, self.last_paid_label("Late Weekly", start))

        late = self.expense(GYM)

        self.assertEqual(first_unconfirmed(late, self.today).due_date, start)
        self.assertEqual(len(overdue_occurrences(late, self.today)), 3)

    def test_a_payment_confirmed_by_mistake_can_be_taken_back(self):
        # Pay the bill that is not due yet, then realise it was the wrong one.
        self.run_action(self.app.show_confirm_paid, self.upcoming_label(), "Cancel")
        due = self.today + timedelta(days=5)
        self.assertEqual(self.paid_through(DENTIST), due)

        output = self.run_action(
            self.app.show_undo_paid,
            f"Upcoming Monthly - misc ($20.00) - last paid {due:%m/%d/%y}",
        )

        self.assertEqual(first_unconfirmed(self.expense(DENTIST), self.today).due_date, due)
        self.assertIn(f"Next due {due:%m/%d/%y}.", output)

    def test_it_undoes_one_payment_and_then_returns_without_asking_again(self):
        start = self.today - timedelta(days=20)

        # run_action fails if a second prompt appears with no scripted answer.
        self.run_action(
            self.app.show_undo_paid, self.last_paid_label("Late Weekly", start)
        )

    def test_running_it_again_goes_back_one_more_payment(self):
        start = self.today - timedelta(days=20)
        late = self.expense(GYM)
        self.run_action(
            self.app.show_confirm_paid,
            self.late_label(self.first_missed), "Cancel",
        )
        self.assertEqual(self.paid_through(GYM), self.first_missed)

        self.run_action(
            self.app.show_undo_paid,
            self.last_paid_label("Late Weekly", self.first_missed),
        )

        self.assertEqual(self.paid_through(GYM), start)

    def test_with_nothing_confirmed_there_is_nothing_to_undo(self):
        self.expenses_path.write_text(
            PAID_HEADER + f"{DENTIST},{self.today},,monthly,misc,Plain,,20.00,,\n",
            encoding="utf-8",
        )

        output = self.run_action(self.app.show_undo_paid)

        self.assertIn("There is nothing to undo.", output)

    def test_cancelling_changes_nothing(self):
        before = self.expenses_path.read_text()

        self.run_action(self.app.show_undo_paid, "Cancel")

        self.assertEqual(self.expenses_path.read_text(), before)

    def test_a_broken_expenses_file_prints_a_message(self):
        self.expenses_path.unlink()

        output = self.run_action(self.app.show_undo_paid)

        self.assertIn("Could not load expenses", output)

    def test_the_menu_offers_it(self):
        self.run_action(self.app.show_main_menu, "Undo Paid", "Cancel")


class TestNewExpensesAreTracked(TerminalAppTestCase):
    def test_a_new_expense_with_a_start_in_the_past_does_not_flood_you_with_overdue_bills(self):
        today = date.today()
        start = today - timedelta(days=20)

        self.run_action(
            self.app.add_expense,
            "Weekly thing", "", "10.00", "health", "(no card)",
            "weekly", str(start), "",
        )

        added = load_expenses(self.expenses_path)[-1]
        self.assertEqual(added.paid_through, today - timedelta(days=6))
        self.assertEqual(overdue_occurrences(added, today), [])
        self.assertEqual(
            first_unconfirmed(added, today).due_date, today + timedelta(days=1)
        )

    def test_a_missed_payment_on_a_new_expense_becomes_overdue_by_itself(self):
        today = date.today()
        self.run_action(
            self.app.add_expense,
            "Monthly thing", "", "10.00", "health", "(no card)",
            "monthly", str(today + timedelta(days=1)), "",
        )
        added = load_expenses(self.expenses_path)[-1]

        # Three days on, the bill that was due tomorrow has been missed.
        later = today + timedelta(days=3)

        self.assertEqual(
            [o.due_date for o in overdue_occurrences(added, later)],
            [today + timedelta(days=1)],
        )


class TestOverdueOnScreen(ConfirmPaidTestCase):
    def test_the_dashboard_counts_and_marks_the_overdue_bill(self):
        output = self.run_action(self.app.run, "Exit")

        self.assertIn("Upcoming expenses (1 overdue)", output)
        row = next(l for l in output.splitlines() if "Late Weekly" in l)
        self.assertTrue(row.endswith("OVERDUE"))
        self.assertIn(f"{self.first_missed:%m/%d/%y}", row)

    def test_after_confirming_everything_the_dashboard_has_no_overdue(self):
        self.run_action(self.app.show_confirm_paid, self.MARK_ALL, "Cancel")

        output = self.run_action(self.app.run, "Exit")

        self.assertNotIn("overdue", output)

    def test_the_expense_detail_shows_paid_through_and_the_missed_date(self):
        output = self.run_action(
            self.app.show_expense_details, "Late Weekly - misc ($10.00)"
        )

        self.assertRegex(output, r"Paid through:\s+\d\d/\d\d/\d\d")
        self.assertIn(f"{self.first_missed:%m/%d/%y}  OVERDUE", output)

    def test_editing_an_expense_can_set_what_has_been_paid_through(self):
        self.run_action(
            self.app.edit_expense,
            "Late Weekly - misc ($10.00)",
            KEEP, KEEP, KEEP, KEEP, KEEP, KEEP, KEEP, KEEP,
            str(self.second_missed),
        )

        self.assertEqual(self.paid_through(GYM), self.second_missed)


class TestOverdueInPayWindow(TerminalAppTestCase):
    """A weekly bill, unpaid since before the current pay window began."""

    def setUp(self):
        super().setUp()
        today = date.today()
        start = today - timedelta(days=17)
        self.expenses_path.write_text(
            PAID_HEADER
            + f"{GYM},{start},,weekly,misc,Late Weekly,,10.00,,{start - timedelta(days=1)}\n",
            encoding="utf-8",
        )
        self.window_label = f"{today - timedelta(days=3):%m/%d/%y} - income $1,200.00"

    def test_the_window_adds_the_bills_missed_before_it_started(self):
        output = self.run_action(self.app.show_pay_window, self.window_label)

        # Due 17 and 10 days ago (carried), 3 days ago and in 4 days (inside).
        self.assertRegex(output, r"Expenses\s+\$40\.00")
        self.assertRegex(output, r"Take home\s+\$1,160\.00")
        self.assertIn("(Expenses include $20.00 overdue from before this window.)", output)

    def test_the_carried_bills_are_listed_and_marked(self):
        output = self.run_action(self.app.show_pay_window, self.window_label)

        late_rows = [l for l in output.splitlines() if "Late Weekly" in l]
        self.assertEqual(len(late_rows), 4)
        self.assertGreaterEqual(sum(l.endswith("OVERDUE") for l in late_rows), 2)

    def test_the_dashboard_shows_the_same_numbers(self):
        output = self.run_action(self.app.run, "Exit")

        self.assertRegex(output, r"Expenses\s+\$40\.00")
        self.assertIn("overdue from before this window", output)

    def test_the_forecast_lists_the_overdue_bills_it_would_otherwise_miss(self):
        output = self.run_action(self.app.show_forecast, "1", "By month")

        # Overdue and not inside any month row: the 17-, 10- and 3-day-old bills.
        self.assertIn("Overdue (unpaid)", output)


class TestMenusAndLoadErrors(TerminalAppTestCase):
    def test_exit_stops_the_app(self):
        self.run_action(self.app.show_main_menu, "Exit")

        self.assertFalse(self.app.running)

    def test_a_submenu_returns_to_the_caller_on_back(self):
        self.run_action(self.app.show_main_menu, "Manage Cards", "Back")

        self.assertTrue(self.app.running)

    def test_a_broken_expenses_file_prints_a_message_instead_of_crashing(self):
        self.expenses_path.write_text(EXPENSES_HEADER + ",,,,,,,,\n", encoding="utf-8")

        output = self.run_action(self.app.show_expense_details)

        self.assertIn("Could not load expenses", output)
        self.assertIn("line 2", output)

    def test_a_missing_expenses_file_prints_a_message_instead_of_crashing(self):
        self.expenses_path.unlink()

        output = self.run_action(self.app.show_upcoming_expenses)

        self.assertIn("Could not load expenses", output)


if __name__ == "__main__":
    unittest.main()
