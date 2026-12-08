import unittest
from datetime import date
from decimal import Decimal
from uuid import UUID

from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import PayFrequency
from budget_planner.storage.csv_io import CsvDataError
from budget_planner.storage.job_csv import (
    add_job,
    delete_job,
    load_jobs,
    save_jobs,
    update_job,
)

from tests.storage.helpers import CsvTestCase

HEADER = (
    "id,name,hourly_rate,first_check_date,frequency,"
    "days_from_period_end_to_check,unpaid_meal_minutes,tax_percent\n"
)
ID_1 = "11111111-1111-4111-8111-111111111111"
ID_2 = "22222222-2222-4222-8222-222222222222"


def _row(id=ID_1, name="Cafe", rate="18.50", first="2026-10-23",
         frequency="biweekly", days="6", meal="30", tax="10"):
    return f"{id},{name},{rate},{first},{frequency},{days},{meal},{tax}\n"


def _job(**overrides) -> Job:
    fields = {
        "name": "Cafe",
        "hourly_rate": Money.from_str("18.50"),
        "first_check_date": date(2026, 10, 23),
    }
    fields.update(overrides)
    return Job(**fields)


class JobCsvTestCase(CsvTestCase):
    file_name = "jobs.csv"


class TestLoadJobs(JobCsvTestCase):
    def test_missing_file_means_no_jobs_yet(self):
        self.assertEqual(load_jobs(self.path), [])

    def test_loads_every_field(self):
        self.write(HEADER + _row())

        job = load_jobs(self.path)[0]

        self.assertEqual(job.id, UUID(ID_1))
        self.assertEqual(job.name, "Cafe")
        self.assertEqual(job.hourly_rate, Money.from_str("18.50"))
        self.assertEqual(job.first_check_date, date(2026, 10, 23))
        self.assertEqual(job.frequency, PayFrequency.BIWEEKLY)
        self.assertEqual(job.days_from_period_end_to_check, 6)
        self.assertEqual(job.unpaid_meal_minutes, 30)
        self.assertEqual(job.tax_percent, Decimal("10"))

    def test_blank_optional_columns_use_defaults(self):
        self.write(HEADER + _row(days="", meal="", tax=""))

        job = load_jobs(self.path)[0]

        self.assertEqual(job.days_from_period_end_to_check, 6)
        self.assertEqual(job.unpaid_meal_minutes, 0)
        self.assertEqual(job.tax_percent, Decimal("0"))

    def test_missing_column_is_named(self):
        self.write("id,name\n")
        with self.assertRaises(CsvDataError) as context:
            load_jobs(self.path)
        self.assertIn("hourly_rate", str(context.exception))

    def test_bad_rate_reports_the_line_number(self):
        self.write(HEADER + _row() + _row(id=ID_2, name="B", rate="abc"))
        with self.assertRaises(CsvDataError) as context:
            load_jobs(self.path)
        self.assertIn("line 3", str(context.exception))
        self.assertIn("hourly_rate", str(context.exception))

    def test_a_monthly_job_is_refused(self):
        self.write(HEADER + _row(frequency="monthly"))
        with self.assertRaises(CsvDataError):
            load_jobs(self.path)

    def test_duplicate_names_ignoring_case_are_refused(self):
        self.write(HEADER + _row() + _row(id=ID_2, name="CAFE"))
        with self.assertRaises(CsvDataError):
            load_jobs(self.path)

    def test_duplicate_ids_are_refused(self):
        self.write(HEADER + _row() + _row(name="Other"))
        with self.assertRaises(CsvDataError):
            load_jobs(self.path)


class TestEstimatedHoursColumn(JobCsvTestCase):
    def test_a_file_from_before_the_column_existed_still_loads_with_no_estimate(self):
        self.write(HEADER + _row())
        self.assertIsNone(load_jobs(self.path)[0].estimated_hours)

    def test_a_blank_cell_means_use_the_average(self):
        self.write(HEADER.rstrip("\n") + ",estimated_hours\n" + _row().rstrip("\n") + ",\n")
        self.assertIsNone(load_jobs(self.path)[0].estimated_hours)

    def test_hours_are_loaded(self):
        self.write(HEADER.rstrip("\n") + ",estimated_hours\n" + _row().rstrip("\n") + ",62.5\n")
        self.assertEqual(load_jobs(self.path)[0].estimated_hours, Decimal("62.5"))

    def test_bad_hours_report_the_line_and_column(self):
        self.write(HEADER.rstrip("\n") + ",estimated_hours\n" + _row().rstrip("\n") + ",lots\n")
        with self.assertRaises(CsvDataError) as context:
            load_jobs(self.path)
        self.assertIn("line 2", str(context.exception))
        self.assertIn("estimated_hours", str(context.exception))

    def test_hours_survive_a_save_and_the_old_file_gains_the_column(self):
        self.write(HEADER + _row())
        job = load_jobs(self.path)[0]
        job.estimated_hours = Decimal("60.0")
        update_job(self.path, job)

        self.assertTrue(self.read().splitlines()[0].endswith(",estimated_hours,end_date,annual_salary,twice_monthly"))
        self.assertTrue(self.read().splitlines()[1].endswith(",60,,,"))
        self.assertEqual(load_jobs(self.path)[0].estimated_hours, Decimal("60"))

    def test_no_estimate_is_saved_as_a_blank_cell(self):
        save_jobs(self.path, [_job()])
        self.assertTrue(self.read().splitlines()[1].endswith(","))


class TestSaveJobs(JobCsvTestCase):
    def test_a_saved_job_loads_back_the_same_with_every_field(self):
        job = _job(
            frequency=PayFrequency.WEEKLY,
            days_from_period_end_to_check=3,
            unpaid_meal_minutes=20,
            tax_percent=Decimal("12.5"),
        )
        save_jobs(self.path, [job])

        loaded = load_jobs(self.path)[0]

        self.assertEqual(loaded, job)
        self.assertEqual(loaded.hourly_rate, job.hourly_rate)
        self.assertEqual(loaded.frequency, PayFrequency.WEEKLY)
        self.assertEqual(loaded.days_from_period_end_to_check, 3)
        self.assertEqual(loaded.unpaid_meal_minutes, 20)
        self.assertEqual(loaded.tax_percent, Decimal("12.5"))


class TestChangeJobs(JobCsvTestCase):
    def test_add_creates_the_file_and_keeps_existing_jobs(self):
        add_job(self.path, _job())
        add_job(self.path, _job(name="Second"))
        self.assertEqual([j.name for j in load_jobs(self.path)], ["Cafe", "Second"])

    def test_add_refuses_a_name_already_used(self):
        add_job(self.path, _job())
        with self.assertRaises(ValueError):
            add_job(self.path, _job(name="cafe"))

    def test_update_replaces_by_id(self):
        job = _job()
        add_job(self.path, job)
        update_job(self.path, _job(id=job.id, hourly_rate=Money.from_str("20.00")))
        self.assertEqual(load_jobs(self.path)[0].hourly_rate, Money.from_str("20.00"))

    def test_update_may_change_only_the_capitals_of_its_own_name(self):
        job = _job()
        add_job(self.path, job)
        update_job(self.path, _job(id=job.id, name="CAFE"))
        self.assertEqual(load_jobs(self.path)[0].name, "CAFE")

    def test_update_of_an_unknown_job_is_refused(self):
        with self.assertRaises(ValueError):
            update_job(self.path, _job())

    def test_delete_removes_the_job(self):
        job = _job()
        add_job(self.path, job)
        delete_job(self.path, job.id)
        self.assertEqual(load_jobs(self.path), [])
