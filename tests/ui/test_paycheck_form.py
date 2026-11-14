import unittest
from datetime import date

from prompt_toolkit.document import Document
from prompt_toolkit.validation import ValidationError

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.ui.paycheck_form import NEW_SOURCE, prompt_for_paycheck

from tests.ui.helpers import KEEP, FakeInquirer

SOURCE = "Where is it from?"
DATE = "Check date (YYYY-MM-DD):"
AMOUNT = "Amount you receive:"


def _accepts(fake: FakeInquirer, message: str, text: str) -> bool:
    try:
        fake.validators[message].validate(Document(text))
    except ValidationError:
        return False
    return True


class TestNewPaycheck(unittest.TestCase):
    def test_with_no_sources_yet_the_source_is_typed(self):
        with FakeInquirer("Acme", "2026-11-06", "1200.00"):
            paycheck = prompt_for_paycheck([])

        self.assertEqual(paycheck.source, "Acme")
        self.assertEqual(paycheck.check_date, date(2026, 11, 6))
        self.assertEqual(paycheck.amount, Money.from_str("1200.00"))

    def test_an_existing_source_can_be_picked(self):
        with FakeInquirer("Acme", "2026-11-06", "1200.00"):
            paycheck = prompt_for_paycheck(["Acme", "Side gig"])

        self.assertEqual(paycheck.source, "Acme")

    def test_a_new_source_can_be_added_from_the_list(self):
        with FakeInquirer(NEW_SOURCE, "Freelance", "2026-11-06", "50.00"):
            paycheck = prompt_for_paycheck(["Acme"])

        self.assertEqual(paycheck.source, "Freelance")

    def test_each_new_paycheck_gets_a_fresh_id(self):
        with FakeInquirer("Acme", "2026-11-06", "1.00", "Acme", "2026-11-06", "1.00"):
            first = prompt_for_paycheck([])
            second = prompt_for_paycheck([])

        self.assertNotEqual(first.id, second.id)


class TestEditingAPaycheck(unittest.TestCase):
    def test_pressing_enter_everywhere_keeps_it_unchanged(self):
        existing = Paycheck(source="Acme", check_date=date(2026, 11, 6),
                            amount=Money.from_str("1200.00"))

        with FakeInquirer(KEEP, KEEP, KEEP):
            edited = prompt_for_paycheck(["Acme", "Side gig"], existing)

        self.assertEqual(edited.id, existing.id)
        self.assertEqual(edited.source, "Acme")
        self.assertEqual(edited.check_date, existing.check_date)
        self.assertEqual(edited.amount, existing.amount)

    def test_changing_only_the_amount_keeps_the_rest(self):
        existing = Paycheck(source="Acme", check_date=date(2026, 11, 6),
                            amount=Money.from_str("1200.00"))

        with FakeInquirer(KEEP, KEEP, "1300.00"):
            edited = prompt_for_paycheck(["Acme"], existing)

        self.assertEqual(edited.amount, Money.from_str("1300.00"))
        self.assertEqual(edited.id, existing.id)


class TestFieldsAreCheckedAsTheyAreTyped(unittest.TestCase):
    def setUp(self):
        with FakeInquirer("Acme", "2026-11-06", "1200.00") as fake:
            prompt_for_paycheck([])
        self.fake = fake

    def test_the_check_date_must_be_a_real_date(self):
        for text in ["", "soon", "2026-13-01", "11/06/2026"]:
            with self.subTest(text=text):
                self.assertFalse(_accepts(self.fake, DATE, text))
        self.assertTrue(_accepts(self.fake, DATE, "2026-11-06"))

    def test_the_amount_must_be_money_above_zero(self):
        for text in ["", "abc", "1.999", "0", "0.00", "-5"]:
            with self.subTest(text=text):
                self.assertFalse(_accepts(self.fake, AMOUNT, text))
        self.assertTrue(_accepts(self.fake, AMOUNT, "0.01"))

    def test_a_blank_source_is_refused_when_it_is_typed(self):
        self.assertFalse(_accepts(self.fake, SOURCE, "  "))
        self.assertTrue(_accepts(self.fake, SOURCE, "Acme"))


if __name__ == "__main__":
    unittest.main()
