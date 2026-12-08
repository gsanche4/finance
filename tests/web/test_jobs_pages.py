import unittest
from datetime import date
from decimal import Decimal

from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import PayFrequency
from budget_planner.storage.job_csv import add_job, load_jobs
from budget_planner.storage.shift_csv import add_shift, load_shifts
from budget_planner.domain.shift import Shift
from budget_planner.web.jobs import JobRow, check_form, edit_cell, job_rows

from datetime import time

from tests.web.helpers import WebTestCase, table_rows, visible_text

VALID = {
    "name": "Cafe", "hourly_rate": "18.50", "frequency": "biweekly",
    "first_check_date": "2026-10-23", "period_start": "2026-10-04", "period_end": "2026-10-17",
    "unpaid_meal_minutes": "30", "tax_percent": "10",
}


def _job(**overrides) -> Job:
    fields = {
        "name": "Cafe", "hourly_rate": Money.from_str("18.50"),
        "first_check_date": date(2026, 10, 23), "tax_percent": Decimal("10"),
    }
    fields.update(overrides)
    return Job(**fields)


class TestCheckForm(unittest.TestCase):
    def check(self, **overrides):
        return check_form({**VALID, **overrides}, [])

    def test_a_good_form_makes_a_job(self):
        job, errors, _ = self.check()

        self.assertEqual(errors, {})
        self.assertEqual(job.name, "Cafe")
        self.assertEqual(job.hourly_rate, Money.from_str("18.50"))
        self.assertEqual(job.first_check_date, date(2026, 10, 23))
        self.assertEqual(job.unpaid_meal_minutes, 30)
        self.assertEqual(job.tax_percent, Decimal("10"))

    def test_blank_optional_fields_use_the_defaults(self):
        job, _, _ = self.check(
            frequency="", unpaid_meal_minutes="", tax_percent=""
        )

        self.assertEqual(job.frequency, PayFrequency.BIWEEKLY)
        self.assertEqual(job.days_from_period_end_to_check, 6)
        self.assertEqual(job.unpaid_meal_minutes, 0)
        self.assertEqual(job.tax_percent, Decimal("0"))

    def test_a_percent_sign_on_the_tax_is_accepted(self):
        job, _, _ = self.check(tax_percent="12.5 %")
        self.assertEqual(job.tax_percent, Decimal("12.5"))

    def test_each_bad_field_is_reported_at_once(self):
        job, errors, _ = self.check(
            name="", hourly_rate="abc", first_check_date="", tax_percent="100",
            period_end="2026-10-20", unpaid_meal_minutes="x",
        )

        self.assertIsNone(job)
        self.assertEqual(
            set(errors),
            {"name", "hourly_rate", "first_check_date", "tax_percent",
             "period_end", "unpaid_meal_minutes"},
        )

    def test_a_rate_of_zero_is_refused(self):
        _, errors, _ = self.check(hourly_rate="0")
        self.assertIn("hourly_rate", errors)

    def test_a_weekly_job_cannot_end_its_period_more_than_six_days_before_the_check(self):
        _, errors, _ = self.check(frequency="weekly", period_start="2026-10-10", period_end="2026-10-16")
        self.assertEqual(set(errors), {"first_check_date"})

    def test_monthly_is_not_a_choice(self):
        _, errors, _ = self.check(frequency="monthly")
        self.assertEqual(set(errors), {"frequency"})

    def test_a_name_already_used_is_refused_ignoring_case(self):
        _, errors, _ = check_form({**VALID, "name": "CAFE"}, [_job()])
        self.assertIn("name", errors)

    def test_a_job_may_keep_its_own_name(self):
        job = _job()
        updated, errors, _ = check_form({**VALID, "name": "cafe"}, [job], job.id)
        self.assertEqual(errors, {})
        self.assertEqual(updated.id, job.id)


class TestEstimatedHours(unittest.TestCase):
    def test_a_good_number_is_accepted(self):
        job, errors, _ = check_form({**VALID, "estimated_hours": "62.5"}, [])
        self.assertEqual((errors, job.estimated_hours), ({}, Decimal("62.5")))

    def test_blank_means_use_the_average(self):
        job, _, _ = check_form({**VALID, "estimated_hours": ""}, [])
        self.assertIsNone(job.estimated_hours)

    def test_a_non_number_zero_or_too_many_hours_are_refused_on_that_field(self):
        for bad in ("lots", "0", "-4", "400"):
            with self.subTest(hours=bad):
                job, errors, _ = check_form({**VALID, "estimated_hours": bad}, [])
                self.assertIsNone(job)
                self.assertEqual(set(errors), {"estimated_hours"})

    def test_a_weekly_job_cannot_exceed_a_week(self):
        weekly = {"frequency": "weekly", "period_start": "2026-10-11", "period_end": "2026-10-17"}
        _, errors, _ = check_form({**VALID, **weekly, "estimated_hours": "200"}, [])
        self.assertEqual(set(errors), {"estimated_hours"})

    def test_editing_the_cell_sets_it_and_clearing_it_goes_back_to_the_average(self):
        job = _job()
        updated, _ = edit_cell(job, [job], "estimated_hours", "60")
        self.assertEqual(updated.estimated_hours, Decimal("60"))
        cleared, _ = edit_cell(updated, [updated], "estimated_hours", "")
        self.assertIsNone(cleared.estimated_hours)

    def test_the_row_says_average_or_the_hours(self):
        self.assertEqual(JobRow(_job()).estimated_hours_text, "Average")
        self.assertEqual(JobRow(_job(estimated_hours=Decimal("62.50"))).estimated_hours_text, "62.5 h")


class TestEditCell(unittest.TestCase):
    def setUp(self):
        self.job = _job()

    def edit(self, field, value):
        return edit_cell(self.job, [self.job], field, value)

    def test_changing_the_rate_keeps_everything_else(self):
        updated, problem = self.edit("hourly_rate", "20.00")

        self.assertEqual(problem, "")
        self.assertEqual(updated.hourly_rate, Money.from_str("20.00"))
        self.assertEqual(updated.tax_percent, Decimal("10"))
        self.assertEqual(updated.id, self.job.id)

    def test_changing_the_tax_changes_what_you_keep(self):
        updated, _ = self.edit("tax_percent", "15")
        self.assertEqual(updated.take_home_percent, Decimal("85"))

    def test_take_home_is_not_a_second_column(self):
        self.assertIsNone(self.edit("take_home_percent", "80")[0])

    def test_clearing_the_tax_means_no_tax(self):
        updated, _ = self.edit("tax_percent", "")
        self.assertEqual(updated.tax_percent, Decimal("0"))

    def test_a_refused_value_says_what_is_wrong_with_that_field(self):
        updated, problem = self.edit("hourly_rate", "-3")
        self.assertIsNone(updated)
        self.assertIn("more than zero", problem)

    def test_the_pay_calendar_is_changed_on_the_edit_page_not_in_a_cell(self):
        self.assertIsNone(self.edit("frequency", "weekly")[0])

    def test_an_unknown_column_is_refused(self):
        self.assertIsNone(self.edit("id", "x")[0])


class TestJobRow(unittest.TestCase):
    def test_the_schedule_names_the_weekday_periods_end_on(self):
        self.assertEqual(JobRow(_job()).schedule_text, "Periods end Sat, 6 days before payday")

    def test_percents_have_no_trailing_zeros(self):
        self.assertEqual(JobRow(_job(tax_percent=Decimal("12.50"))).tax_text, "12.5")

    def test_rows_are_ordered_by_name_ignoring_case(self):
        rows = job_rows([_job(name="b"), _job(name="A"), _job(name="C")])
        self.assertEqual([r.job.name for r in rows], ["A", "b", "C"])


class JobsWebTestCase(WebTestCase):
    def setUp(self):
        super().setUp()
        self.jobs_path = self.directory / "jobs.csv"
        self.shifts_path = self.directory / "shifts.csv"


class TestJobsPage(JobsWebTestCase):
    def test_no_jobs_says_how_to_add_one(self):
        response, html = self.get_page("/jobs")

        self.assertEqual(response.status_code, 200)
        self.assertIn("No jobs yet. Use Add job.", visible_text(html))

    def test_the_page_lists_each_job_with_its_pay_settings(self):
        add_job(self.jobs_path, _job())

        _, html = self.get_page("/jobs")
        cells = table_rows(html, "jobs-table")[1]["cells"]

        self.assertEqual(
            cells[:8],
            ["Cafe", "$18.50 / hr", "Every 2 weeks", "Periods end Sat, 6 days before payday", "11/20/26",
             "Ongoing", "10%", "Average"],
        )

    def test_the_heading_is_manage_with_the_jobs_tab_open(self):
        _, html = self.get_page("/jobs")
        self.assertIn("<h1>Manage</h1>", html)


class TestAddJob(JobsWebTestCase):
    def test_the_form_opens_for_a_new_job(self):
        response, html = self.get_page("/jobs/new")

        self.assertEqual(response.status_code, 200)
        self.assertIn('id="job-form"', html)

    def test_a_good_form_is_saved_and_returns_to_the_list(self):
        response, _ = self.post("/jobs/new", VALID)

        self.assertEqual(response.status_code, 302)
        self.assertEqual([j.name for j in load_jobs(self.jobs_path)], ["Cafe"])
        self.assertIn("Added job Cafe.", visible_text(self.follow(response)))

    def test_a_bad_form_answers_400_with_the_problem_and_saves_nothing(self):
        response, html = self.post("/jobs/new", {**VALID, "hourly_rate": "0"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("more than zero", visible_text(html))
        self.assertEqual(load_jobs(self.jobs_path), [])

    def test_a_request_without_the_token_is_refused(self):
        response = self.client.post("/jobs/new", data=VALID)
        self.assertEqual(response.status_code, 403)


class TestEditJobCell(JobsWebTestCase):
    def setUp(self):
        super().setUp()
        self.job = _job()
        add_job(self.jobs_path, self.job)

    def test_saving_a_cell_changes_the_file_and_answers_with_the_row(self):
        response, html = self.post(
            f"/jobs/{self.job.id}/cell", {"field": "tax_percent", "value": "15"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(load_jobs(self.jobs_path)[0].tax_percent, Decimal("15"))
        self.assertIn("15%", html)

    def test_a_refused_value_answers_400_and_changes_nothing(self):
        response, body = self.post(
            f"/jobs/{self.job.id}/cell", {"field": "tax_percent", "value": "150"}
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(load_jobs(self.jobs_path)[0].tax_percent, Decimal("10"))

    def test_an_unknown_job_is_not_found(self):
        response, _ = self.post(
            "/jobs/99999999-9999-4999-8999-999999999999/cell",
            {"field": "name", "value": "x"},
        )
        self.assertEqual(response.status_code, 404)


class TestDeleteJob(JobsWebTestCase):
    def setUp(self):
        super().setUp()
        self.job, self.other = _job(), _job(name="Other")
        add_job(self.jobs_path, self.job)
        add_job(self.jobs_path, self.other)
        self.mine = Shift(job_id=self.job.id, day=date(2026, 11, 9), start=time(9), end=time(17))
        self.theirs = Shift(job_id=self.other.id, day=date(2026, 11, 9), start=time(9), end=time(17))
        add_shift(self.shifts_path, self.mine)
        add_shift(self.shifts_path, self.theirs)

    def test_the_confirm_page_says_how_many_shifts_go_with_the_job(self):
        _, html = self.get_page(f"/jobs/{self.job.id}/delete")
        self.assertIn("1 shift for this job will be deleted", visible_text(html))

    def test_confirming_removes_the_job_and_only_its_shifts(self):
        response, _ = self.post(f"/jobs/{self.job.id}/delete")

        self.assertEqual(response.status_code, 302)
        self.assertEqual([j.name for j in load_jobs(self.jobs_path)], ["Other"])
        self.assertEqual([s.id for s in load_shifts(self.shifts_path)], [self.theirs.id])

    def test_opening_the_confirm_page_deletes_nothing(self):
        self.get_page(f"/jobs/{self.job.id}/delete")
        self.assertEqual(len(load_jobs(self.jobs_path)), 2)

    def test_deleting_works_when_the_job_has_no_shifts(self):
        response, _ = self.post(f"/jobs/{self.other.id}/delete")
        self.assertEqual(response.status_code, 302)
        self.assertEqual([j.name for j in load_jobs(self.jobs_path)], ["Cafe"])
