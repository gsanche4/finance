import tempfile
import unittest
from pathlib import Path

from budget_planner.storage.expense_csv import load_expenses, save_expenses
from budget_planner.storage.merchant_csv import load_merchants, save_merchants
from budget_planner.storage.merchant_link import (
    delete_merchant_moving_expenses,
    link_merchants,
    load_with_merchants,
)
from budget_planner.storage.merchant_csv import update_merchant
from dataclasses import replace
from budget_planner.domain.merchant import Merchant

from tests.helpers import _create_expense

ICON = "11111111-1111-4111-8111-111111111111.png"


class LinkTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.expenses_path = Path(temp.name) / "expenses.csv"
        self.merchants_path = Path(temp.name) / "merchants.csv"

    def save(self, *expenses):
        save_expenses(self.expenses_path, list(expenses))

    def link(self):
        return link_merchants(self.expenses_path, self.merchants_path)


class TestLinkMerchants(LinkTestCase):
    def test_every_expense_ends_up_with_a_merchant_of_its_name(self):
        self.save(_create_expense(merchant="Gym"), _create_expense(merchant="Phone"))

        count = self.link()

        merchants = {m.id: m.name for m in load_merchants(self.merchants_path)}
        names = [merchants[e.merchant_id] for e in load_expenses(self.expenses_path)]
        self.assertEqual(count, 2)
        self.assertEqual(names, ["Gym", "Phone"])

    def test_expenses_of_the_same_merchant_share_one_record(self):
        self.save(_create_expense(merchant="Gym"), _create_expense(merchant="gym"))

        self.link()

        expenses = load_expenses(self.expenses_path)
        self.assertEqual(expenses[0].merchant_id, expenses[1].merchant_id)
        self.assertEqual(len(load_merchants(self.merchants_path)), 1)

    def test_the_icon_moves_to_the_merchant_and_is_shared(self):
        self.save(_create_expense(merchant="Gym", icon=ICON), _create_expense(merchant="Gym"))

        self.link()

        self.assertEqual(load_merchants(self.merchants_path)[0].icon, ICON)

    def test_running_it_twice_changes_nothing_the_second_time(self):
        self.save(_create_expense(merchant="Gym"))
        self.link()
        before = (self.expenses_path.read_text(), self.merchants_path.read_text())

        count = self.link()

        self.assertEqual(count, 0)
        self.assertEqual((self.expenses_path.read_text(), self.merchants_path.read_text()), before)

    def test_a_new_expense_added_later_is_linked_without_touching_the_others(self):
        self.save(_create_expense(merchant="Gym"))
        self.link()
        first = load_expenses(self.expenses_path)[0]
        self.save(first, _create_expense(merchant="Gym"), _create_expense(merchant="Vet"))

        count = self.link()

        expenses = load_expenses(self.expenses_path)
        self.assertEqual(count, 2)
        self.assertEqual(expenses[0].merchant_id, first.merchant_id)
        self.assertEqual(expenses[1].merchant_id, first.merchant_id)
        self.assertEqual(len(load_merchants(self.merchants_path)), 2)

    def test_an_existing_merchant_with_that_name_is_reused(self):
        existing = Merchant(name="Gym", icon=ICON)
        save_merchants(self.merchants_path, [existing])
        self.save(_create_expense(merchant="GYM"))

        self.link()

        self.assertEqual(load_expenses(self.expenses_path)[0].merchant_id, existing.id)
        self.assertEqual(load_merchants(self.merchants_path), [existing])

    def test_nothing_else_about_an_expense_changes(self):
        original = _create_expense(merchant="Gym", description="Monthly", icon=ICON)
        self.save(original)

        self.link()

        loaded = load_with_merchants(self.expenses_path, self.merchants_path)[0]
        self.assertEqual(
            (loaded.id, loaded.merchant, loaded.description, loaded.amount, loaded.icon, loaded.start_date),
            (original.id, "Gym", "Monthly", original.amount, ICON, original.start_date),
        )

    def test_no_expenses_means_nothing_is_written(self):
        self.save()

        self.assertEqual(self.link(), 0)
        self.assertFalse(self.merchants_path.exists())

    def test_a_bad_expenses_file_fails_loudly_and_writes_nothing(self):
        self.expenses_path.write_text("id,start_date\nx,y\n")

        with self.assertRaises(ValueError):
            self.link()

        self.assertFalse(self.merchants_path.exists())


class TestLoadWithMerchants(LinkTestCase):
    def test_it_links_and_shows_the_merchants_name_and_icon(self):
        self.save(_create_expense(merchant="Gym", icon=ICON))

        expense = load_with_merchants(self.expenses_path, self.merchants_path)[0]

        self.assertIsNotNone(expense.merchant_id)
        self.assertEqual((expense.merchant, expense.icon), ("Gym", ICON))

    def test_renaming_a_merchant_renames_it_on_every_expense(self):
        self.save(_create_expense(merchant="Gym"), _create_expense(merchant="gym"))
        self.link()
        merchant = load_merchants(self.merchants_path)[0]
        update_merchant(self.merchants_path, replace(merchant, name="Fitness Club"))

        names = [e.merchant for e in load_with_merchants(self.expenses_path, self.merchants_path)]

        self.assertEqual(names, ["Fitness Club", "Fitness Club"])

    def test_the_expense_file_keeps_no_copy_of_a_linked_name_or_icon(self):
        self.save(_create_expense(merchant="Gym", icon=ICON))
        self.link()

        raw = load_expenses(self.expenses_path)[0]
        shown = load_with_merchants(self.expenses_path, self.merchants_path)[0]

        self.assertEqual((raw.merchant, raw.icon), ("", None))
        self.assertEqual((shown.merchant, shown.icon), ("Gym", ICON))

    def test_a_link_to_a_merchant_that_is_gone_fails_loudly(self):
        self.save(_create_expense(merchant="Gym"))
        self.link()
        self.merchants_path.write_text("id,name,icon\n", encoding="utf-8")

        with self.assertRaises(ValueError):
            self.link()


class TestDeleteMerchantMovingExpenses(LinkTestCase):
    def setUp(self):
        super().setUp()
        self.save(
            _create_expense(merchant="Gym", icon=ICON),
            _create_expense(merchant="Gym"),
            _create_expense(merchant="Phone"),
        )
        self.link()
        self.gym, self.phone = load_merchants(self.merchants_path)

    def delete(self, gone, target):
        return delete_merchant_moving_expenses(
            self.expenses_path, self.merchants_path, gone.id, target.id
        )

    def test_its_expenses_move_to_the_chosen_merchant(self):
        moved, _ = self.delete(self.gym, self.phone)

        expenses = load_with_merchants(self.expenses_path, self.merchants_path)
        self.assertEqual(moved, 2)
        self.assertEqual({e.merchant for e in expenses}, {"Phone"})
        self.assertEqual({e.merchant_id for e in expenses}, {self.phone.id})

    def test_the_merchant_is_removed_and_the_others_kept(self):
        self.delete(self.gym, self.phone)

        self.assertEqual(load_merchants(self.merchants_path), [self.phone])

    def test_it_returns_the_deleted_icon_so_the_file_can_be_removed(self):
        _, icon = self.delete(self.gym, self.phone)

        self.assertEqual(icon, ICON)

    def test_the_expenses_take_the_targets_icon_not_the_deleted_ones(self):
        self.delete(self.gym, self.phone)

        self.assertTrue(all(e.icon is None for e in load_expenses(self.expenses_path)))

    def test_moving_to_itself_is_refused_and_changes_nothing(self):
        before = (self.expenses_path.read_text(), self.merchants_path.read_text())

        with self.assertRaisesRegex(ValueError, "different merchant"):
            self.delete(self.gym, self.gym)

        self.assertEqual((self.expenses_path.read_text(), self.merchants_path.read_text()), before)

    def test_an_unknown_target_is_refused_and_changes_nothing(self):
        before = (self.expenses_path.read_text(), self.merchants_path.read_text())

        with self.assertRaisesRegex(ValueError, "no merchant"):
            self.delete(self.gym, Merchant(name="Nobody"))

        self.assertEqual((self.expenses_path.read_text(), self.merchants_path.read_text()), before)

    def test_a_merchant_with_no_expenses_moves_nothing(self):
        spare = Merchant(name="Spare")
        save_merchants(self.merchants_path, [self.gym, self.phone, spare])

        moved, _ = self.delete(spare, self.phone)

        self.assertEqual(moved, 0)
        self.assertEqual(len(load_merchants(self.merchants_path)), 2)


if __name__ == "__main__":
    unittest.main()
