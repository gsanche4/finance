import contextlib
import io
import tempfile
import unittest
from datetime import date
from pathlib import Path
from uuid import UUID

from budget_planner.domain.money import Money
from budget_planner.storage.card_csv import load_cards
from budget_planner.storage.expense_csv import load_expenses
from budget_planner.ui.expense_form import NEW_CATEGORY
from budget_planner.ui.terminal_app import TerminalApp

from tests.ui.helpers import KEEP, FakeInquirer

EXPENSES_HEADER = (
    "id,start_date,end_date,frequency,category,merchant,description,amount,card_id\n"
)
PHONE = "11111111-1111-4111-8111-111111111111"
DENTIST = "22222222-2222-4222-8222-222222222222"
GYM = "33333333-3333-4333-8333-333333333333"
EVERYDAY = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
TRAVEL = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"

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
        self.app = TerminalApp(self.expenses_path, self.cards_path)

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
            PHONE_NAME, KEEP, KEEP, "40.00", KEEP, KEEP, KEEP, KEEP, KEEP,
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
            KEEP, KEEP, KEEP,
        )

        self.assertEqual(self.expense(PHONE).card_id, UUID(TRAVEL))

    def test_the_card_can_be_removed(self):
        self.run_action(
            self.app.edit_expense,
            PHONE_NAME, KEEP, KEEP, KEEP, KEEP, "(no card)", KEEP, KEEP, KEEP,
        )

        self.assertIsNone(self.expense(PHONE).card_id)

    def test_the_position_in_the_file_is_kept(self):
        self.run_action(
            self.app.edit_expense,
            DENTIST_NAME, KEEP, KEEP, "60.00", KEEP, KEEP, KEEP, KEEP, KEEP,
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
