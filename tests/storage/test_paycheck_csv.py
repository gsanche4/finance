import unittest
from datetime import date
from uuid import UUID

from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.storage.csv_io import CsvDataError
from budget_planner.storage.paycheck_csv import (
    add_paycheck,
    delete_paycheck,
    load_paychecks,
    paycheck_to_row,
    save_paychecks,
    update_paycheck,
)

from tests.storage.helpers import CsvTestCase

HEADER = "id,source,check_date,amount\n"
ID_1 = "11111111-1111-4111-8111-111111111111"
ID_2 = "22222222-2222-4222-8222-222222222222"


def _row(id=ID_1, source="Acme", check_date="2026-11-06", amount="1200.00"):
    return f"{id},{source},{check_date},{amount}\n"


class PaycheckCsvTestCase(CsvTestCase):
    file_name = "paychecks.csv"


class TestLoadPaychecks(PaycheckCsvTestCase):
    def test_missing_file_means_none_entered_yet(self):
        self.assertEqual(load_paychecks(self.path), [])

    def test_loads_every_field(self):
        self.write(HEADER + _row())

        paycheck = load_paychecks(self.path)[0]

        self.assertEqual(paycheck.id, UUID(ID_1))
        self.assertEqual(paycheck.source, "Acme")
        self.assertEqual(paycheck.check_date, date(2026, 11, 6))
        self.assertEqual(paycheck.amount, Money.from_str("1200.00"))

    def test_keeps_the_order_of_the_file(self):
        self.write(HEADER + _row(id=ID_2, source="B") + _row(id=ID_1, source="A"))

        self.assertEqual([p.source for p in load_paychecks(self.path)], ["B", "A"])

    def test_file_saved_by_excel_with_a_byte_order_mark_loads(self):
        self.write(HEADER + _row(), encoding="utf-8-sig")

        self.assertEqual(len(load_paychecks(self.path)), 1)

    def test_missing_column_names_the_column(self):
        self.write("id,source,check_date\n" + f"{ID_1},Acme,2026-11-06\n")

        with self.assertRaises(CsvDataError) as context:
            load_paychecks(self.path)

        self.assertIn("amount", str(context.exception))

    def test_bad_date_reports_the_line_and_column(self):
        self.write(HEADER + _row() + _row(id=ID_2, check_date="11/20/2026"))

        with self.assertRaises(CsvDataError) as context:
            load_paychecks(self.path)

        self.assertIn("line 3", str(context.exception))
        self.assertIn("check_date", str(context.exception))

    def test_a_zero_amount_is_rejected_with_its_line(self):
        self.write(HEADER + _row(amount="0.00"))

        with self.assertRaises(CsvDataError) as context:
            load_paychecks(self.path)

        self.assertIn("line 2", str(context.exception))

    def test_a_blank_source_is_rejected(self):
        self.write(HEADER + _row(source=""))

        with self.assertRaises(CsvDataError):
            load_paychecks(self.path)

    def test_an_amount_with_three_decimals_is_rejected(self):
        self.write(HEADER + _row(amount="1.999"))

        with self.assertRaises(CsvDataError):
            load_paychecks(self.path)

    def test_malformed_id_is_rejected(self):
        self.write(HEADER + _row(id="nope"))

        with self.assertRaises(CsvDataError) as context:
            load_paychecks(self.path)

        self.assertIn("id", str(context.exception))

    def test_duplicate_id_reports_the_second_line(self):
        self.write(HEADER + _row() + _row())

        with self.assertRaises(CsvDataError) as context:
            load_paychecks(self.path)

        self.assertIn("line 3", str(context.exception))
        self.assertIn("duplicate", str(context.exception))

    def test_two_paychecks_on_the_same_day_from_the_same_source_are_allowed(self):
        self.write(HEADER + _row(id=ID_1) + _row(id=ID_2))

        self.assertEqual(len(load_paychecks(self.path)), 2)


class TestSavePaychecks(PaycheckCsvTestCase):
    def test_saved_paychecks_load_back_the_same(self):
        paychecks = [
            Paycheck(source="Acme", check_date=date(2026, 11, 6),
                     amount=Money.from_str("1234.50")),
            Paycheck(source="Side gig", check_date=date(2026, 11, 20),
                     amount=Money.from_str("300.00")),
        ]

        save_paychecks(self.path, paychecks)
        loaded = load_paychecks(self.path)

        self.assertEqual(loaded, paychecks)
        self.assertEqual(
            [paycheck_to_row(p) for p in loaded],
            [paycheck_to_row(p) for p in paychecks],
        )

    def test_the_amount_is_written_without_a_thousands_separator(self):
        save_paychecks(self.path, [Paycheck(
            source="Acme", check_date=date(2026, 11, 6),
            amount=Money.from_str("1234.50"))])

        self.assertIn(",1234.50", self.read())

    def test_saving_creates_the_file_when_it_does_not_exist(self):
        save_paychecks(self.path, [])

        self.assertEqual(self.read(), "id,source,check_date,amount,federal_tax,state_tax,gross\n")

    def test_no_temporary_files_are_left_behind(self):
        save_paychecks(self.path, [])

        self.assertEqual([p.name for p in self.directory.iterdir()], ["paychecks.csv"])


class TestAddUpdateDelete(PaycheckCsvTestCase):
    def setUp(self):
        super().setUp()
        self.write(HEADER + _row(id=ID_1, source="First") + _row(id=ID_2, source="Second"))

    def test_add_appends_a_paycheck(self):
        add_paycheck(self.path, Paycheck(
            source="Third", check_date=date(2026, 12, 4),
            amount=Money.from_str("5.00")))

        self.assertEqual(
            [p.source for p in load_paychecks(self.path)],
            ["First", "Second", "Third"],
        )

    def test_add_works_when_there_is_no_file_yet(self):
        self.path.unlink()

        add_paycheck(self.path, Paycheck(
            source="Acme", check_date=date(2026, 12, 4),
            amount=Money.from_str("5.00")))

        self.assertEqual(len(load_paychecks(self.path)), 1)

    def test_add_with_an_existing_id_is_rejected_and_changes_nothing(self):
        before = self.read()

        with self.assertRaises(ValueError):
            add_paycheck(self.path, Paycheck(
                id=UUID(ID_1), source="Other", check_date=date(2026, 12, 4),
                amount=Money.from_str("5.00")))

        self.assertEqual(self.read(), before)

    def test_update_replaces_the_fields_and_keeps_the_position(self):
        update_paycheck(self.path, Paycheck(
            id=UUID(ID_1), source="First", check_date=date(2026, 11, 6),
            amount=Money.from_str("99.99")))

        loaded = load_paychecks(self.path)
        self.assertEqual([str(p.id) for p in loaded], [ID_1, ID_2])
        self.assertEqual(loaded[0].amount, Money.from_str("99.99"))

    def test_update_with_an_unknown_id_is_rejected(self):
        with self.assertRaises(ValueError):
            update_paycheck(self.path, Paycheck(
                source="Ghost", check_date=date(2026, 12, 4),
                amount=Money.from_str("5.00")))

    def test_delete_removes_only_that_paycheck(self):
        delete_paycheck(self.path, UUID(ID_1))

        self.assertEqual([p.source for p in load_paychecks(self.path)], ["Second"])

    def test_delete_with_an_unknown_id_is_rejected_and_changes_nothing(self):
        before = self.read()

        with self.assertRaises(ValueError):
            delete_paycheck(self.path, UUID("33333333-3333-4333-8333-333333333333"))

        self.assertEqual(self.read(), before)


if __name__ == "__main__":
    unittest.main()
