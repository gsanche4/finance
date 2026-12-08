from datetime import date

from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import DEFAULT_PAY_DAYS, PayDay, PayFrequency
from budget_planner.storage.job_csv import load_jobs
from tests.web.helpers import WebTestCase, form_values, table_rows, visible_text

# Today is 2026-11-13.
SALARY = {
    "name": "Office", "pay_type": "salary", "annual_salary": "$48,000", "hourly_rate": "",
    "frequency": "semimonthly", "first_check_date": "2026-11-13",
    "pay_day_1": "15", "through_day_1": "15", "pay_day_2": "31", "through_day_2": "31",
    "period_start": "", "period_end": "", "tax_percent": "25",
}


class SalaryCase(WebTestCase):
    def setUp(self):
        super().setUp()
        self.jobs_path = self.directory / "jobs.csv"

    def add(self, **overrides):
        return self.post("/jobs/new", {**SALARY, **overrides})

    def job(self):
        return load_jobs(self.jobs_path)[0]


class TestAddingASalariedJob(SalaryCase):
    def test_a_salary_paid_twice_a_month_is_saved_and_loads_again(self):
        response, _ = self.add()

        self.assertEqual(response.status_code, 302)
        job = self.job()
        self.assertEqual(job.annual_salary, Money.from_str("48000"))
        self.assertIsNone(job.hourly_rate)
        self.assertEqual(job.frequency, PayFrequency.SEMIMONTHLY)
        self.assertEqual(job.pay_days, DEFAULT_PAY_DAYS)

    def test_your_own_two_paydays_are_kept(self):
        self.add(pay_day_1="1", through_day_1="15", pay_day_2="15", through_day_2="31")

        self.assertEqual(self.job().pay_days, (PayDay(1, 15), PayDay(15, 31)))

    def test_a_schedule_that_cannot_work_is_explained_and_not_saved(self):
        response, html = self.add(pay_day_2="16")

        self.assertEqual(response.status_code, 400)
        self.assertIn("a week apart", visible_text(html))
        self.assertEqual(load_jobs(self.jobs_path), [])

    def test_a_missing_salary_is_reported_on_that_box(self):
        response, html = self.add(annual_salary="")

        self.assertEqual(response.status_code, 400)
        self.assertIn("note-annual_salary", html)
        self.assertIn("Please fix 1 problem", visible_text(html))

    def test_a_two_week_period_of_the_wrong_length_says_when_it_should_end(self):
        _, html = self.add(frequency="biweekly", period_start="2026-10-25", period_end="2026-11-01")

        self.assertIn("ends 11/07/26", visible_text(html))


class TestSalaryOnThePages(SalaryCase):
    def setUp(self):
        super().setUp()
        self.add()

    def test_paydays_that_cover_other_days_say_when_their_periods_end(self):
        self.post(f"/jobs/{self.job().id}/edit", {**SALARY, "through_day_1": "10", "through_day_2": "25"})

        _, html = self.get_page("/jobs")

        self.assertIn("periods end the 10th and 25th", table_rows(html, "jobs-table")[1]["cells"][3])

    def test_the_jobs_table_shows_the_salary_and_schedule(self):
        _, html = self.get_page("/jobs")
        cells = table_rows(html, "jobs-table")[1]["cells"]

        self.assertEqual(cells[1], "$48,000.00 / yr")
        self.assertEqual(cells[2], "Twice a month")
        self.assertEqual(cells[3], "Paid on the 15th and last day")
        self.assertEqual(cells[4], "11/13/26")      # 11/15 is a Sunday

    def test_the_edit_page_opens_with_the_job_filled_in(self):
        _, html = self.get_page(f"/jobs/{self.job().id}/edit")
        values = form_values(html)

        self.assertEqual((values["pay_type"], values["frequency"]), ("salary", "semimonthly"))
        self.assertEqual(values["annual_salary"], "48000.00")

    def test_saving_the_edit_page_changes_the_same_job(self):
        job_id = self.job().id

        self.post(f"/jobs/{job_id}/edit", {**SALARY, "annual_salary": "50000"})

        self.assertEqual((self.job().id, self.job().annual_salary), (job_id, Money.from_str("50000")))

    def test_the_salary_can_be_changed_in_the_table(self):
        self.post(f"/jobs/{self.job().id}/cell", {"field": "annual_salary", "value": "60000"})

        self.assertEqual(self.job().annual_salary, Money.from_str("60000"))

    def test_the_expected_checks_list_the_take_home_pay(self):
        _, html = self.get_page("/income?view=paychecks")

        self.assertIn("Salary", visible_text(html))
        self.assertIn("$1,500.00", visible_text(html))

    def test_a_salaried_job_alone_brings_no_schedule(self):
        _, paychecks = self.get_page("/income")
        _, schedule = self.get_page("/income?view=schedule&day=2026-11-20")

        self.assertNotIn('aria-label="Income"', paychecks)
        self.assertNotIn('id="calendar"', schedule)

    def test_the_calendar_shades_an_hourly_job_even_after_a_salaried_one_in_the_alphabet(self):
        self.post("/jobs/new", {
            "name": "Zoo", "pay_type": "hourly", "hourly_rate": "20", "frequency": "biweekly",
            "first_check_date": "2026-11-20", "period_start": "2026-11-01", "period_end": "2026-11-14",
        })

        _, html = self.get_page("/income?view=schedule&day=2026-11-05")

        self.assertEqual(html.count("in-period"), 14)
        self.assertNotIn("$2,000.00", visible_text(html))

    def test_a_shift_cannot_be_added_to_a_salaried_job(self):
        response, _ = self.post(
            "/income/shifts/add",
            {"job_id": str(self.job().id), "day": "2026-11-20", "start": "09:00", "end": "17:00"},
        )

        self.assertEqual(response.status_code, 400)
