import unittest
from datetime import date, datetime, time
from uuid import uuid4

from budget_planner.domain.shift import Shift, minutes_between


def _shift(**overrides) -> Shift:
    fields = {
        "job_id": uuid4(),
        "day": date(2026, 11, 9),
        "start": time(9, 0),
        "end": time(17, 0),
        "meal_minutes": 30,
    }
    fields.update(overrides)
    return Shift(**fields)


class TestMinutesBetween(unittest.TestCase):
    def test_same_day(self):
        self.assertEqual(minutes_between(time(9, 0), time(17, 30)), 510)

    def test_end_before_start_is_the_next_day(self):
        self.assertEqual(minutes_between(time(22, 0), time(6, 0)), 480)


class TestScheduledShift(unittest.TestCase):
    def test_paid_minutes_leave_out_the_unpaid_meal(self):
        self.assertEqual(_shift().paid_minutes, 450)

    def test_an_overnight_shift_counts_the_minutes_across_midnight(self):
        shift = _shift(start=time(22, 0), end=time(6, 0), meal_minutes=0)
        self.assertEqual(shift.paid_minutes, 480)
        self.assertEqual(shift.ends_at, datetime(2026, 11, 10, 6, 0))

    def test_a_paid_meal_does_not_reduce_hours(self):
        self.assertEqual(_shift(meal_minutes=0).paid_minutes, 480)

    def test_without_actuals_nothing_is_flagged(self):
        self.assertFalse(_shift().has_actuals)


class TestWhatActuallyHappened(unittest.TestCase):
    def test_being_late_shortens_the_paid_time(self):
        shift = _shift(actual_start=time(9, 15))
        self.assertEqual(shift.paid_minutes, 435)
        self.assertTrue(shift.has_actuals)

    def test_leaving_early_shortens_the_paid_time(self):
        self.assertEqual(_shift(actual_end=time(15, 0)).paid_minutes, 330)

    def test_leaving_late_lengthens_the_paid_time(self):
        self.assertEqual(_shift(actual_end=time(17, 30)).paid_minutes, 480)

    def test_a_skipped_meal_adds_the_meal_minutes_back(self):
        self.assertEqual(_shift(actual_meal_minutes=0).paid_minutes, 480)

    def test_a_longer_meal_takes_minutes_off(self):
        self.assertEqual(_shift(actual_meal_minutes=60).paid_minutes, 420)

    def test_the_scheduled_figure_is_kept_for_comparison(self):
        shift = _shift(actual_end=time(15, 0))
        self.assertEqual(shift.scheduled_paid_minutes, 450)

    def test_a_late_start_and_early_end_combine(self):
        shift = _shift(actual_start=time(10, 0), actual_end=time(16, 0))
        self.assertEqual(shift.paid_minutes, 330)


class TestShiftValidation(unittest.TestCase):
    def test_start_and_end_cannot_be_the_same(self):
        with self.assertRaises(ValueError):
            _shift(end=time(9, 0))

    def test_actual_start_and_end_cannot_be_the_same(self):
        with self.assertRaises(ValueError):
            _shift(actual_start=time(17, 0))

    def test_negative_meal_minutes_are_rejected(self):
        with self.assertRaises(ValueError):
            _shift(meal_minutes=-1)

    def test_a_meal_as_long_as_the_shift_is_rejected(self):
        with self.assertRaises(ValueError):
            _shift(start=time(9, 0), end=time(9, 30), meal_minutes=30)

    def test_an_actual_meal_longer_than_the_actual_shift_is_rejected(self):
        with self.assertRaises(ValueError):
            _shift(actual_start=time(16, 0), actual_meal_minutes=60)

    def test_seconds_are_dropped(self):
        self.assertEqual(_shift(start=time(9, 0, 30)).start, time(9, 0))

    def test_same_id_means_same_shift_even_when_edited(self):
        shift = _shift()
        self.assertEqual(shift, _shift(id=shift.id, end=time(12, 0)))
