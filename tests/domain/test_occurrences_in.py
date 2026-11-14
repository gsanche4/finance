import unittest
from datetime import date

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.occurrences_in import occurrences_in
from budget_planner.domain.payment_frequency import PaymentFrequency

from tests.helpers import _create_expense


def _dates(occurrences):
    return [occurrence.due_date for occurrence in occurrences]


class TestOccurrencesIn(unittest.TestCase):
    def test_no_expenses_returns_an_empty_list(self):
        self.assertEqual(occurrences_in([], DateRange.month(2026, 11)), [])

    def test_empty_range_returns_an_empty_list(self):
        expense = _create_expense(start_date=date(2026, 1, 5))

        empty = DateRange(date(2026, 11, 5), date(2026, 11, 5))

        self.assertEqual(occurrences_in([expense], empty), [])

    def test_range_start_is_included_and_range_end_is_not(self):
        expense = _create_expense(start_date=date(2026, 1, 15))

        occurrences = occurrences_in(
            [expense], DateRange(date(2026, 2, 15), date(2026, 3, 15))
        )

        self.assertEqual(_dates(occurrences), [date(2026, 2, 15)])

    def test_a_weekly_expense_counts_every_week_in_the_month(self):
        expense = _create_expense(
            start_date=date(2026, 10, 1), frequency=PaymentFrequency.WEEKLY
        )

        occurrences = occurrences_in([expense], DateRange.month(2026, 10))

        self.assertEqual(
            _dates(occurrences), [date(2026, 10, d) for d in (1, 8, 15, 22, 29)]
        )

    def test_results_from_several_expenses_are_sorted_by_date(self):
        late = _create_expense(merchant="Late", start_date=date(2026, 1, 25))
        early = _create_expense(merchant="Early", start_date=date(2026, 1, 5))

        occurrences = occurrences_in([late, early], DateRange.month(2026, 11))

        self.assertEqual(
            [o.expense.merchant for o in occurrences], ["Early", "Late"]
        )

    def test_same_day_occurrences_keep_the_order_of_the_expenses(self):
        first = _create_expense(merchant="First", start_date=date(2026, 1, 5))
        second = _create_expense(merchant="Second", start_date=date(2026, 1, 5))

        occurrences = occurrences_in([first, second], DateRange.month(2026, 11))

        self.assertEqual(
            [o.expense.merchant for o in occurrences], ["First", "Second"]
        )

    def test_an_expense_that_ended_before_the_range_is_left_out(self):
        ended = _create_expense(
            start_date=date(2026, 1, 5), end_date=date(2026, 3, 5)
        )

        self.assertEqual(occurrences_in([ended], DateRange.month(2026, 11)), [])

    def test_an_expense_ending_inside_the_range_stops_there_inclusive(self):
        expense = _create_expense(
            start_date=date(2026, 1, 15), end_date=date(2026, 3, 15)
        )

        occurrences = occurrences_in(
            [expense], DateRange(date(2026, 1, 1), date(2026, 12, 1))
        )

        self.assertEqual(
            _dates(occurrences),
            [date(2026, 1, 15), date(2026, 2, 15), date(2026, 3, 15)],
        )

    def test_an_expense_that_starts_after_the_range_is_left_out(self):
        future = _create_expense(start_date=date(2027, 1, 5))

        self.assertEqual(occurrences_in([future], DateRange.month(2026, 11)), [])

    def test_a_bill_on_the_31st_lands_on_the_last_day_of_a_short_month(self):
        expense = _create_expense(start_date=date(2026, 1, 31))

        occurrences = occurrences_in([expense], DateRange.month(2026, 2))

        self.assertEqual(_dates(occurrences), [date(2026, 2, 28)])

    def test_each_occurrence_holds_its_expense(self):
        expense = _create_expense(start_date=date(2026, 1, 5))

        occurrence = occurrences_in([expense], DateRange.month(2026, 11))[0]

        self.assertIs(occurrence.expense, expense)


if __name__ == "__main__":
    unittest.main()
