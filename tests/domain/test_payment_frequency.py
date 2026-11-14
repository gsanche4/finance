import time
import unittest
from datetime import date, timedelta

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.domain.schedule import (
    first_occurrence_on_or_after,
    occurrences_between,
)

from tests.helpers import _create_expense

DAILY = PaymentFrequency.DAILY
WEEKLY = PaymentFrequency.WEEKLY
MONTHLY = PaymentFrequency.MONTHLY
YEARLY = PaymentFrequency.YEARLY


class TestWholePeriodsBetween(unittest.TestCase):
    def test_zero_when_the_day_is_the_start_or_earlier(self):
        for frequency in PaymentFrequency:
            with self.subTest(frequency=frequency):
                start = date(2026, 6, 15)
                self.assertEqual(frequency.whole_periods_between(start, start), 0)
                self.assertEqual(
                    frequency.whole_periods_between(start, date(2020, 1, 1)), 0
                )

    def test_daily_counts_days(self):
        self.assertEqual(
            DAILY.whole_periods_between(date(2026, 10, 1), date(2026, 10, 11)), 10
        )

    def test_weekly_counts_whole_weeks_only(self):
        start = date(2026, 10, 1)

        self.assertEqual(WEEKLY.whole_periods_between(start, date(2026, 10, 21)), 2)
        self.assertEqual(WEEKLY.whole_periods_between(start, date(2026, 10, 22)), 3)

    def test_monthly_counts_whole_months_only(self):
        start = date(2026, 1, 15)

        self.assertEqual(MONTHLY.whole_periods_between(start, date(2026, 4, 14)), 2)
        self.assertEqual(MONTHLY.whole_periods_between(start, date(2026, 4, 15)), 3)

    def test_monthly_from_the_31st_counts_a_short_month_when_its_last_day_is_reached(self):
        start = date(2026, 1, 31)

        self.assertEqual(MONTHLY.whole_periods_between(start, date(2026, 2, 27)), 0)
        self.assertEqual(MONTHLY.whole_periods_between(start, date(2026, 2, 28)), 1)
        self.assertEqual(MONTHLY.whole_periods_between(start, date(2026, 3, 31)), 2)

    def test_yearly_counts_whole_years_only(self):
        start = date(2024, 3, 1)

        self.assertEqual(YEARLY.whole_periods_between(start, date(2026, 2, 28)), 1)
        self.assertEqual(YEARLY.whole_periods_between(start, date(2026, 3, 1)), 2)


REPEATING = [f for f in PaymentFrequency if f.repeats]

STARTS = [
    date(2024, 2, 29), date(2026, 1, 31), date(2026, 3, 31), date(2026, 5, 31),
    date(2025, 12, 31), date(2026, 1, 1), date(2026, 6, 15), date(2028, 2, 29),
]


def _brute_force_first_due(start: date, frequency: PaymentFrequency, day: date):
    """The slow, obviously correct way: count up from the start."""
    number = 0
    due = start
    while due < day:
        number += 1
        due = start + frequency.step * number
    return due


class TestJumpingAheadMatchesCountingUp(unittest.TestCase):
    """Jumping straight to a date must give the same answer as counting."""

    def test_never_counts_past_the_day(self):
        too_far = []
        for frequency in REPEATING:
            for start in STARTS:
                for offset in range(1, 900, 11):
                    day = start + timedelta(days=offset)
                    count = frequency.whole_periods_between(start, day)
                    if start + frequency.step * count > day:
                        too_far.append((frequency, start, day))

        self.assertEqual(too_far, [])

    def test_counts_every_whole_period_that_fits(self):
        too_few = []
        for frequency in REPEATING:
            for start in STARTS:
                for offset in range(1, 900, 11):
                    day = start + timedelta(days=offset)
                    count = frequency.whole_periods_between(start, day)
                    if start + frequency.step * (count + 1) <= day:
                        too_few.append((frequency, start, day))

        self.assertEqual(too_few, [])

    def test_first_occurrence_matches_counting_up_from_the_start(self):
        mismatches = []
        for frequency in REPEATING:
            for start in STARTS:
                expense = _create_expense(start_date=start, frequency=frequency)
                for offset in range(-5, 500, 23):
                    day = start + timedelta(days=offset)
                    jumped = first_occurrence_on_or_after(expense, day).due_date
                    counted = _brute_force_first_due(start, frequency, day)
                    if jumped != counted:
                        mismatches.append((frequency, start, day, jumped, counted))

        self.assertEqual(mismatches, [])


class TestLongHistoriesStayFast(unittest.TestCase):
    """Counting up from an old start date used to take ~25 s for this."""

    def test_daily_expense_started_long_ago_over_a_one_year_window(self):
        expense = _create_expense(start_date=date(1990, 1, 1), frequency=DAILY)

        started = time.perf_counter()
        occurrences = occurrences_between(
            expense, DateRange(date(2026, 1, 1), date(2027, 1, 1))
        )
        elapsed = time.perf_counter() - started

        self.assertEqual(len(occurrences), 365)
        self.assertLess(elapsed, 2.0)


class TestOnce(unittest.TestCase):
    def test_only_once_does_not_repeat(self):
        self.assertEqual(
            [f for f in PaymentFrequency if not f.repeats], [PaymentFrequency.ONCE]
        )

    def test_once_has_no_step(self):
        with self.assertRaises(ValueError):
            PaymentFrequency.ONCE.step

    def test_once_counts_no_periods_however_far_ahead(self):
        self.assertEqual(
            PaymentFrequency.ONCE.whole_periods_between(
                date(2026, 1, 1), date(2030, 1, 1)
            ),
            0,
        )

    def test_it_is_written_once_in_a_file(self):
        self.assertEqual(PaymentFrequency("once"), PaymentFrequency.ONCE)


if __name__ == "__main__":
    unittest.main()
