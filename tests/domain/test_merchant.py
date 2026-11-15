import unittest
from dataclasses import replace
from uuid import UUID, uuid4

from budget_planner.domain.merchant import (
    Merchant,
    ensure_name_is_free,
    find_by_name,
    merchants_for,
    with_merchant_details,
)

from tests.helpers import _create_expense

ICON_A = "11111111-1111-4111-8111-111111111111.png"
ICON_B = "22222222-2222-4222-8222-222222222222.png"


class TestMerchant(unittest.TestCase):
    def test_a_blank_name_is_rejected(self):
        for name in ("", "   "):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Merchant(name=name)

    def test_the_name_is_trimmed(self):
        self.assertEqual(Merchant(name="  Gym ").name, "Gym")

    def test_it_has_no_icon_until_given_one(self):
        self.assertIsNone(Merchant(name="Gym").icon)

    def test_the_same_id_is_the_same_merchant_even_when_renamed(self):
        merchant = Merchant(name="Gym")

        self.assertEqual(merchant, replace(merchant, name="Fitness club"))

    def test_different_ids_are_different_merchants_with_the_same_name(self):
        self.assertNotEqual(Merchant(name="Gym"), Merchant(name="Gym"))

    def test_a_merchant_is_not_equal_to_something_else(self):
        self.assertNotEqual(Merchant(name="Gym"), "Gym")

    def test_merchants_with_the_same_id_count_once_in_a_set(self):
        merchant = Merchant(name="Gym")

        self.assertEqual(len({merchant, replace(merchant, name="Other")}), 1)


class TestFindByName(unittest.TestCase):
    def setUp(self):
        self.gym = Merchant(name="Gym Club")
        self.merchants = [Merchant(name="Phone Co"), self.gym]

    def test_it_finds_a_merchant_ignoring_case_and_spaces(self):
        self.assertIs(find_by_name(self.merchants, "  gym CLUB "), self.gym)

    def test_it_returns_none_when_there_is_no_such_merchant(self):
        self.assertIsNone(find_by_name(self.merchants, "Nobody"))

    def test_an_empty_list_finds_nothing(self):
        self.assertIsNone(find_by_name([], "Gym"))


class TestEnsureNameIsFree(unittest.TestCase):
    def setUp(self):
        self.gym = Merchant(name="Gym")

    def test_another_merchant_with_the_same_name_in_any_case_is_refused(self):
        with self.assertRaisesRegex(ValueError, "already exists"):
            ensure_name_is_free([self.gym], Merchant(name="GYM"))

    def test_a_merchant_may_keep_or_recase_its_own_name(self):
        ensure_name_is_free([self.gym], replace(self.gym, name="gym"))

    def test_a_new_name_is_fine(self):
        ensure_name_is_free([self.gym], Merchant(name="Phone"))


class TestMerchantsFor(unittest.TestCase):
    def test_each_distinct_name_gets_one_merchant(self):
        a = _create_expense(merchant="Gym")
        b = _create_expense(merchant="Phone")
        c = _create_expense(merchant="Gym")

        merchants, links = merchants_for([a, b, c], [])

        self.assertEqual(sorted(m.name for m in merchants), ["Gym", "Phone"])
        self.assertEqual(links[a.id], links[c.id])
        self.assertNotEqual(links[a.id], links[b.id])

    def test_names_are_matched_ignoring_case_and_use_the_first_spelling(self):
        a = _create_expense(merchant="Apple Music")
        b = _create_expense(merchant="apple music")

        merchants, links = merchants_for([a, b], [])

        self.assertEqual([m.name for m in merchants], ["Apple Music"])
        self.assertEqual(links[a.id], links[b.id])

    def test_an_existing_merchant_is_reused_not_duplicated(self):
        existing = Merchant(name="Gym", icon=ICON_A)
        expense = _create_expense(merchant="gym")

        merchants, links = merchants_for([expense], [existing])

        self.assertEqual(merchants, [existing])
        self.assertEqual(links[expense.id], existing.id)

    def test_a_new_merchant_takes_the_icon_of_its_expense(self):
        expense = _create_expense(merchant="Gym", icon=ICON_A)

        merchants, _ = merchants_for([expense], [])

        self.assertEqual(merchants[0].icon, ICON_A)

    def test_the_first_icon_found_wins_when_expenses_disagree(self):
        a = _create_expense(merchant="Gym", icon=ICON_A)
        b = _create_expense(merchant="Gym", icon=ICON_B)

        merchants, _ = merchants_for([a, b], [])

        self.assertEqual(merchants[0].icon, ICON_A)

    def test_an_icon_found_later_fills_a_merchant_that_had_none(self):
        a = _create_expense(merchant="Gym")
        b = _create_expense(merchant="Gym", icon=ICON_B)

        merchants, _ = merchants_for([a, b], [])

        self.assertEqual(merchants[0].icon, ICON_B)

    def test_an_existing_icon_is_never_replaced(self):
        existing = Merchant(name="Gym", icon=ICON_A)
        expense = _create_expense(merchant="Gym", icon=ICON_B)

        merchants, _ = merchants_for([expense], [existing])

        self.assertEqual(merchants[0].icon, ICON_A)

    def test_an_expense_that_is_already_linked_is_left_alone(self):
        existing = Merchant(name="Gym")
        linked = _create_expense(merchant="Something else", merchant_id=existing.id)

        merchants, links = merchants_for([linked], [existing])

        self.assertEqual(links, {})
        self.assertEqual(merchants, [existing])

    def test_a_link_to_a_merchant_that_no_longer_exists_is_made_again(self):
        orphan = _create_expense(merchant="Gym", merchant_id=uuid4())

        merchants, links = merchants_for([orphan], [])

        self.assertEqual(links[orphan.id], merchants[0].id)

    def test_nothing_to_do_for_no_expenses(self):
        self.assertEqual(merchants_for([], []), ([], {}))

    def test_the_input_lists_are_not_changed(self):
        existing = [Merchant(name="Gym")]
        expenses = [_create_expense(merchant="Phone")]

        merchants_for(expenses, existing)

        self.assertEqual(len(existing), 1)
        self.assertIsNone(expenses[0].merchant_id)


class TestWithMerchantDetails(unittest.TestCase):
    def test_a_linked_expense_shows_its_merchants_name_and_icon(self):
        merchant = Merchant(name="Fitness Club", icon=ICON_A)
        expense = _create_expense(merchant="old copy", merchant_id=merchant.id)

        shown = with_merchant_details([expense], [merchant])[0]

        self.assertEqual((shown.merchant, shown.icon), ("Fitness Club", ICON_A))

    def test_a_merchant_without_an_icon_clears_the_expenses_copy(self):
        merchant = Merchant(name="Gym")
        expense = _create_expense(merchant_id=merchant.id, icon=ICON_B)

        self.assertIsNone(with_merchant_details([expense], [merchant])[0].icon)

    def test_an_unlinked_expense_is_unchanged(self):
        expense = _create_expense(merchant="Gym", icon=ICON_A)

        self.assertEqual(with_merchant_details([expense], [])[0].icon, ICON_A)
        self.assertEqual(with_merchant_details([expense], [])[0].merchant, "Gym")

    def test_a_link_to_an_unknown_merchant_is_unchanged(self):
        expense = _create_expense(merchant="Gym", merchant_id=uuid4())

        self.assertEqual(with_merchant_details([expense], [Merchant(name="X")])[0].merchant, "Gym")

    def test_everything_else_and_the_order_are_kept(self):
        merchant = Merchant(name="Gym")
        a = _create_expense(merchant_id=merchant.id)
        b = _create_expense(merchant="Other")

        shown = with_merchant_details([a, b], [merchant])

        self.assertEqual([e.id for e in shown], [a.id, b.id])
        self.assertEqual(shown[0].amount, a.amount)

    def test_the_input_is_not_changed(self):
        merchant = Merchant(name="New name")
        expense = _create_expense(merchant="Old", merchant_id=merchant.id)

        with_merchant_details([expense], [merchant])

        self.assertEqual(expense.merchant, "Old")


if __name__ == "__main__":
    unittest.main()
