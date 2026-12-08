from datetime import date

from budget_planner.storage.job_csv import load_jobs
from tests.web.helpers import WebTestCase, table_rows, visible_text

CAFE = "d1111111-0000-4000-8000-000000000001"
# The old format on purpose: no estimated_hours or end_date columns.
JOBS = (
    "id,name,hourly_rate,first_check_date,frequency,days_from_period_end_to_check,"
    "unpaid_meal_minutes,tax_percent\n"
    f"{CAFE},Cafe,20.00,2026-10-23,biweekly,6,30,0\n"
)


class JobEndDateCase(WebTestCase):
    def setUp(self):
        super().setUp()
        self.jobs_path = self.directory / "jobs.csv"
        self.jobs_path.write_text(JOBS, encoding="utf-8")

    def set_last_day(self, value):
        return self.post(f"/jobs/{CAFE}/cell", {"field": "end_date", "value": value})

    def job(self):
        return load_jobs(self.jobs_path)[0]


class TestLastDayOnTheJobsPage(JobEndDateCase):
    def test_a_job_with_no_last_day_shows_ongoing(self):
        _, html = self.get_page("/jobs")

        self.assertIn("Ongoing", table_rows(html, "jobs-table")[1]["cells"])

    def test_the_last_day_can_be_typed_in_and_is_saved(self):
        response, _ = self.set_last_day("2026-11-20")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.job().end_date, date(2026, 11, 20))

    def test_clearing_it_makes_the_job_ongoing_again(self):
        self.set_last_day("2026-11-20")

        self.set_last_day("")

        self.assertIsNone(self.job().end_date)

    def test_a_last_day_before_the_first_pay_period_is_explained_and_not_saved(self):
        response, text = self.set_last_day("2026-01-01")

        self.assertEqual(response.status_code, 400)
        self.assertIn("before the first pay period", text)
        self.assertIsNone(self.job().end_date)


class TestShiftsAfterTheLastDay(JobEndDateCase):
    def add_shift(self, day):
        return self.post("/income/shifts/add", {"job_id": CAFE, "day": day, "start": "09:00", "end": "17:00"})

    def test_a_shift_cannot_be_added_after_the_last_day(self):
        self.set_last_day("2026-11-20")

        response, html = self.add_shift("2026-11-21")

        self.assertEqual(response.status_code, 400)
        self.assertIn("the last day of Cafe is", visible_text(html))

    def test_an_earlier_shift_left_after_the_new_last_day_says_it_is_not_counted(self):
        self.add_shift("2026-11-25")
        self.set_last_day("2026-11-20")

        _, html = self.get_page("/income?view=schedule&day=2026-11-25")

        self.assertIn("not counted as pay", visible_text(html))

    def test_a_pay_period_after_the_last_day_says_when_the_job_ended(self):
        self.set_last_day("2026-11-14")

        _, html = self.get_page("/income?view=schedule&day=2026-12-20")

        self.assertIn("The last day of Cafe was", visible_text(html))
