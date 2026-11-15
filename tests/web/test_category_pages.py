from urllib.parse import quote

from budget_planner.storage.category_csv import load_categories
from tests.web.helpers import WebTestCase, table_rows, visible_text


class CategoryWebTestCase(WebTestCase):
    def categories_path(self):
        return self.app.config["CATEGORIES_PATH"]

    def names(self):
        _, html = self.get_page("/categories")
        return [r["cells"][:2] for r in table_rows(html, "categories-table")[1:] if "draft-row" not in r["class"]]

    def categories_of_expenses(self):
        return sorted(e.category for e in self.load())


class TestCategoriesPage(CategoryWebTestCase):
    def test_it_lists_each_category_with_its_count_titled_and_is_in_the_menu(self):
        response, html = self.get_page("/categories")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.names(),
            [["Fitness", "1"], ["Health", "1"], ["Loan", "1"], ["Utility", "1"]],
        )
        self.assertIn('href="/categories"', html)

    def test_the_old_month_by_month_report_is_gone(self):
        _, html = self.get_page("/categories?month=2026-12")

        self.assertNotIn("Earlier", html)
        self.assertNotIn("category-table", html)

    def test_adding_a_category_lists_it_with_no_expenses(self):
        response, _ = self.post("/categories", {"name": "Pets"})

        self.assertEqual(response.status_code, 302)
        self.assertIn("Added Pets.", visible_text(self.follow(response)))
        self.assertIn(["Pets", "0"], self.names())
        self.assertEqual(load_categories(self.categories_path()), ["Pets"])

    def test_a_blank_or_existing_name_is_refused_beside_the_field(self):
        for text in ("", "  ", "HEALTH"):
            with self.subTest(text=text):
                response, html = self.post("/categories", {"name": text})
                self.assertEqual(response.status_code, 400)
                self.assertIn("Problem:", visible_text(html))
        self.assertFalse(self.categories_path().exists())

    def test_adding_starts_from_a_button_that_opens_a_hidden_row_in_the_table(self):
        _, html = self.get_page("/categories")

        self.assertIn("+ Add category", visible_text(html))
        self.assertIn('id="draft-row" hidden', html)

    def test_a_refused_name_comes_back_in_an_open_row_with_what_was_typed(self):
        _, html = self.post("/categories", {"name": "HEALTH"})

        self.assertNotIn('id="draft-row" hidden', html)
        self.assertIn('value="HEALTH"', html)

    def test_an_added_category_is_offered_when_adding_an_expense(self):
        self.post("/categories", {"name": "Pets"})

        _, html = self.get_page("/expenses/new")

        self.assertIn('<option value="Pets">', html)


class TestRenameCategory(CategoryWebTestCase):
    def rename(self, name, new_name):
        """What the table does when a name is edited: the old name in the URL, the new as `value`."""
        return self.post("/categories/rename?name=" + quote(name), {"value": new_name})

    def test_each_name_in_the_table_is_ready_to_be_renamed_in_place(self):
        _, html = self.get_page("/categories")

        self.assertIn('data-url="/categories/rename?name=health"', html)
        self.assertIn('class="cell name-cell"', html)

    def test_there_is_no_separate_rename_page(self):
        self.assertEqual(self.get_page("/categories/rename?name=health")[0].status_code, 405)

    def test_an_unknown_category_is_a_404(self):
        response, _ = self.rename("nothing", "x")

        self.assertEqual(response.status_code, 404)

    def test_renaming_changes_every_expense_in_it(self):
        response, _ = self.rename("health", "Medical")

        self.assertEqual(response.status_code, 200)
        self.assertIn(["Medical", "1"], self.names())
        self.assertNotIn("health", self.categories_of_expenses())

    def test_a_rename_is_confirmed_on_the_next_page(self):
        self.rename("health", "Medical")

        _, html = self.get_page("/categories")

        self.assertIn("Renamed health to Medical.", visible_text(html))

    def test_taking_another_categorys_name_is_refused_and_nothing_changes(self):
        response, text = self.rename("health", "Fitness")

        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", text)
        self.assertIn("health", self.categories_of_expenses())

    def test_a_blank_name_is_refused(self):
        response, _ = self.rename("health", " ")

        self.assertEqual(response.status_code, 400)

    def test_a_name_with_a_slash_or_ampersand_works(self):
        self.rename("health", "Food & Drink/Other")

        response, _ = self.rename("Food & Drink/Other", "Meals")
        self.assertEqual(response.status_code, 200)

    def test_it_needs_the_secret_token(self):
        response = self.client.post(
            "/categories/rename?name=health", data={"value": "x"}
        )

        self.assertEqual(response.status_code, 403)


class TestDeleteCategory(CategoryWebTestCase):
    def delete(self, name, move_to=None):
        data = {"name": name}
        if move_to is not None:
            data["move_to"] = move_to
        return self.post("/categories/delete", data)

    def test_it_asks_where_to_move_the_expenses_and_deletes_nothing_yet(self):
        response, html = self.get_page("/categories/delete?name=health")

        self.assertEqual(response.status_code, 200)
        self.assertIn("1 expense use this category", visible_text(html))
        self.assertIn('<option value="fitness">', html)
        self.assertNotIn('<option value="health">', html)
        self.assertIn("health", self.categories_of_expenses())

    def test_choosing_a_category_moves_the_expenses_then_deletes(self):
        response, _ = self.delete("health", "fitness")

        self.assertEqual(response.status_code, 302)
        self.assertIn("Moved 1 expense to fitness.", visible_text(self.follow(response)))
        self.assertEqual(self.categories_of_expenses().count("fitness"), 2)
        self.assertNotIn("health", self.categories_of_expenses())
        self.assertNotIn("Health", [n[0] for n in self.names()])

    def test_without_a_choice_it_is_refused_and_nothing_moves(self):
        for move_to in (None, "", "nowhere", "health"):
            with self.subTest(move_to=move_to):
                response, html = self.delete("health", move_to)
                self.assertEqual(response.status_code, 400)
                self.assertIn("Choose which category", visible_text(html))
        self.assertIn("health", self.categories_of_expenses())

    def test_an_empty_category_is_deleted_without_a_target(self):
        self.post("/categories", {"name": "Pets"})

        response, _ = self.delete("Pets")

        self.assertEqual(response.status_code, 302)
        self.assertNotIn(["Pets", "0"], self.names())

    def test_the_last_category_cannot_be_moved_anywhere(self):
        for name in ("fitness", "loan", "utility"):
            self.delete(name, "health")

        _, html = self.get_page("/categories/delete?name=health")

        self.assertIn("no other category", visible_text(html))
