import io
from dataclasses import replace
import re
import unittest

from budget_planner.storage.merchant_csv import load_merchants
from budget_planner.web.icons import MAX_ICON_BYTES

from tests.web.helpers import DENTIST, WebTestCase, form_values

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 30
JPG = b"\xff\xd8\xff\xe0" + b"0" * 30
FORM = {
    "merchant": "Dentist", "amount": "50.00", "category": "health", "card_id": "",
    "frequency": "monthly", "start_date": "2026-01-15", "end_date": "",
    "description": "", "paid_through": "",
}


def upload(data, name="pic.png"):
    return {"icon_file": (io.BytesIO(data), name)}


class IconTestCase(WebTestCase):
    def set_icon(self, data=PNG, name="pic.png", **extra):
        return self.post(f"/expenses/{DENTIST}", {**FORM, **upload(data, name), **extra})

    def icon_files(self):
        folder = self.directory / "icons"
        return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


class TestShowingIcons(IconTestCase):
    def test_an_expense_with_no_icon_shows_a_blank_placeholder(self):
        _, html = self.get_page("/expenses")

        self.assertIn('class="icon icon-blank"', html)
        self.assertNotIn("<img", html)

    def test_an_uploaded_icon_shows_beside_the_name_on_both_pages(self):
        self.set_icon()

        for path in ("/expenses", "/"):
            _, html = self.get_page(path)
            with self.subTest(path=path):
                self.assertIn('<img class="icon" src="/icons/', html)

    def test_the_picture_is_served_from_the_icons_folder(self):
        self.set_icon()
        name = self.saved(DENTIST).icon

        response = self.client.get(f"/icons/{name}")
        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, PNG)
        self.assertEqual(response.mimetype, "image/png")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_a_name_that_is_not_one_of_ours_is_a_404(self):
        for name in ("secret.txt", "..%2Fexpenses.csv", "x.svg", "expenses.csv"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(f"/icons/{name}").status_code, 404)

    def test_a_real_file_in_the_icons_folder_that_is_not_one_of_ours_is_still_a_404(self):
        folder = self.directory / "icons"
        folder.mkdir()
        (folder / "notes.txt").write_text("private")
        (folder / "evil.svg").write_text("<svg><script>alert(1)</script></svg>")

        for name in ("notes.txt", "evil.svg"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(f"/icons/{name}").status_code, 404)

    def test_a_missing_picture_is_a_404(self):
        self.assertEqual(
            self.client.get("/icons/11111111-1111-4111-8111-111111111111.png").status_code, 404
        )

    def test_the_edit_page_offers_a_picture_field_and_shows_the_current_one(self):
        self.set_icon()

        _, html = self.get_page(f"/expenses/{DENTIST}")

        self.assertIn('type="file"', html)
        self.assertIn('enctype="multipart/form-data"', html)
        self.assertIn("remove_icon", html)

    def test_the_security_policy_still_allows_only_our_own_images(self):
        response = self.client.get("/expenses")

        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])


class TestUploading(IconTestCase):
    def test_saving_with_a_picture_stores_it_and_remembers_the_name(self):
        response, _ = self.set_icon()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.icon_files(), [self.saved(DENTIST).icon])

    def test_the_stored_name_is_generated_not_the_uploaded_name(self):
        self.set_icon(name="../../evil.png")

        self.assertRegex(self.saved(DENTIST).icon, r"^[0-9a-f-]{36}\.png$")

    def test_the_type_comes_from_the_bytes_not_the_file_name(self):
        self.set_icon(data=JPG, name="looks-like.png")

        self.assertTrue(self.saved(DENTIST).icon.endswith(".jpg"))

    def test_saving_without_a_picture_keeps_the_current_one(self):
        self.set_icon()
        before = self.saved(DENTIST).icon

        self.post(f"/expenses/{DENTIST}", {**FORM, "amount": "51.00"})

        self.assertEqual(self.saved(DENTIST).icon, before)

    def test_a_new_picture_replaces_and_deletes_the_old_file(self):
        self.set_icon()
        old = self.saved(DENTIST).icon

        self.set_icon(data=JPG)

        self.assertNotEqual(self.saved(DENTIST).icon, old)
        self.assertEqual(self.icon_files(), [self.saved(DENTIST).icon])

    def test_remove_clears_the_icon_and_deletes_the_file(self):
        self.set_icon()

        self.post(f"/expenses/{DENTIST}", {**FORM, "remove_icon": "1"})

        self.assertIsNone(self.saved(DENTIST).icon)
        self.assertEqual(self.icon_files(), [])

    def test_a_picture_can_be_added_while_creating_an_expense(self):
        self.post("/expenses/new", {**FORM, "merchant": "Vet", **upload(PNG)})

        added = next(e for e in self.load() if e.merchant == "Vet")
        self.assertIsNotNone(added.icon)

    def test_the_merchant_link_survives_saving_the_edit_form(self):
        link = self.saved(DENTIST).merchant_id

        self.set_icon()

        self.assertEqual(self.saved(DENTIST).merchant_id, link)

    def test_deleting_the_expense_keeps_the_merchants_picture(self):
        self.set_icon()

        self.post(f"/expenses/{DENTIST}/delete")

        self.assertEqual(len(self.icon_files()), 1)

    def test_the_picture_is_stored_on_the_merchant_not_the_expense(self):
        self.set_icon()

        merchant = next(m for m in load_merchants(self.merchants_path) if m.name == "Dentist")
        self.assertEqual(self.icon_files(), [merchant.icon])

    def test_a_picture_set_on_one_expense_shows_on_every_expense_of_that_merchant(self):
        self.post("/expenses/new", {**FORM, "merchant": "dentist", "description": "Second"})
        self.set_icon()

        _, html = self.get_page("/expenses")

        self.assertEqual(html.count('<img class="icon" src="/icons/'), 2)

    def test_a_picture_for_a_new_merchant_creates_it_with_that_picture(self):
        self.post("/expenses/new", {**FORM, "merchant": "Vet", **upload(PNG)})

        vet = next(m for m in load_merchants(self.merchants_path) if m.name == "Vet")
        self.assertEqual(self.icon_files(), [vet.icon])

    def test_a_new_picture_replaces_the_merchants_old_one_for_everyone(self):
        self.post("/expenses/new", {**FORM, "merchant": "dentist", "description": "Second"})
        self.set_icon()
        old = self.icon_files()

        self.set_icon(data=JPG)

        self.assertNotEqual(self.icon_files(), old)
        self.assertEqual(len(self.icon_files()), 1)


class TestRefusedUploads(IconTestCase):
    def assert_refused(self, response, html, message):
        self.assertEqual(response.status_code, 400)
        self.assertIn(message, html)
        self.assertEqual(self.icon_files(), [])
        self.assertIsNone(self.saved(DENTIST).icon)

    def test_a_file_that_is_not_a_picture(self):
        response, html = self.set_icon(data=b"hello", name="a.png")

        self.assert_refused(response, html, "use a PNG, JPEG, GIF or WebP")

    def test_an_svg_is_refused_because_it_can_carry_scripts(self):
        response, html = self.set_icon(data=b"<svg><script>alert(1)</script></svg>", name="a.svg")

        self.assert_refused(response, html, "use a PNG, JPEG, GIF or WebP")

    def test_a_picture_over_the_limit(self):
        response, html = self.set_icon(data=PNG + b"0" * MAX_ICON_BYTES)

        self.assert_refused(response, html, "bigger than 256 KB")

    def test_a_huge_request_is_refused_outright(self):
        response, _ = self.set_icon(data=PNG + b"0" * (MAX_ICON_BYTES * 3))

        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.icon_files(), [])

    def test_the_problem_is_shown_beside_the_picture_field(self):
        _, html = self.set_icon(data=b"hello")

        note = re.search(r'id="note-icon_file"[^>]*>(.*?)</p>', html, re.S).group(1)
        self.assertIn("Problem:", note)

    def test_a_refused_picture_does_not_lose_the_other_fields(self):
        _, html = self.set_icon(data=b"hello", merchant="Dentist 2")

        self.assertEqual(form_values(html)["merchant"], "Dentist 2")

    def test_a_form_mistake_stores_no_picture(self):
        response, _ = self.set_icon(amount="abc")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.icon_files(), [])


if __name__ == "__main__":
    unittest.main()
