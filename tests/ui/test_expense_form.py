import unittest
from datetime import date
from uuid import UUID

from prompt_toolkit.document import Document
from prompt_toolkit.validation import ValidationError

from budget_planner.domain.card import Card
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.ui.expense_form import NEW_CATEGORY, prompt_for_expense

from tests.helpers import _create_expense
from tests.ui.helpers import KEEP, FakeInquirer

MERCHANT = "Merchant:"
DESCRIPTION = "Description (optional):"
AMOUNT = "Amount:"
START = "First due date (YYYY-MM-DD):"
END = "Last due date (YYYY-MM-DD, blank if it never ends):"


def _rejects(fake: FakeInquirer, message: str, text: str) -> bool:
    try:
        fake.validators[message].validate(Document(text))
    except ValidationError:
        return False
    return True


class TestNewExpense(unittest.TestCase):
    def test_collects_every_field_into_an_expense(self):
        travel = Card(nickname="Travel card")
        with FakeInquirer(
            "Gym", "Monthly plan", "29.99", NEW_CATEGORY, "fitness",
            "Travel card", "weekly", "2026-11-05", "2027-01-05",
        ):
            expense = prompt_for_expense(["health"], [travel])

        self.assertEqual(expense.merchant, "Gym")
        self.assertEqual(expense.description, "Monthly plan")
        self.assertEqual(expense.amount, Money.from_str("29.99"))
        self.assertEqual(expense.category, "fitness")
        self.assertEqual(expense.card_id, travel.id)
        self.assertEqual(expense.frequency, PaymentFrequency.WEEKLY)
        self.assertEqual(expense.start_date, date(2026, 11, 5))
        self.assertEqual(expense.end_date, date(2027, 1, 5))

    def test_picking_an_existing_category_and_no_card(self):
        with FakeInquirer(
            "Dentist", "", "50.00", "health", "(no card)",
            "monthly", "2026-11-05", "",
        ):
            expense = prompt_for_expense(["health", "utility"], [Card(nickname="X")])

        self.assertEqual(expense.category, "health")
        self.assertIsNone(expense.card_id)
        self.assertIsNone(expense.description)
        self.assertIsNone(expense.end_date)

    def test_without_cards_there_is_no_card_question(self):
        with FakeInquirer(
            "Dentist", "", "50.00", "health", "monthly", "2026-11-05", "",
        ) as fake:
            expense = prompt_for_expense(["health"], [])

        self.assertIsNone(expense.card_id)
        self.assertNotIn("Which card pays for it?", fake.messages)

    def test_without_categories_the_category_is_typed(self):
        with FakeInquirer(
            "Dentist", "", "50.00", "health", "monthly", "2026-11-05", "",
        ) as fake:
            expense = prompt_for_expense([], [])

        self.assertEqual(expense.category, "health")
        self.assertIn("Category:", fake.messages)


class TestEditingAnExpense(unittest.TestCase):
    def test_pressing_enter_everywhere_keeps_the_expense_unchanged(self):
        travel = Card(nickname="Travel card")
        existing = _create_expense(
            category="utility", card_id=travel.id,
            end_date=date(2027, 1, 1), description="Phone bill",
        )

        with FakeInquirer(*[KEEP] * 9):
            edited = prompt_for_expense(["health", "utility"], [travel], existing)

        self.assertEqual(edited.id, existing.id)
        self.assertEqual(edited.card_id, travel.id)
        self.assertEqual(edited.category, "utility")
        self.assertEqual(edited.amount, existing.amount)
        self.assertEqual(edited.start_date, existing.start_date)
        self.assertEqual(edited.end_date, existing.end_date)
        self.assertEqual(edited.description, "Phone bill")

    def test_changing_one_field_leaves_the_others(self):
        existing = _create_expense()

        with FakeInquirer(KEEP, KEEP, "99.99", KEEP, KEEP, KEEP, KEEP, KEEP):
            edited = prompt_for_expense(["Utility"], [], existing)

        self.assertEqual(edited.amount, Money.from_str("99.99"))
        self.assertEqual(edited.merchant, existing.merchant)


class TestFieldsAreCheckedAsTheyAreTyped(unittest.TestCase):
    """A mistake is caught at its own prompt, not after the whole form."""

    def setUp(self):
        with FakeInquirer(
            "Gym", "", "29.99", NEW_CATEGORY, "fitness",
            "monthly", "2026-11-05", "",
        ) as fake:
            prompt_for_expense(["health"], [])
        self.fake = fake

    def test_blank_merchant_is_rejected(self):
        self.assertFalse(_rejects(self.fake, MERCHANT, "  "))
        self.assertTrue(_rejects(self.fake, MERCHANT, "Gym"))

    def test_amount_that_is_not_money_is_rejected(self):
        for text in ["abc", "", "1.999"]:
            with self.subTest(text=text):
                self.assertFalse(_rejects(self.fake, AMOUNT, text))
        self.assertTrue(_rejects(self.fake, AMOUNT, "12.50"))

    def test_first_due_date_must_be_a_real_date(self):
        for text in ["", "tomorrow", "2026-13-01", "11/05/2026"]:
            with self.subTest(text=text):
                self.assertFalse(_rejects(self.fake, START, text))
        self.assertTrue(_rejects(self.fake, START, "2026-11-05"))

    def test_last_due_date_may_be_blank_but_not_before_the_first(self):
        self.assertTrue(_rejects(self.fake, END, ""))
        self.assertTrue(_rejects(self.fake, END, "2026-11-05"))
        self.assertFalse(_rejects(self.fake, END, "2026-11-04"))
        self.assertFalse(_rejects(self.fake, END, "soon"))


class TestPaidThroughPrompt(unittest.TestCase):
    PAID = "Paid through (last due date you paid, YYYY-MM-DD; blank if none confirmed):"

    def edit(self, paid_through_answer, existing=None):
        existing = existing or _create_expense(paid_through=date(2026, 10, 7))
        with FakeInquirer(*[KEEP] * 7, paid_through_answer) as fake:
            edited = prompt_for_expense(["Utility"], [], existing)
        return edited, fake

    def test_it_is_asked_when_editing(self):
        _, fake = self.edit(KEEP)

        self.assertIn(self.PAID, fake.messages)

    def test_it_is_not_asked_for_a_new_expense(self):
        with FakeInquirer(
            "Gym", "", "29.99", NEW_CATEGORY, "fitness", "monthly", "2026-11-05", ""
        ) as fake:
            expense = prompt_for_expense(["health"], [])

        self.assertNotIn(self.PAID, fake.messages)
        self.assertIsNone(expense.paid_through)

    def test_pressing_enter_keeps_the_saved_date(self):
        edited, _ = self.edit(KEEP)

        self.assertEqual(edited.paid_through, date(2026, 10, 7))

    def test_a_new_date_replaces_it(self):
        edited, _ = self.edit("2026-11-07")

        self.assertEqual(edited.paid_through, date(2026, 11, 7))

    def test_blank_clears_it(self):
        edited, _ = self.edit("")

        self.assertIsNone(edited.paid_through)

    def test_the_prompt_refuses_a_bad_date_and_accepts_blank(self):
        _, fake = self.edit(KEEP)
        validator = fake.validators[self.PAID]

        validator.validate(Document(""))
        validator.validate(Document("2026-11-07"))
        for text in ["soon", "2026-13-01", "11/07/2026"]:
            with self.subTest(text=text):
                with self.assertRaises(ValidationError):
                    validator.validate(Document(text))


if __name__ == "__main__":
    unittest.main()
