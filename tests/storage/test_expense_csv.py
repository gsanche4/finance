import unittest
from datetime import date
from unittest import mock
from uuid import UUID

from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.storage.expense_csv import (
    ExpenseCsvError,
    add_expense,
    delete_expense,
    expense_to_row,
    load_expenses,
    save_expenses,
    unassign_card,
    update_expense,
)

from tests.helpers import _create_expense
from tests.storage.helpers import CsvTestCase

HEADER = "id,start_date,end_date,frequency,category,merchant,description,amount\n"
ID_1 = "11111111-1111-4111-8111-111111111111"
ID_2 = "22222222-2222-4222-8222-222222222222"
CARD_1 = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
CARD_2 = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
CARD_HEADER = HEADER.strip() + ",card_id\n"          # a file from before paid_through
SAVED_HEADER = HEADER.strip() + ",card_id,paid_through\n"  # what saving writes now


def _row(
    id=ID_1, start="2026-10-06", end="", frequency="monthly",
    category="utility", merchant="Phone Co", description="Phone",
    amount="35.00",
) -> str:
    fields = [id, start, end, frequency, category, merchant, description, amount]
    return ",".join(fields) + "\n"


class TestLoadExpenses(CsvTestCase):
    def test_loads_every_field(self):
        self.write(HEADER + _row(end="2027-01-31", description="Phone bill"))

        expense = load_expenses(self.path)[0]

        self.assertEqual(expense.id, UUID(ID_1))
        self.assertEqual(expense.start_date, date(2026, 10, 6))
        self.assertEqual(expense.end_date, date(2027, 1, 31))
        self.assertEqual(expense.frequency, PaymentFrequency.MONTHLY)
        self.assertEqual(expense.category, "utility")
        self.assertEqual(expense.merchant, "Phone Co")
        self.assertEqual(expense.description, "Phone bill")
        self.assertEqual(expense.amount, Money.from_str("35.00"))

    def test_blank_end_date_and_description_become_none(self):
        self.write(HEADER + _row(end="", description=""))

        expense = load_expenses(self.path)[0]

        self.assertIsNone(expense.end_date)
        self.assertIsNone(expense.description)

    def test_header_only_file_returns_no_expenses(self):
        self.write(HEADER)

        self.assertEqual(load_expenses(self.path), [])

    def test_keeps_the_order_of_the_file(self):
        self.write(HEADER + _row(id=ID_2) + _row(id=ID_1))

        ids = [str(e.id) for e in load_expenses(self.path)]

        self.assertEqual(ids, [ID_2, ID_1])

    def test_frequency_is_not_case_sensitive(self):
        self.write(HEADER + _row(frequency="Weekly"))

        self.assertEqual(
            load_expenses(self.path)[0].frequency, PaymentFrequency.WEEKLY
        )

    def test_file_saved_by_excel_with_a_byte_order_mark_loads(self):
        self.write(HEADER + _row(), encoding="utf-8-sig")

        self.assertEqual(len(load_expenses(self.path)), 1)

    def test_missing_column_names_the_column(self):
        self.write("id,start_date\n" + ID_1 + ",2026-10-06\n")

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("amount", str(context.exception))

    def test_blank_id_reports_the_line_and_column(self):
        self.write(HEADER + _row(id=""))

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("line 2", str(context.exception))
        self.assertIn("id", str(context.exception))

    def test_malformed_id_is_rejected(self):
        self.write(HEADER + _row(id="not-a-uuid"))

        with self.assertRaises(ExpenseCsvError):
            load_expenses(self.path)

    def test_duplicate_id_reports_the_second_line(self):
        self.write(HEADER + _row() + _row())

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("line 3", str(context.exception))
        self.assertIn("duplicate", str(context.exception))

    def test_error_reports_the_line_of_the_bad_row(self):
        self.write(HEADER + _row() + _row(id=ID_2, amount="abc"))

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("line 3", str(context.exception))
        self.assertIn("amount", str(context.exception))

    def test_unknown_frequency_is_rejected(self):
        self.write(HEADER + _row(frequency="montly"))

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("frequency", str(context.exception))

    def test_amount_with_three_decimal_places_is_rejected(self):
        self.write(HEADER + _row(amount="1.999"))

        with self.assertRaises(ExpenseCsvError):
            load_expenses(self.path)

    def test_invalid_date_is_rejected(self):
        self.write(HEADER + _row(start="2026-13-06"))

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("start_date", str(context.exception))

    def test_blank_merchant_is_rejected(self):
        self.write(HEADER + _row(merchant=""))

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("merchant", str(context.exception))

    def test_end_date_before_start_date_is_rejected_with_its_line(self):
        self.write(HEADER + _row(start="2026-10-06", end="2026-10-01"))

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("line 2", str(context.exception))

    def test_missing_file_raises_os_error(self):
        with self.assertRaises(OSError):
            load_expenses(self.directory / "nope.csv")


class TestSaveExpenses(CsvTestCase):
    def test_saved_expenses_load_back_the_same(self):
        expense = _create_expense(
            id=UUID(ID_1),
            start_date=date(2026, 1, 31),
            end_date=date(2027, 1, 31),
            frequency=PaymentFrequency.YEARLY,
            category="insurance",
            merchant="Insurer",
            description="Annual",
            amount=Money.from_str("600.00"),
        )

        save_expenses(self.path, [expense])
        loaded = load_expenses(self.path)[0]

        self.assertEqual(expense_to_row(loaded), expense_to_row(expense))

    def test_amount_is_written_without_a_thousands_separator(self):
        save_expenses(
            self.path, [_create_expense(amount=Money.from_str("1234.50"))]
        )

        self.assertIn(",1234.50", self.read())
        self.assertNotIn("1,234.50", self.read())

    def test_missing_end_date_and_description_are_written_blank(self):
        row = expense_to_row(_create_expense(end_date=None, description=None))

        self.assertEqual(row["end_date"], "")
        self.assertEqual(row["description"], "")

    def test_text_with_commas_and_quotes_survives_a_round_trip(self):
        expense = _create_expense(
            merchant='Smith, "Bob" & Co', description="Rent, utilities"
        )

        save_expenses(self.path, [expense])
        loaded = load_expenses(self.path)[0]

        self.assertEqual(loaded.merchant, 'Smith, "Bob" & Co')
        self.assertEqual(loaded.description, "Rent, utilities")

    def test_saving_an_empty_list_leaves_just_the_header(self):
        save_expenses(self.path, [])

        self.assertEqual(self.read(), SAVED_HEADER)

    def test_no_temporary_files_are_left_behind(self):
        save_expenses(self.path, [_create_expense()])

        self.assertEqual([p.name for p in self.directory.iterdir()], ["expenses.csv"])

    def test_a_failure_part_way_leaves_the_original_file_untouched(self):
        self.write(HEADER + _row())
        original = self.read()

        with mock.patch(
            "budget_planner.storage.expense_csv.expense_to_row",
            side_effect=RuntimeError("disk on fire"),
        ):
            with self.assertRaises(RuntimeError):
                save_expenses(self.path, [_create_expense()])

        self.assertEqual(self.read(), original)
        self.assertEqual([p.name for p in self.directory.iterdir()], ["expenses.csv"])


class TestAddUpdateDelete(CsvTestCase):
    def setUp(self):
        super().setUp()
        self.write(HEADER + _row(id=ID_1, merchant="First") +
                   _row(id=ID_2, merchant="Second"))

    def test_add_appends_to_the_saved_expenses(self):
        new = _create_expense(merchant="Third")

        add_expense(self.path, new)

        merchants = [e.merchant for e in load_expenses(self.path)]
        self.assertEqual(merchants, ["First", "Second", "Third"])

    def test_add_with_an_existing_id_is_rejected_and_changes_nothing(self):
        before = self.read()

        with self.assertRaises(ValueError):
            add_expense(self.path, _create_expense(id=UUID(ID_1)))

        self.assertEqual(self.read(), before)

    def test_update_replaces_the_fields_and_keeps_the_position(self):
        changed = _create_expense(
            id=UUID(ID_1), merchant="First", amount=Money.from_str("99.99")
        )

        update_expense(self.path, changed)

        loaded = load_expenses(self.path)
        self.assertEqual([str(e.id) for e in loaded], [ID_1, ID_2])
        self.assertEqual(loaded[0].amount, Money.from_str("99.99"))
        self.assertEqual(loaded[1].amount, Money.from_str("35.00"))

    def test_update_with_an_unknown_id_is_rejected_and_changes_nothing(self):
        before = self.read()

        with self.assertRaises(ValueError):
            update_expense(self.path, _create_expense())

        self.assertEqual(self.read(), before)

    def test_delete_removes_only_that_expense(self):
        delete_expense(self.path, UUID(ID_1))

        loaded = load_expenses(self.path)
        self.assertEqual([str(e.id) for e in loaded], [ID_2])

    def test_delete_with_an_unknown_id_is_rejected_and_changes_nothing(self):
        before = self.read()

        with self.assertRaises(ValueError):
            delete_expense(self.path, UUID("33333333-3333-4333-8333-333333333333"))

        self.assertEqual(self.read(), before)


class TestCardIdColumn(CsvTestCase):
    def test_file_without_a_card_id_column_still_loads(self):
        self.write(HEADER + _row())

        self.assertIsNone(load_expenses(self.path)[0].card_id)

    def test_blank_card_id_means_no_card(self):
        self.write(CARD_HEADER + _row().rstrip("\n") + ",\n")

        self.assertIsNone(load_expenses(self.path)[0].card_id)

    def test_card_id_is_loaded(self):
        self.write(CARD_HEADER + _row().rstrip("\n") + f",{CARD_1}\n")

        self.assertEqual(load_expenses(self.path)[0].card_id, UUID(CARD_1))

    def test_malformed_card_id_reports_the_line_and_column(self):
        self.write(CARD_HEADER + _row().rstrip("\n") + ",not-a-uuid\n")

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("line 2", str(context.exception))
        self.assertIn("card_id", str(context.exception))

    def test_card_id_survives_a_save_and_load(self):
        expense = _create_expense(card_id=UUID(CARD_1))

        save_expenses(self.path, [expense])

        self.assertEqual(load_expenses(self.path)[0].card_id, UUID(CARD_1))

    def test_expense_without_a_card_is_written_with_a_blank_card_id(self):
        self.assertEqual(expense_to_row(_create_expense())["card_id"], "")

    def test_first_save_adds_the_card_id_column_to_an_old_file(self):
        self.write(HEADER + _row())

        add_expense(self.path, _create_expense())

        self.assertTrue(self.read().startswith(SAVED_HEADER))


class TestUnassignCard(CsvTestCase):
    def setUp(self):
        super().setUp()
        self.write(
            CARD_HEADER
            + _row(id=ID_1).rstrip("\n") + f",{CARD_1}\n"
            + _row(id=ID_2).rstrip("\n") + f",{CARD_2}\n"
        )

    def test_clears_the_card_only_on_expenses_that_use_it(self):
        unassign_card(self.path, UUID(CARD_1))

        first, second = load_expenses(self.path)
        self.assertIsNone(first.card_id)
        self.assertEqual(second.card_id, UUID(CARD_2))

    def test_returns_how_many_expenses_were_changed(self):
        self.assertEqual(unassign_card(self.path, UUID(CARD_1)), 1)

    def test_a_card_nobody_uses_changes_nothing(self):
        before = self.read()

        changed = unassign_card(
            self.path, UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
        )

        self.assertEqual(changed, 0)
        self.assertEqual(self.read(), before)

    def test_other_fields_are_kept(self):
        unassign_card(self.path, UUID(CARD_1))

        self.assertEqual(load_expenses(self.path)[0].merchant, "Phone Co")


class TestPaidThroughColumn(CsvTestCase):
    def test_a_file_without_the_column_loads_with_nothing_confirmed(self):
        self.write(CARD_HEADER + _row().rstrip("\n") + ",\n")

        self.assertIsNone(load_expenses(self.path)[0].paid_through)

    def test_the_date_is_loaded(self):
        self.write(SAVED_HEADER + _row().rstrip("\n") + ",," + "2026-10-07\n")

        self.assertEqual(load_expenses(self.path)[0].paid_through, date(2026, 10, 7))

    def test_a_bad_date_reports_the_line_and_column(self):
        self.write(SAVED_HEADER + _row().rstrip("\n") + ",,soon\n")

        with self.assertRaises(ExpenseCsvError) as context:
            load_expenses(self.path)

        self.assertIn("line 2", str(context.exception))
        self.assertIn("paid_through", str(context.exception))

    def test_the_date_survives_a_save_and_load(self):
        save_expenses(self.path, [_create_expense(paid_through=date(2026, 10, 7))])

        self.assertEqual(load_expenses(self.path)[0].paid_through, date(2026, 10, 7))

    def test_nothing_confirmed_is_written_blank(self):
        self.assertEqual(expense_to_row(_create_expense())["paid_through"], "")

    def test_the_first_save_adds_the_column_to_an_older_file(self):
        self.write(CARD_HEADER + _row().rstrip("\n") + ",\n")

        add_expense(self.path, _create_expense())

        self.assertTrue(self.read().startswith(SAVED_HEADER))
