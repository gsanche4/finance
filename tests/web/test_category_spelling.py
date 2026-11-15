from tests.web.helpers import DENTIST, GYM, WebTestCase, form_values

FORM = {
    "merchant": "Dentist", "amount": "50.00", "category": "health", "card_id": "",
    "frequency": "monthly", "start_date": "2026-01-15", "end_date": "",
    "description": "", "paid_through": "",
}


class TestOneSpellingPerCategory(WebTestCase):
    def test_the_edit_form_shows_a_category_as_the_tables_do(self):
        _, html = self.get_page(f"/expenses/{DENTIST}")

        self.assertEqual(form_values(html)["category"], "Health")

    def test_the_cell_starts_editing_with_the_shown_spelling(self):
        _, html = self.get_page("/expenses")

        self.assertIn('data-value="Health"', html)

    def test_typing_an_existing_category_in_another_case_uses_the_saved_spelling(self):
        self.post(f"/expenses/{DENTIST}", {**FORM, "category": "FITNESS"})

        self.assertEqual(self.saved(DENTIST).category, "fitness")

    def test_saving_the_form_with_what_it_showed_changes_nothing(self):
        _, html = self.get_page(f"/expenses/{DENTIST}")

        self.post(f"/expenses/{DENTIST}", {**FORM, "category": form_values(html)["category"]})

        self.assertEqual(self.saved(DENTIST).category, "health")

    def test_a_cell_edit_uses_the_saved_spelling_too(self):
        self.post(f"/expenses/{DENTIST}/cell", {"field": "category", "value": "Fitness"})

        self.assertEqual(self.saved(DENTIST).category, "fitness")

    def test_a_mass_change_uses_the_saved_spelling(self):
        self.post("/expenses/bulk", {"ids": [DENTIST, GYM], "change_category": "1", "category": "HEALTH"})

        self.assertEqual({self.saved(DENTIST).category, self.saved(GYM).category}, {"health"})

    def test_a_new_category_is_kept_as_typed(self):
        self.post(f"/expenses/{DENTIST}", {**FORM, "category": "Pets"})

        self.assertEqual(self.saved(DENTIST).category, "Pets")

    def test_suggestions_are_shown_capitalized_like_everywhere_else(self):
        _, html = self.get_page("/expenses/new")

        self.assertIn('<option value="Health">', html)
        self.assertNotIn('<option value="health">', html)
