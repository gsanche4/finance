import unittest
from datetime import date, time
from uuid import UUID

from budget_planner.domain.shift import Shift
from budget_planner.storage.csv_io import CsvDataError
from budget_planner.storage.shift_csv import (
    add_shift,
    delete_shift,
    load_shifts,
    save_shifts,
    update_shift,
)

from tests.storage.helpers import CsvTestCase

HEADER = (
    "id,job_id,day,start,end,meal_minutes,"
    "actual_start,actual_end,actual_meal_minutes\n"
)
ID_1 = "11111111-1111-4111-8111-111111111111"
ID_2 = "22222222-2222-4222-8222-222222222222"
JOB = "33333333-3333-4333-8333-333333333333"


def _row(id=ID_1, day="2026-11-09", start="09:00", end="17:00", meal="30",
         actual_start="", actual_end="", actual_meal=""):
    return (
        f"{id},{JOB},{day},{start},{end},{meal},"
        f"{actual_start},{actual_end},{actual_meal}\n"
    )


def _shift(**overrides) -> Shift:
    fields = {
        "job_id": UUID(JOB),
        "day": date(2026, 11, 9),
        "start": time(9, 0),
        "end": time(17, 0),
        "meal_minutes": 30,
    }
    fields.update(overrides)
    return Shift(**fields)


class ShiftCsvTestCase(CsvTestCase):
    file_name = "shifts.csv"


class TestLoadShifts(ShiftCsvTestCase):
    def test_missing_file_means_no_shifts_yet(self):
        self.assertEqual(load_shifts(self.path), [])

    def test_loads_a_scheduled_shift(self):
        self.write(HEADER + _row())

        shift = load_shifts(self.path)[0]

        self.assertEqual(shift.id, UUID(ID_1))
        self.assertEqual(shift.job_id, UUID(JOB))
        self.assertEqual(shift.day, date(2026, 11, 9))
        self.assertEqual((shift.start, shift.end), (time(9, 0), time(17, 0)))
        self.assertEqual(shift.meal_minutes, 30)
        self.assertFalse(shift.has_actuals)

    def test_loads_actual_times_and_meal(self):
        self.write(HEADER + _row(actual_start="09:15", actual_end="16:00", actual_meal="0"))

        shift = load_shifts(self.path)[0]

        self.assertEqual(shift.actual_start, time(9, 15))
        self.assertEqual(shift.actual_end, time(16, 0))
        self.assertEqual(shift.actual_meal_minutes, 0)

    def test_a_blank_actual_meal_means_as_scheduled(self):
        self.write(HEADER + _row())
        self.assertIsNone(load_shifts(self.path)[0].actual_meal_minutes)

    def test_bad_time_reports_the_line_and_column(self):
        self.write(HEADER + _row() + _row(id=ID_2, start="9am"))
        with self.assertRaises(CsvDataError) as context:
            load_shifts(self.path)
        self.assertIn("line 3", str(context.exception))
        self.assertIn("start", str(context.exception))

    def test_missing_column_is_named(self):
        self.write("id,job_id,day\n")
        with self.assertRaises(CsvDataError) as context:
            load_shifts(self.path)
        self.assertIn("start", str(context.exception))

    def test_duplicate_ids_are_refused(self):
        self.write(HEADER + _row() + _row())
        with self.assertRaises(CsvDataError):
            load_shifts(self.path)


class TestSaveShifts(ShiftCsvTestCase):
    def test_every_field_survives_a_round_trip(self):
        shift = _shift(
            start=time(22, 0), end=time(6, 0),
            actual_start=time(22, 10), actual_end=time(5, 45),
            actual_meal_minutes=0,
        )
        save_shifts(self.path, [shift])

        loaded = load_shifts(self.path)[0]

        self.assertEqual(loaded, shift)
        self.assertEqual(loaded.day, shift.day)
        self.assertEqual((loaded.start, loaded.end), (time(22, 0), time(6, 0)))
        self.assertEqual((loaded.actual_start, loaded.actual_end), (time(22, 10), time(5, 45)))
        self.assertEqual(loaded.actual_meal_minutes, 0)
        self.assertEqual(loaded.meal_minutes, 30)

    def test_blank_actuals_stay_blank_in_the_file(self):
        save_shifts(self.path, [_shift()])
        self.assertTrue(self.read().splitlines()[1].endswith(",30,,,"))


class TestChangeShifts(ShiftCsvTestCase):
    def test_add_update_delete(self):
        shift = _shift()
        add_shift(self.path, shift)
        update_shift(self.path, _shift(id=shift.id, actual_end=time(15, 0)))
        self.assertEqual(load_shifts(self.path)[0].actual_end, time(15, 0))

        delete_shift(self.path, shift.id)
        self.assertEqual(load_shifts(self.path), [])

    def test_update_of_an_unknown_shift_is_refused(self):
        with self.assertRaises(ValueError):
            update_shift(self.path, _shift())

    def test_add_refuses_a_duplicate_id(self):
        shift = _shift()
        add_shift(self.path, shift)
        with self.assertRaises(ValueError):
            add_shift(self.path, shift)
