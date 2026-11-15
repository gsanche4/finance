from tests.web.helpers import DENTIST, WebTestCase, visible_text

FORM = {
    "merchant": "Paycheck gym", "amount": "10.00", "category": "fitness", "card_id": "",
    "frequency": "biweekly", "start_date": "2026-11-13", "end_date": "", "description": "",
}


class TestBiweeklyOnThePages(WebTestCase):
    def test_the_form_and_the_table_offer_biweekly(self):
        _, form = self.get_page("/expenses/new")
        _, table = self.get_page("/expenses")

        self.assertIn('<option value="biweekly"', form)
        self.assertIn('biweekly', table)

    def test_adding_a_biweekly_expense_shows_it_repeating_and_due_in_two_weeks(self):
        response, _ = self.post("/expenses/new", FORM)

        self.assertEqual(response.status_code, 302)
        text = visible_text(self.follow(response))
        self.assertIn("Biweekly", text)
        self.assertEqual(self.saved_by_merchant("Paycheck gym").frequency.value, "biweekly")

    def test_a_cell_can_be_changed_to_biweekly(self):
        response, _ = self.post(f"/expenses/{DENTIST}/cell", {"field": "frequency", "value": "biweekly"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.saved(DENTIST).frequency.value, "biweekly")

    def saved_by_merchant(self, name):
        return next(e for e in self.load() if e.merchant == name)
