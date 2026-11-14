import unittest
from dataclasses import replace
from datetime import date
from uuid import uuid4

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck, validate_paycheck_amount


def _paycheck(**overrides) -> Paycheck:
    fields = {
        "source": "Acme",
        "check_date": date(2026, 11, 6),
        "amount": Money.from_str("1200.00"),
    }
    fields.update(overrides)
    return Paycheck(**fields)


class TestSource(unittest.TestCase):
    def test_surrounding_whitespace_is_removed(self):
        self.assertEqual(_paycheck(source="  Acme  ").source, "Acme")

    def test_blank_source_is_rejected(self):
        for source in ["", "   "]:
            with self.subTest(source=source):
                with self.assertRaises(ValueError):
                    _paycheck(source=source)


class TestAmount(unittest.TestCase):
    def test_a_positive_amount_is_accepted(self):
        _paycheck(amount=Money.from_str("0.01"))

    def test_zero_is_rejected(self):
        with self.assertRaises(ValueError):
            _paycheck(amount=Money.zero())

    def test_a_negative_amount_is_rejected(self):
        with self.assertRaises(ValueError):
            _paycheck(amount=Money.from_str("-5.00"))

    def test_validate_paycheck_amount_can_be_used_on_its_own(self):
        validate_paycheck_amount(Money.from_str("5.00"))
        with self.assertRaises(ValueError):
            validate_paycheck_amount(Money.from_str("0.00"))

    def test_editing_through_replace_still_checks_the_amount(self):
        with self.assertRaises(ValueError):
            replace(_paycheck(), amount=Money.zero())


class TestEquality(unittest.TestCase):
    def test_same_id_is_equal_even_if_the_amount_differs(self):
        paycheck = _paycheck()

        self.assertEqual(paycheck, replace(paycheck, amount=Money.from_str("5.00")))

    def test_different_id_is_not_equal_even_with_the_same_fields(self):
        self.assertNotEqual(_paycheck(), _paycheck())

    def test_other_types_are_not_equal(self):
        self.assertNotEqual(_paycheck(), "Acme")

    def test_paychecks_with_the_same_id_count_once_in_a_set(self):
        paycheck = _paycheck()

        self.assertEqual(len({paycheck, replace(paycheck, source="Other")}), 1)

    def test_each_new_paycheck_gets_its_own_id(self):
        self.assertNotEqual(_paycheck().id, _paycheck().id)

    def test_an_id_can_be_given(self):
        given = uuid4()

        self.assertEqual(_paycheck(id=given).id, given)


if __name__ == "__main__":
    unittest.main()
