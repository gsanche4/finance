import tempfile
import unittest
from pathlib import Path

from budget_planner.domain.money import Money
from budget_planner.storage.paycheck_csv import load_paychecks, save_paychecks

OLD = "id,source,check_date,amount\nc1a1f0e2-0001-4a11-8b11-000000000001,Cafe,2026-11-06,800.00\n"


class TestPaycheckTaxColumns(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "paychecks.csv"

    def test_an_old_file_without_tax_columns_still_loads_with_zero_tax(self):
        self.path.write_text(OLD, encoding="utf-8")

        [check] = load_paychecks(self.path)

        self.assertEqual(check.federal_tax, Money.zero())
        self.assertEqual(check.state_tax, Money.zero())

    def test_the_next_save_adds_the_columns_and_keeps_the_taxes(self):
        self.path.write_text(OLD, encoding="utf-8")
        [check] = load_paychecks(self.path)
        check.federal_tax = Money.from_str("70.25")
        save_paychecks(self.path, [check])

        self.assertIn("federal_tax,state_tax", self.path.read_text())
        [again] = load_paychecks(self.path)
        self.assertEqual(again.federal_tax, Money.from_str("70.25"))
        self.assertEqual(again.state_tax, Money.zero())

    def test_gross_round_trips_and_blank_means_not_entered(self):
        self.path.write_text(OLD, encoding="utf-8")
        [check] = load_paychecks(self.path)
        self.assertIsNone(check.gross)
        check.gross = Money.from_str("900.00")
        save_paychecks(self.path, [check])

        [again] = load_paychecks(self.path)
        self.assertEqual(again.gross, Money.from_str("900.00"))

    def test_a_bad_tax_fails_loudly_with_a_line_number(self):
        self.path.write_text(
            "id,source,check_date,amount,federal_tax,state_tax\n"
            "c1a1f0e2-0001-4a11-8b11-000000000001,Cafe,2026-11-06,800.00,abc,\n",
            encoding="utf-8",
        )

        with self.assertRaises(ValueError) as caught:
            load_paychecks(self.path)

        self.assertIn("line 2", str(caught.exception))
