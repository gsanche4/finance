import tempfile
import unittest
from pathlib import Path

from budget_planner.storage.category_csv import (
    add_category,
    delete_category_moving_expenses,
    load_categories,
    rename_category,
    save_categories,
)
from budget_planner.storage.csv_io import CsvDataError
from budget_planner.storage.expense_csv import load_expenses, save_expenses
from tests.helpers import _create_expense


class CategoryStorageTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.expenses_path = Path(temp.name) / "expenses.csv"
        self.categories_path = Path(temp.name) / "categories.csv"

    def save(self, *categories):
        save_expenses(self.expenses_path, [_create_expense(category=c) for c in categories])

    def used(self):
        return [e.category for e in load_expenses(self.expenses_path)]


class TestLoadAndSave(CategoryStorageTestCase):
    def test_a_missing_file_means_no_categories(self):
        self.assertEqual(load_categories(self.categories_path), [])

    def test_names_round_trip(self):
        save_categories(self.categories_path, ["Pets", "Gifts"])

        self.assertEqual(load_categories(self.categories_path), ["Pets", "Gifts"])

    def test_a_duplicate_name_fails_with_its_line_number(self):
        self.categories_path.write_text("name\nPets\npets\n", encoding="utf-8")

        with self.assertRaisesRegex(CsvDataError, "line 3"):
            load_categories(self.categories_path)

    def test_a_blank_name_fails_loudly(self):
        self.categories_path.write_text("name\n \n", encoding="utf-8")

        with self.assertRaises(CsvDataError):
            load_categories(self.categories_path)


class TestAdd(CategoryStorageTestCase):
    def test_a_new_category_is_saved_trimmed(self):
        self.save("health")

        self.assertEqual(add_category(self.expenses_path, self.categories_path, " Pets "), "Pets")
        self.assertEqual(load_categories(self.categories_path), ["Pets"])

    def test_a_name_an_expense_already_uses_is_refused(self):
        self.save("health")

        with self.assertRaises(ValueError):
            add_category(self.expenses_path, self.categories_path, "Health")
        self.assertFalse(self.categories_path.exists())


class TestRename(CategoryStorageTestCase):
    def test_every_expense_in_it_changes_and_others_do_not(self):
        self.save("old", "Old", "other")

        changed = rename_category(self.expenses_path, self.categories_path, "old", "New")

        self.assertEqual(changed, 2)
        self.assertEqual(self.used(), ["New", "New", "other"])

    def test_a_category_with_no_expenses_is_renamed_in_the_file(self):
        self.save("other")
        save_categories(self.categories_path, ["Pets"])

        rename_category(self.expenses_path, self.categories_path, "pets", "Animals")

        self.assertEqual(load_categories(self.categories_path), ["Animals"])

    def test_changing_only_the_capitals_is_allowed(self):
        self.save("utility")

        rename_category(self.expenses_path, self.categories_path, "utility", "Utility")

        self.assertEqual(self.used(), ["Utility"])

    def test_taking_another_categorys_name_is_refused_and_changes_nothing(self):
        self.save("a", "b")

        with self.assertRaises(ValueError):
            rename_category(self.expenses_path, self.categories_path, "a", "B")
        self.assertEqual(self.used(), ["a", "b"])


class TestDelete(CategoryStorageTestCase):
    def test_its_expenses_move_to_the_chosen_category(self):
        self.save("old", "old", "keep")

        moved = delete_category_moving_expenses(
            self.expenses_path, self.categories_path, "old", "KEEP"
        )

        self.assertEqual(moved, 2)
        self.assertEqual(self.used(), ["keep", "keep", "keep"])

    def test_the_target_may_be_one_added_with_no_expenses(self):
        self.save("old")
        save_categories(self.categories_path, ["Pets"])

        delete_category_moving_expenses(self.expenses_path, self.categories_path, "old", "pets")

        self.assertEqual(self.used(), ["Pets"])

    def test_an_empty_category_needs_no_target(self):
        self.save("keep")
        save_categories(self.categories_path, ["Pets"])

        moved = delete_category_moving_expenses(self.expenses_path, self.categories_path, "Pets", None)

        self.assertEqual(moved, 0)
        self.assertEqual(load_categories(self.categories_path), [])

    def test_a_category_with_expenses_needs_a_target_and_changes_nothing_without_one(self):
        self.save("old")

        with self.assertRaises(ValueError):
            delete_category_moving_expenses(self.expenses_path, self.categories_path, "old", None)
        self.assertEqual(self.used(), ["old"])

    def test_it_cannot_move_to_itself_or_to_a_category_that_does_not_exist(self):
        self.save("old", "keep")

        for target in ("OLD", "nowhere"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                delete_category_moving_expenses(
                    self.expenses_path, self.categories_path, "old", target
                )
        self.assertEqual(self.used(), ["old", "keep"])

    def test_a_listed_name_is_removed_from_the_file_too(self):
        self.save("old", "keep")
        save_categories(self.categories_path, ["Old"])

        delete_category_moving_expenses(self.expenses_path, self.categories_path, "old", "keep")

        self.assertEqual(load_categories(self.categories_path), [])


if __name__ == "__main__":
    unittest.main()
