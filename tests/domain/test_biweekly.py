import unittest
from datetime import date

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.domain.schedule import (
    first_occurrence_on_or_after,
    last_occurrence_on_or_before,
    occurrences_between,
)
from budget_planner.storage.expense_csv import parse_expense_row

from tests.helpers import _create_expense

BIWEEKLY = PaymentFrequency.BIWEEKLY


def biweekly(**overrides):
    return _create_expense(start_date=date(2026, 10, 2), frequency=BIWEEKLY, **overrides)


class TestBiweeklyFrequency(unittest.TestCase):
    def test_it_repeats_every_fourteen_days(self):
        self.assertTrue(BIWEEKLY.repeats)
        self.assertEqual(date(2026, 10, 2) + BIWEEKLY.step, date(2026, 10, 16))

    def test_whole_periods_counts_fourteen_day_blocks(self):
        start = date(2026, 10, 2)

        self.assertEqual(BIWEEKLY.whole_periods_between(start, date(2026, 10, 15)), 0)
        self.assertEqual(BIWEEKLY.whole_periods_between(start, date(2026, 10, 16)), 1)
        self.assertEqual(BIWEEKLY.whole_periods_between(start, date(2026, 10, 29)), 1)
        self.assertEqual(BIWEEKLY.whole_periods_between(start, date(2026, 10, 30)), 2)

    def test_its_value_is_biweekly_so_csv_files_can_say_it(self):
        self.assertIs(PaymentFrequency("biweekly"), BIWEEKLY)


class TestBiweeklySchedule(unittest.TestCase):
    def test_due_dates_are_two_weeks_apart(self):
        dates = [o.due_date for o in occurrences_between(biweekly(), DateRange(date(2026, 10, 1), date(2026, 11, 20)))]

        self.assertEqual(
            dates,
            [date(2026, 10, 2), date(2026, 10, 16), date(2026, 10, 30), date(2026, 11, 13)],
        )

    def test_the_first_occurrence_on_or_after_a_day_between_two_bills(self):
        occurrence = first_occurrence_on_or_after(biweekly(), date(2026, 10, 17))

        self.assertEqual(occurrence.due_date, date(2026, 10, 30))

    def test_the_last_occurrence_on_or_before_a_day(self):
        occurrence = last_occurrence_on_or_before(biweekly(), date(2026, 11, 12))

        self.assertEqual(occurrence.due_date, date(2026, 10, 30))

    def test_it_stops_at_its_end_date_inclusive(self):
        expense = biweekly(end_date=date(2026, 10, 30))

        dates = [o.due_date for o in occurrences_between(expense, DateRange(date(2026, 10, 1), date(2027, 1, 1)))]

        self.assertEqual(dates[-1], date(2026, 10, 30))

    def test_it_never_drifts_across_a_long_history(self):
        expense = _create_expense(start_date=date(2020, 1, 3), frequency=BIWEEKLY)

        occurrence = first_occurrence_on_or_after(expense, date(2026, 11, 13))

        self.assertEqual((occurrence.due_date - date(2020, 1, 3)).days % 14, 0)
        self.assertLess((occurrence.due_date - date(2026, 11, 13)).days, 14)


class TestBiweeklyInFiles(unittest.TestCase):
    def test_a_csv_row_can_say_biweekly(self):
        row = {
            "id": "11111111-1111-4111-8111-111111111111", "start_date": "2026-10-02",
            "end_date": "", "frequency": "biweekly", "category": "pay", "merchant": "Gym",
            "description": "", "amount": "10.00",
        }

        self.assertIs(parse_expense_row(row).frequency, BIWEEKLY)
