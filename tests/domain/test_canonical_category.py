import unittest

from budget_planner.domain.category import canonical_category


class TestCanonicalCategory(unittest.TestCase):
    def test_a_known_name_in_any_case_gives_the_saved_spelling(self):
        self.assertEqual(canonical_category("Health", ["health", "fitness"]), "health")
        self.assertEqual(canonical_category("FITNESS", ["health", "fitness"]), "fitness")

    def test_surrounding_spaces_are_ignored_when_matching(self):
        self.assertEqual(canonical_category("  health ", ["health"]), "health")

    def test_a_new_name_is_kept_as_typed(self):
        self.assertEqual(canonical_category("Pets", ["health"]), "Pets")

    def test_with_nothing_known_the_text_is_kept(self):
        self.assertEqual(canonical_category("Pets", []), "Pets")
