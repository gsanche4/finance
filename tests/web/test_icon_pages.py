import io
from dataclasses import replace
import unittest

from budget_planner.storage.merchant_csv import load_merchants
from budget_planner.web.icons import MAX_ICON_BYTES

from tests.web.helpers import DENTIST, WebTestCase, form_values, visible_text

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
        """Send a picture from the dialog on the Merchants page, for Dentist's merchant."""
        merchant_id = self.saved(DENTIST).merchant_id
        return self.post(f"/merchants/{merchant_id}/icon", {**upload(data, name), **extra})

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

    def test_the_expense_form_has_no_picture_field(self):
        self.set_icon()

        for path in (f"/expenses/{DENTIST}", "/expenses/new"):
            _, html = self.get_page(path)
            with self.subTest(path=path):
                self.assertNotIn('type="file"', html)
                self.assertNotIn("remove_icon", html)
                self.assertNotIn("multipart", html)

    def test_the_merchants_page_has_one_picture_dialog_and_a_button_on_each_picture(self):
        _, html = self.get_page("/merchants")

        self.assertEqual(html.count("<dialog"), 1)
        self.assertEqual(html.count("data-icon-edit"), 4)
        self.assertIn('type="file"', html)
        self.assertIn('src="/static/icon-dialog.js"', html)

    def test_the_security_policy_still_allows_only_our_own_images(self):
        response = self.client.get("/expenses")

        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])


class TestUploading(IconTestCase):
    def test_sending_a_picture_stores_it_and_remembers_the_name(self):
        response, _ = self.set_icon()

        self.assertEqual(response.status_code, 302)
        self.assertIn("Picture changed for Dentist", visible_text(self.follow(response)))
        self.assertEqual(self.icon_files(), [self.saved(DENTIST).icon])

    def test_the_stored_name_is_generated_not_the_uploaded_name(self):
        self.set_icon(name="../../evil.png")

        self.assertRegex(self.saved(DENTIST).icon, r"^[0-9a-f-]{36}\.png$")

    def test_the_type_comes_from_the_bytes_not_the_file_name(self):
        self.set_icon(data=JPG, name="looks-like.png")

        self.assertTrue(self.saved(DENTIST).icon.endswith(".jpg"))

    def test_saving_the_expense_form_keeps_the_current_picture(self):
        self.set_icon()
        before = self.saved(DENTIST).icon

        self.post(f"/expenses/{DENTIST}", {**FORM, "amount": "51.00"})

        self.assertEqual(self.saved(DENTIST).icon, before)

    def test_a_picture_sent_with_the_expense_form_is_ignored(self):
        self.post(f"/expenses/{DENTIST}", {**FORM, **upload(PNG)})
        self.post("/expenses/new", {**FORM, "merchant": "Vet", **upload(PNG)})

        self.assertEqual(self.icon_files(), [])

    def test_a_new_picture_replaces_and_deletes_the_old_file(self):
        self.set_icon()
        old = self.saved(DENTIST).icon

        self.set_icon(data=JPG)

        self.assertNotEqual(self.saved(DENTIST).icon, old)
        self.assertEqual(self.icon_files(), [self.saved(DENTIST).icon])

    def test_remove_clears_the_picture_and_deletes_the_file(self):
        self.set_icon()
        merchant_id = self.saved(DENTIST).merchant_id

        response, _ = self.post(f"/merchants/{merchant_id}/icon", {"remove_icon": "1"})

        self.assertIn("Picture removed for Dentist", visible_text(self.follow(response)))
        self.assertIsNone(self.saved(DENTIST).icon)
        self.assertEqual(self.icon_files(), [])

    def test_sending_nothing_changes_nothing(self):
        self.set_icon()
        before = self.saved(DENTIST).icon
        merchant_id = self.saved(DENTIST).merchant_id

        self.post(f"/merchants/{merchant_id}/icon", {})

        self.assertEqual(self.saved(DENTIST).icon, before)

    def test_the_merchant_link_survives_a_picture_change(self):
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

    def test_a_picture_shows_on_every_expense_of_that_merchant(self):
        self.post("/expenses/new", {**FORM, "merchant": "dentist", "description": "Second"})
        self.set_icon()

        _, html = self.get_page("/expenses")

        self.assertEqual(html.count('<img class="icon" src="/icons/'), 2)

    def test_it_needs_the_token(self):
        merchant_id = self.saved(DENTIST).merchant_id

        response = self.client.post(f"/merchants/{merchant_id}/icon", data=upload(PNG))

        self.assertEqual(response.status_code, 403)

    def test_an_unknown_merchant_is_a_404(self):
        response, _ = self.post("/merchants/99999999-9999-4999-8999-999999999999/icon", upload(PNG))

        self.assertEqual(response.status_code, 404)


class TestRefusedUploads(IconTestCase):
    def assert_refused(self, response, message):
        self.assertEqual(response.status_code, 302)
        self.assertIn(message, visible_text(self.follow(response)))
        self.assertEqual(self.icon_files(), [])
        self.assertIsNone(self.saved(DENTIST).icon)

    def test_a_file_that_is_not_a_picture(self):
        response, _ = self.set_icon(data=b"hello", name="a.png")

        self.assert_refused(response, "use a PNG, JPEG, GIF or WebP")

    def test_an_svg_is_refused_because_it_can_carry_scripts(self):
        response, _ = self.set_icon(data=b"<svg><script>alert(1)</script></svg>", name="a.svg")

        self.assert_refused(response, "use a PNG, JPEG, GIF or WebP")

    def test_a_picture_over_the_limit(self):
        response, _ = self.set_icon(data=PNG + b"0" * MAX_ICON_BYTES)

        self.assert_refused(response, "bigger than 256 KB")

    def test_a_huge_request_is_refused_outright(self):
        response, _ = self.set_icon(data=PNG + b"0" * (MAX_ICON_BYTES * 3))

        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.icon_files(), [])

    def test_a_refusal_is_shown_as_an_error_notice(self):
        response, _ = self.set_icon(data=b"hello")

        html = self.follow(response)
        self.assertIn("flash-error", html)


if __name__ == "__main__":
    unittest.main()
