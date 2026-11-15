import io
import re
import unittest
from dataclasses import replace

from budget_planner.domain.merchant import Merchant
from budget_planner.storage.expense_csv import load_expenses, save_expenses
from budget_planner.storage.merchant_csv import load_merchants, update_merchant
from budget_planner.web.merchants import check_merchant_name, merchant_rows, move_targets

from tests.helpers import _create_expense
from tests.web.helpers import DENTIST, GYM, WebTestCase, forms, table_rows, visible_text

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 30


class TestMerchantRows(unittest.TestCase):
    def test_every_merchant_is_listed_by_name_with_its_expense_count(self):
        gym, phone, spare = Merchant(name="gym"), Merchant(name="Phone"), Merchant(name="Spare")
        expenses = [
            _create_expense(merchant_id=gym.id), _create_expense(merchant_id=gym.id),
            _create_expense(merchant_id=phone.id),
        ]

        rows = merchant_rows([phone, spare, gym], expenses)

        self.assertEqual([(r.merchant.name, r.count) for r in rows],
                         [("gym", 2), ("Phone", 1), ("Spare", 0)])

    def test_no_merchants_gives_no_rows(self):
        self.assertEqual(merchant_rows([], []), [])


class TestCheckMerchantName(unittest.TestCase):
    def setUp(self):
        self.gym, self.phone = Merchant(name="Gym"), Merchant(name="Phone")

    def check(self, name, merchant=None):
        return check_merchant_name(name, [self.gym, self.phone], (merchant or self.gym).id)

    def test_a_good_name_is_trimmed_and_accepted(self):
        self.assertEqual(self.check("  Fitness "), ("Fitness", ""))

    def test_blank_is_refused(self):
        self.assertEqual(self.check("   ")[1], "must not be blank")

    def test_another_merchants_name_in_any_case_is_refused_and_explains_merging(self):
        _, problem = self.check("PHONE")

        self.assertIn("already exists", problem)
        self.assertIn("delete one", problem)

    def test_a_merchant_may_keep_or_recase_its_own_name(self):
        self.assertEqual(self.check("gym"), ("gym", ""))


class TestMoveTargets(unittest.TestCase):
    def test_it_lists_the_other_merchants_by_name(self):
        a, b, c = Merchant(name="b"), Merchant(name="A"), Merchant(name="c")

        self.assertEqual(move_targets([a, b, c], a.id), [b, c])


class MerchantTestCase(WebTestCase):
    def merchant(self, name):
        return next(m for m in load_merchants(self.merchants_path) if m.name == name)

    def icon_files(self):
        folder = self.directory / "icons"
        return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


class TestMigrationOnFirstLoad(MerchantTestCase):
    def test_an_old_file_without_merchants_is_linked_when_the_app_loads_it(self):
        raw = self.load()
        self.merchants_path.unlink()
        save_expenses(self.expenses_path, [replace(e, merchant_id=None) for e in raw])

        response, html = self.get_page("/expenses")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(load_merchants(self.merchants_path)), 4)
        self.assertTrue(all(e.merchant_id for e in self.load()))


class TestMerchantsPage(MerchantTestCase):
    def test_it_lists_each_merchant_with_its_count_and_is_in_the_menu(self):
        response, html = self.get_page("/merchants")

        names = [r["cells"][0] for r in table_rows(html, "merchants-table")[1:]]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(names, ["Dentist", "Gym", "NJCLASS", "Phone Co"])
        self.assertIn('href="/merchants"', html)

    def test_a_merchant_used_by_two_expenses_shows_two(self):
        self.post("/expenses/new", {
            "merchant": "dentist", "amount": "5.00", "category": "health", "card_id": "",
            "frequency": "monthly", "start_date": "2026-11-01", "end_date": "", "description": "x",
        })

        _, html = self.get_page("/merchants")

        row = next(r for r in table_rows(html, "merchants-table") if r["cells"][0] == "Dentist")
        self.assertEqual(row["cells"][1], "2")

    def test_it_says_when_there_are_none(self):
        from tests.web.helpers import EXPENSES_HEADER
        self.expenses_path.write_text(EXPENSES_HEADER, encoding="utf-8")
        self.merchants_path.unlink()

        _, html = self.get_page("/merchants")

        self.assertIn("No merchants yet", html)


class TestEditMerchant(MerchantTestCase):
    def edit(self, name="Dentist", **extra):
        merchant = self.merchant("Dentist")
        return self.post(f"/merchants/{merchant.id}", {"name": name, **extra})

    def test_the_form_opens_filled_in(self):
        merchant = self.merchant("Dentist")

        _, html = self.get_page(f"/merchants/{merchant.id}")

        self.assertIn('value="Dentist"', html)
        self.assertIn("Renaming changes it on all 1 expense of this merchant.", visible_text(html))

    def test_renaming_changes_it_on_every_expense(self):
        response, _ = self.edit("Tooth Doctor")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.saved(DENTIST).merchant, "Tooth Doctor")
        _, html = self.get_page("/expenses")
        self.assertIn("Tooth Doctor", html)

    def test_the_merchants_keep_their_id_when_renamed(self):
        before = self.merchant("Dentist").id

        self.edit("Tooth Doctor")

        self.assertEqual(self.merchant("Tooth Doctor").id, before)
        self.assertEqual(self.saved(DENTIST).merchant_id, before)

    def test_a_name_another_merchant_has_is_refused_beside_the_field(self):
        before = self.merchants_path.read_text()

        response, html = self.edit("gym")

        self.assertEqual(response.status_code, 400)
        note = re.search(r'id="note-name"[^>]*>(.*?)</p>', html, re.S).group(1)
        self.assertIn("already exists", note)
        self.assertEqual(self.merchants_path.read_text(), before)

    def test_a_blank_name_is_refused(self):
        response, html = self.edit("  ")

        self.assertEqual(response.status_code, 400)
        self.assertIn("must not be blank", html)

    def test_a_picture_can_be_added_and_shows_on_the_expense(self):
        response, _ = self.edit(icon_file=(io.BytesIO(PNG), "p.png"))

        icon = self.merchant("Dentist").icon
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.icon_files(), [icon])
        _, html = self.get_page("/expenses")
        self.assertIn(f"/icons/{icon}", html)

    def test_a_new_picture_replaces_the_old_file(self):
        self.edit(icon_file=(io.BytesIO(PNG), "p.png"))

        self.edit(icon_file=(io.BytesIO(b"\xff\xd8\xff\xe0" + b"0" * 20), "p.jpg"))

        self.assertEqual(self.icon_files(), [self.merchant("Dentist").icon])
        self.assertTrue(self.merchant("Dentist").icon.endswith(".jpg"))

    def test_the_picture_can_be_removed(self):
        self.edit(icon_file=(io.BytesIO(PNG), "p.png"))

        self.edit(remove_icon="1")

        self.assertIsNone(self.merchant("Dentist").icon)
        self.assertEqual(self.icon_files(), [])

    def test_something_that_is_not_a_picture_is_refused_and_changes_nothing(self):
        response, html = self.edit("Renamed", icon_file=(io.BytesIO(b"hello"), "p.png"))

        self.assertEqual(response.status_code, 400)
        self.assertIn("PNG, JPEG, GIF or WebP", html)
        self.assertEqual(self.merchant("Dentist").name, "Dentist")

    def test_an_unknown_merchant_is_a_404(self):
        self.assertEqual(self.get_page("/merchants/99999999-9999-4999-8999-999999999999")[0].status_code, 404)

    def test_it_needs_the_token(self):
        merchant = self.merchant("Dentist")

        response = self.client.post(f"/merchants/{merchant.id}", data={"name": "X"})

        self.assertEqual(response.status_code, 403)


class TestDeleteMerchant(MerchantTestCase):
    def setUp(self):
        super().setUp()
        self.dentist = self.merchant("Dentist")
        self.gym = self.merchant("Gym")

    def test_a_merchant_with_expenses_asks_where_to_move_them(self):
        response, html = self.get_page(f"/merchants/{self.dentist.id}/delete")

        self.assertEqual(response.status_code, 200)
        self.assertIn("1 expense use this merchant", visible_text(html))
        self.assertIn(f'<option value="{self.gym.id}">Gym</option>', html)
        self.assertNotIn(f'<option value="{self.dentist.id}"', html)
        self.assertEqual(len(load_merchants(self.merchants_path)), 4)

    def test_moving_and_deleting_gives_the_expenses_to_the_chosen_merchant(self):
        response, _ = self.post(f"/merchants/{self.dentist.id}/delete", {"move_to": str(self.gym.id)})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.saved(DENTIST).merchant, "Gym")
        self.assertEqual(self.saved(DENTIST).merchant_id, self.gym.id)
        self.assertNotIn("Dentist", [m.name for m in load_merchants(self.merchants_path)])
        self.assertIn("Moved 1 expense to Gym", visible_text(self.follow(response)))

    def test_other_expenses_are_untouched(self):
        self.post(f"/merchants/{self.dentist.id}/delete", {"move_to": str(self.gym.id)})

        self.assertEqual(self.saved(GYM).merchant, "Gym")
        self.assertEqual(len(self.load()), 4)

    def test_not_choosing_where_to_move_is_refused_and_nothing_is_deleted(self):
        response, html = self.post(f"/merchants/{self.dentist.id}/delete", {"move_to": ""})

        self.assertEqual(response.status_code, 400)
        self.assertIn("Choose which merchant", html)
        self.assertEqual(len(load_merchants(self.merchants_path)), 4)

    def test_moving_to_itself_or_to_a_made_up_merchant_is_refused(self):
        for target in (str(self.dentist.id), "99999999-9999-4999-8999-999999999999", "junk"):
            with self.subTest(target=target):
                response, _ = self.post(f"/merchants/{self.dentist.id}/delete", {"move_to": target})

                self.assertEqual(response.status_code, 400)
        self.assertEqual(len(load_merchants(self.merchants_path)), 4)

    def test_the_deleted_merchants_picture_file_is_removed_but_the_targets_stays(self):
        self.post(f"/merchants/{self.dentist.id}", {"name": "Dentist", "icon_file": (io.BytesIO(PNG), "a.png")})
        self.post(f"/merchants/{self.gym.id}", {"name": "Gym", "icon_file": (io.BytesIO(PNG), "b.png")})
        keep = self.merchant("Gym").icon

        self.post(f"/merchants/{self.dentist.id}/delete", {"move_to": str(self.gym.id)})

        self.assertEqual(self.icon_files(), [keep])

    def test_a_merchant_with_no_expenses_is_deleted_without_asking_where_to_move(self):
        spare = Merchant(name="Spare")
        from budget_planner.storage.merchant_csv import add_merchant
        add_merchant(self.merchants_path, spare)

        _, html = self.get_page(f"/merchants/{spare.id}/delete")
        response, _ = self.post(f"/merchants/{spare.id}/delete")

        self.assertIn("No expenses use this merchant", visible_text(html))
        self.assertNotIn("move_to", html)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("Spare", [m.name for m in load_merchants(self.merchants_path)])

    def test_the_only_merchant_with_expenses_cannot_be_deleted(self):
        for name in ("Gym", "NJCLASS", "Phone Co"):
            other = self.merchant(name)
            self.post(f"/merchants/{other.id}/delete", {"move_to": str(self.dentist.id)})

        _, html = self.get_page(f"/merchants/{self.dentist.id}/delete")

        self.assertIn("no other merchant", visible_text(html))
        self.assertNotIn("confirm-delete", html)

    def test_it_needs_the_token(self):
        response = self.client.post(f"/merchants/{self.dentist.id}/delete", data={"move_to": str(self.gym.id)})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(len(load_merchants(self.merchants_path)), 4)

    def test_it_cannot_be_done_with_a_link(self):
        self.get_page(f"/merchants/{self.dentist.id}/delete?move_to={self.gym.id}")

        self.assertEqual(len(load_merchants(self.merchants_path)), 4)


class TestMerchantPicker(MerchantTestCase):
    def test_the_table_cell_and_form_suggest_existing_merchants(self):
        _, table = self.get_page("/expenses")
        _, form = self.get_page("/expenses/new")

        for html in (table, form):
            self.assertIn('<datalist id="merchant-options">', html)
            self.assertIn('<option value="Gym">', html)

    def test_typing_a_new_name_in_the_form_creates_the_merchant(self):
        self.post("/expenses/new", {
            "merchant": "Corner Cafe", "amount": "5.00", "category": "food", "card_id": "",
            "frequency": "monthly", "start_date": "2026-11-01", "end_date": "", "description": "",
        })

        self.assertIn("Corner Cafe", [m.name for m in load_merchants(self.merchants_path)])

    def test_typing_an_existing_name_does_not_duplicate_it(self):
        self.post("/expenses/new", {
            "merchant": "GYM", "amount": "5.00", "category": "food", "card_id": "",
            "frequency": "monthly", "start_date": "2026-11-01", "end_date": "", "description": "",
        })

        self.assertEqual(len(load_merchants(self.merchants_path)), 4)

    def test_the_mass_change_can_move_expenses_to_a_merchant(self):
        gym = self.merchant("Gym")

        self.post("/expenses/bulk", {"ids": [DENTIST], "change_merchant": "1", "merchant": "gym"})

        self.assertEqual(self.saved(DENTIST).merchant_id, gym.id)


if __name__ == "__main__":
    unittest.main()
