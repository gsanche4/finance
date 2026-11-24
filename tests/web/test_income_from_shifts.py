from datetime import date
from decimal import Decimal

from budget_planner.storage.job_csv import add_job, update_job
from budget_planner.storage.shift_csv import add_shift

from tests.web.helpers import WebTestCase, table_rows, visible_text
from tests.web.test_schedule_pages import _job, _shift

NO_PAYCHECKS = "id,source,check_date,amount\n"
# Cafe pays 18.50/h with 10% tax; checks 10/23, 11/6, 11/20, 12/4 ...
# The test date is 11/13, so the period 11/1-11/14 is still open.
# 10/4-10/17 (check 10/23): 3 shifts, 22.5 h (finished)
# 10/18-10/31 (check 11/6): 2 shifts, 15 h  -> 277.50 -> 249.75 take-home (finished)
# 11/1-11/14 (check 11/20): 3 shifts, 22.5 h -> 416.25 -> 374.63 take-home
# Average of the two finished periods: 18.75 h -> 346.875 -> 312.19 take-home.
OLDER = (date(2026, 10, 5), date(2026, 10, 6), date(2026, 10, 7))
EARLIER = (date(2026, 10, 19), date(2026, 10, 20))
LATER = (date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4))


class FromShiftsTestCase(WebTestCase):
    paychecks = NO_PAYCHECKS

    def setUp(self):
        super().setUp()
        self.jobs_path = self.directory / "jobs.csv"
        self.shifts_path = self.directory / "shifts.csv"
        self.job = _job()
        add_job(self.jobs_path, self.job)
        for day in OLDER + EARLIER + LATER:
            add_shift(self.shifts_path, _shift(self.job, day))


class TestDashboard(FromShiftsTestCase):
    def test_the_pay_window_counts_the_check_the_shifts_make_when_none_is_entered(self):
        _, html = self.get_page("/")
        self.assertIn("Income $249.75", visible_text(html))

    def test_an_entered_paycheck_replaces_the_expected_one(self):
        self.paychecks_path.write_text(
            NO_PAYCHECKS + "a1111111-0000-4000-8000-000000000001,Cafe,2026-11-06,500.00\n", encoding="utf-8"
        )
        _, html = self.get_page("/")
        self.assertIn("Income $500.00", visible_text(html))

    def test_without_jobs_nothing_changes(self):
        self.jobs_path.unlink()
        _, html = self.get_page("/")
        self.assertIn("No paychecks entered yet", visible_text(html))


class TestCashFlow(FromShiftsTestCase):
    def test_the_expected_checks_appear_with_how_they_are_known(self):
        _, html = self.get_page("/forecast?by=check&months=3")
        text = visible_text(html)

        self.assertIn("Cafe (Scheduled)", text)
        self.assertIn("Cafe (Estimated)", text)       # later periods have no shifts yet

    def test_the_estimate_is_the_average_of_the_finished_periods(self):
        _, html = self.get_page("/forecast?by=check&months=3")
        self.assertIn("$312.19", visible_text(html))

    def test_months_beyond_the_shifts_still_get_income(self):
        _, html = self.get_page("/forecast?by=month&months=6")
        self.assertNotIn("No income", visible_text(html))
        self.assertIn("Cafe (Estimated)", visible_text(html))


class TestExpectedTable(FromShiftsTestCase):
    def rows(self):
        _, html = self.get_page("/income?view=paychecks")
        return table_rows(html, "expected-table")[1:]

    def test_checks_from_the_last_two_weeks_on_are_listed_with_their_basis(self):
        rows = [r["cells"] for r in self.rows()]

        self.assertEqual(rows[0], ["11/06/26", "Cafe", "Scheduled", "15 h", "$249.75"])
        self.assertEqual(rows[1], ["11/20/26", "Cafe", "Scheduled", "22.5 h", "$374.63"])
        self.assertEqual(rows[2][2], "Estimated")

    def test_a_check_you_entered_is_not_listed_twice(self):
        self.paychecks_path.write_text(
            NO_PAYCHECKS + "a1111111-0000-4000-8000-000000000001,Cafe,2026-11-06,500.00\n", encoding="utf-8"
        )
        self.assertNotIn("11/06/26", [r["cells"][0] for r in self.rows()])

    def test_checks_older_than_two_weeks_are_not_listed(self):
        self.assertNotIn("10/23/26", [r["cells"][0] for r in self.rows()])

    def test_without_a_job_there_is_no_expected_table(self):
        self.jobs_path.unlink()
        _, html = self.get_page("/income?view=paychecks")
        self.assertNotIn("expected-card", html)

    def test_a_job_with_nothing_to_expect_says_so(self):
        self.shifts_path.unlink()
        _, html = self.get_page("/income?view=paychecks")
        self.assertIn("Nothing expected yet. Add shifts on the Schedule.", visible_text(html))


class TestPayPeriodEstimateNote(FromShiftsTestCase):
    def test_an_open_period_without_shifts_shows_the_estimate(self):
        _, html = self.get_page("/income?view=schedule&day=2026-12-09")
        self.assertIn(
            "No shifts here yet. Expecting about $312.19 take-home, from your average of 18.75 h.",
            visible_text(html),
        )

    def test_a_period_with_shifts_shows_no_estimate(self):
        _, html = self.get_page("/income?view=schedule&day=2026-11-03")
        self.assertNotIn("Expecting about", visible_text(html))

    def test_a_finished_period_without_shifts_shows_no_estimate(self):
        _, html = self.get_page("/income?view=schedule&day=2026-10-10")
        self.assertNotIn("Expecting about", visible_text(html))


class TestHoursSetOnTheJob(FromShiftsTestCase):
    def setUp(self):
        super().setUp()
        self.job.estimated_hours = Decimal("60")
        update_job(self.jobs_path, self.job)

    def test_the_estimate_uses_the_set_hours_not_the_average(self):
        # 60 h x 18.50 = 1110.00 -> 999.00 take-home
        _, html = self.get_page("/income?view=paychecks")
        rows = [r["cells"] for r in table_rows(html, "expected-table")[1:]]

        self.assertEqual(rows[2], ["12/04/26", "Cafe", "Estimated", "60 h", "$999.00"])

    def test_the_pay_period_note_says_where_the_number_came_from(self):
        _, html = self.get_page("/income?view=schedule&day=2026-12-09")
        self.assertIn(
            "Expecting about $999.00 take-home, from the 60 h you set for this job.",
            visible_text(html),
        )

    def test_the_jobs_page_shows_the_hours(self):
        _, html = self.get_page("/jobs")
        self.assertEqual(table_rows(html, "jobs-table")[1]["cells"][8], "60 h")

    def test_the_cash_flow_estimates_use_it_too(self):
        _, html = self.get_page("/forecast?by=check&months=3")
        self.assertIn("$999.00", visible_text(html))
