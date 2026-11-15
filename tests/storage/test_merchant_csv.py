import unittest
from dataclasses import replace
from uuid import UUID

from budget_planner.domain.merchant import Merchant
from budget_planner.storage.csv_io import CsvDataError
from budget_planner.storage.merchant_csv import (
    add_merchant,
    delete_merchant,
    load_merchants,
    save_merchants,
    update_merchant,
)

from tests.storage.helpers import CsvTestCase

HEADER = "id,name,icon\n"
ID_1 = "11111111-1111-4111-8111-111111111111"
ID_2 = "22222222-2222-4222-8222-222222222222"
ICON = "33333333-3333-4333-8333-333333333333.png"


class MerchantCsvTestCase(CsvTestCase):
    file_name = "merchants.csv"


class TestLoadMerchants(MerchantCsvTestCase):
    def test_a_missing_file_means_no_merchants_yet(self):
        self.assertEqual(load_merchants(self.path), [])

    def test_it_loads_id_name_and_icon(self):
        self.write(HEADER + f"{ID_1},Gym,{ICON}\n")

        merchant = load_merchants(self.path)[0]

        self.assertEqual((merchant.id, merchant.name, merchant.icon), (UUID(ID_1), "Gym", ICON))

    def test_a_blank_icon_means_no_icon(self):
        self.write(HEADER + f"{ID_1},Gym,\n")

        self.assertIsNone(load_merchants(self.path)[0].icon)

    def test_a_file_without_an_icon_column_still_loads(self):
        self.write(f"id,name\n{ID_1},Gym\n")

        self.assertIsNone(load_merchants(self.path)[0].icon)

    def test_a_file_saved_by_excel_with_a_marker_loads(self):
        self.write(HEADER + f"{ID_1},Gym,\n", encoding="utf-8-sig")

        self.assertEqual(load_merchants(self.path)[0].name, "Gym")

    def test_a_missing_column_is_reported(self):
        self.write("id,icon\n")

        with self.assertRaisesRegex(CsvDataError, "missing column"):
            load_merchants(self.path)

    def test_a_blank_name_fails_with_its_line_number(self):
        self.write(HEADER + f"{ID_1},,\n")

        with self.assertRaisesRegex(CsvDataError, "line 2"):
            load_merchants(self.path)

    def test_a_bad_id_fails_with_its_line_number(self):
        self.write(HEADER + f"{ID_1},Gym,\nnot-an-id,Phone,\n")

        with self.assertRaisesRegex(CsvDataError, "line 3.*id"):
            load_merchants(self.path)

    def test_an_icon_that_could_point_elsewhere_is_refused(self):
        self.write(HEADER + f"{ID_1},Gym,../secret.png\n")

        with self.assertRaisesRegex(CsvDataError, "icon"):
            load_merchants(self.path)

    def test_a_duplicate_id_is_refused(self):
        self.write(HEADER + f"{ID_1},Gym,\n{ID_1},Phone,\n")

        with self.assertRaisesRegex(CsvDataError, "line 3.*duplicate id"):
            load_merchants(self.path)

    def test_a_duplicate_name_in_any_case_is_refused(self):
        self.write(HEADER + f"{ID_1},Gym,\n{ID_2},GYM,\n")

        with self.assertRaisesRegex(CsvDataError, "line 3.*duplicate name"):
            load_merchants(self.path)


class TestSaveMerchants(MerchantCsvTestCase):
    def test_saving_then_loading_gives_the_same_merchants(self):
        merchants = [Merchant(name="Gym", icon=ICON), Merchant(name="Phone, Inc.")]

        save_merchants(self.path, merchants)

        loaded = load_merchants(self.path)
        self.assertEqual(loaded, merchants)
        self.assertEqual([m.name for m in loaded], ["Gym", "Phone, Inc."])
        self.assertEqual([m.icon for m in loaded], [ICON, None])

    def test_the_header_is_written(self):
        save_merchants(self.path, [])

        self.assertEqual(self.read(), HEADER)


class TestChangeMerchants(MerchantCsvTestCase):
    def setUp(self):
        super().setUp()
        self.gym = Merchant(name="Gym")
        save_merchants(self.path, [self.gym])

    def test_add_appends(self):
        add_merchant(self.path, Merchant(name="Phone"))

        self.assertEqual([m.name for m in load_merchants(self.path)], ["Gym", "Phone"])

    def test_add_refuses_a_name_that_is_taken_in_any_case(self):
        with self.assertRaisesRegex(ValueError, "already exists"):
            add_merchant(self.path, Merchant(name="gym"))

        self.assertEqual(len(load_merchants(self.path)), 1)

    def test_update_renames_and_keeps_the_id(self):
        update_merchant(self.path, replace(self.gym, name="Fitness club", icon=ICON))

        merchant = load_merchants(self.path)[0]
        self.assertEqual((merchant.id, merchant.name, merchant.icon), (self.gym.id, "Fitness club", ICON))

    def test_update_refuses_a_name_another_merchant_has(self):
        add_merchant(self.path, Merchant(name="Phone"))

        with self.assertRaisesRegex(ValueError, "already exists"):
            update_merchant(self.path, replace(self.gym, name="PHONE"))

    def test_update_of_an_unknown_merchant_fails(self):
        with self.assertRaisesRegex(ValueError, "no merchant"):
            update_merchant(self.path, Merchant(name="Other"))

    def test_delete_removes_only_that_merchant(self):
        add_merchant(self.path, Merchant(name="Phone"))

        delete_merchant(self.path, self.gym.id)

        self.assertEqual([m.name for m in load_merchants(self.path)], ["Phone"])

    def test_delete_of_an_unknown_merchant_fails(self):
        with self.assertRaisesRegex(ValueError, "no merchant"):
            delete_merchant(self.path, UUID(ID_2))


if __name__ == "__main__":
    unittest.main()
