import unittest
from datetime import date
from uuid import UUID

from budget_planner.domain.card import Card
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.web.expenses import (
    blank_form_values,
    check_form,
    expenses_view,
    form_values_for,
)

from tests.helpers import _create_expense
from tests.web.helpers import GYM, TODAY, WebTestCase

GOOD_FORM = {
    "merchant": "Gym", "description": "Membership", "amount": "29.99",
    "category": "fitness", "card_id": "", "frequency": "monthly",
    "start_date": "2026-01-20", "end_date": "", "paid_through": "",
}


class TestExpensesView(WebTestCase):
    def setUp(self):
        super().setUp()
        self.expenses_loaded = self.load()

    def view(self, **kwargs):
        return expenses_view(self.expenses_loaded, [], TODAY, **kwargs)

    def merchants(self, view):
        return [[r.expense.merchant for r in g.rows] for g in view.groups]

    def test_ungrouped_it_is_one_list_soonest_next_due_first(self):
        view = self.view()

        self.assertEqual(self.merchants(view), [["NJCLASS", "Dentist", "Gym", "Phone Co"]])
        self.assertEqual(view.groups[0].title, "")

    def test_each_row_knows_its_next_due_date_and_whether_it_is_overdue(self):
        rows = {r.expense.merchant: r for r in self.view().groups[0].rows}

        self.assertEqual(rows["NJCLASS"].next_due, date(2026, 11, 7))
        self.assertTrue(rows["NJCLASS"].overdue)
        self.assertEqual(rows["Dentist"].next_due, date(2026, 11, 15))
        self.assertFalse(rows["Dentist"].overdue)

    def test_each_row_knows_whether_it_is_tracked(self):
        rows = {r.expense.merchant: r.tracked for r in self.view().groups[0].rows}

        self.assertEqual(rows, {"NJCLASS": True, "Dentist": False, "Gym": False, "Phone Co": False})

    def test_grouped_by_category_the_groups_are_alphabetical(self):
        view = self.view(grouping="category")

        self.assertEqual([g.title for g in view.groups], ["fitness", "health", "loan", "utility"])

    def test_grouped_by_card_expenses_without_a_card_have_their_own_group(self):
        card = Card(nickname="Travel card")
        expenses = [
            _create_expense(merchant="A", card_id=card.id),
            _create_expense(merchant="B"),
        ]

        view = expenses_view(expenses, [card], TODAY, grouping="card")

        self.assertEqual([g.title for g in view.groups], ["(no card)", "Travel card"])

    def test_only_untracked_leaves_out_tracked_bills(self):
        view = self.view(only_untracked=True)

        self.assertEqual(self.merchants(view), [["Dentist", "Gym", "Phone Co"]])

    def test_the_counts(self):
        view = self.view()

        self.assertEqual((view.untracked_count, view.total_count), (3, 4))

    def test_an_unknown_grouping_falls_back_to_none(self):
        self.assertEqual(self.view(grouping="nonsense").grouping, "none")

    def test_the_finished_view_lists_only_finished_expenses_with_no_next_due_date(self):
        ended = _create_expense(merchant="Old", start_date=date(2026, 1, 7), end_date=date(2026, 3, 7))

        view = expenses_view(self.expenses_loaded + [ended], [], TODAY, finished=True)

        self.assertEqual([r.expense.merchant for r in view.groups[0].rows], ["Old"])
        self.assertIsNone(view.groups[0].rows[0].next_due)

    def test_an_ended_expense_is_hidden_from_the_active_view(self):
        ended = _create_expense(merchant="Old", start_date=date(2026, 1, 7), end_date=date(2026, 3, 7))

        view = expenses_view(self.expenses_loaded + [ended], [], TODAY)

        self.assertNotIn("Old", [r.expense.merchant for r in view.groups[0].rows])
        self.assertEqual(view.finished_count, 1)

    def test_an_ended_expense_is_not_counted_as_untracked(self):
        ended = _create_expense(start_date=date(2026, 1, 7), end_date=date(2026, 3, 7))

        self.assertEqual(expenses_view([ended], [], TODAY).untracked_count, 0)

    def test_no_expenses_gives_no_groups(self):
        view = expenses_view([], [], TODAY)

        self.assertEqual(view.groups, [])
        self.assertEqual(view.total_count, 0)


class TestCheckForm(unittest.TestCase):
    def check(self, cards=None, expense_id=None, **changes):
        return check_form({**GOOD_FORM, **changes}, cards or [], expense_id)

    def test_a_good_form_becomes_an_expense(self):
        expense, errors, _ = self.check()

        self.assertEqual(errors, {})
        self.assertEqual(expense.merchant, "Gym")
        self.assertEqual(expense.amount, Money.from_str("29.99"))
        self.assertEqual(expense.start_date, date(2026, 1, 20))
        self.assertEqual(expense.frequency, PaymentFrequency.MONTHLY)
        self.assertIsNone(expense.end_date)

    def test_the_text_is_trimmed(self):
        expense, _, values = self.check(merchant="  Gym  ", amount=" 5.00 ")

        self.assertEqual(expense.merchant, "Gym")
        self.assertEqual(values["amount"], "5.00")

    def test_a_blank_description_means_none(self):
        expense, _, _ = self.check(description="")

        self.assertIsNone(expense.description)

    def test_every_mistake_is_reported_at_once_and_no_expense_is_made(self):
        expense, errors, _ = self.check(amount="abc", merchant="", start_date="")

        self.assertIsNone(expense)
        self.assertEqual(set(errors), {"amount", "merchant", "start_date"})

    def test_what_was_typed_comes_back_for_the_form_to_show_again(self):
        _, _, values = self.check(amount="abc", merchant="Typed")

        self.assertEqual(values["amount"], "abc")
        self.assertEqual(values["merchant"], "Typed")

    def test_an_end_date_before_the_start_date_is_reported_on_the_end_date(self):
        expense, errors, _ = self.check(start_date="2026-10-06", end_date="2026-10-01")

        self.assertIsNone(expense)
        self.assertIn("end_date", errors)
        self.assertIn("cannot be before", errors["end_date"])

    def test_a_card_that_does_not_exist_is_refused(self):
        _, errors, _ = self.check(card_id="11111111-1111-4111-8111-111111111111")

        self.assertEqual(errors["card_id"], "that card does not exist")

    def test_a_card_that_exists_is_accepted(self):
        card = Card(nickname="Travel card")

        expense, errors, _ = self.check(cards=[card], card_id=str(card.id))

        self.assertEqual(errors, {})
        self.assertEqual(expense.card_id, card.id)

    def test_editing_keeps_the_same_id(self):
        existing = UUID(GYM)

        expense, _, _ = self.check(expense_id=existing)

        self.assertEqual(expense.id, existing)

    def test_a_new_expense_gets_a_fresh_id(self):
        first, _, _ = self.check()
        second, _, _ = self.check()

        self.assertNotEqual(first.id, second.id)

    def test_fields_that_are_not_in_the_form_count_as_blank(self):
        expense, errors, _ = check_form({"merchant": "Gym"}, [])

        self.assertIsNone(expense)
        self.assertIn("amount", errors)

    def test_a_paid_through_date_is_kept(self):
        expense, _, _ = self.check(paid_through="2026-10-20")

        self.assertEqual(expense.paid_through, date(2026, 10, 20))


class TestFormValues(unittest.TestCase):
    def test_a_blank_form_defaults_to_monthly(self):
        values = blank_form_values()

        self.assertEqual(values["frequency"], "monthly")
        self.assertEqual(values["merchant"], "")

    def test_an_existing_expense_fills_the_form(self):
        expense = _create_expense(
            merchant="Gym", amount=Money.from_str("29.99"),
            start_date=date(2026, 1, 20), paid_through=date(2026, 10, 20),
        )

        values = form_values_for(expense)

        self.assertEqual(values["merchant"], "Gym")
        self.assertEqual(values["amount"], "29.99")
        self.assertEqual(values["start_date"], "2026-01-20")
        self.assertEqual(values["paid_through"], "2026-10-20")
        self.assertEqual(values["end_date"], "")

    def test_filling_the_form_and_checking_it_gives_back_the_same_expense(self):
        expense = _create_expense(paid_through=date(2026, 10, 20))

        again, errors, _ = check_form(form_values_for(expense), [], expense.id)

        self.assertEqual(errors, {})
        self.assertEqual(again.merchant, expense.merchant)
        self.assertEqual(again.amount, expense.amount)
        self.assertEqual(again.paid_through, expense.paid_through)


if __name__ == "__main__":
    unittest.main()
