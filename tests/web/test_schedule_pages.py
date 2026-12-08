import re
import unittest
from datetime import date, time
from decimal import Decimal

from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.shift import Shift
from budget_planner.storage.job_csv import add_job
from budget_planner.storage.shift_csv import add_shift, load_shifts
from budget_planner.web.formatting import clock, hours
from budget_planner.web.schedule import parse_day, parse_month, schedule_view
from budget_planner.web.shifts import check_form

from tests.web.helpers import WebTestCase, table_rows, visible_text

TODAY = date(2026, 11, 13)      # a Friday, the date WebTestCase fixes


def _job(**overrides) -> Job:
    fields = {
        "name": "Cafe", "hourly_rate": Money.from_str("18.50"),
        "first_check_date": date(2026, 10, 23), "tax_percent": Decimal("10"),
    }
    fields.update(overrides)
    return Job(**fields)


def _shift(job, day, **overrides) -> Shift:
    fields = {"start": time(9, 0), "end": time(17, 0), "meal_minutes": 30}
    fields.update(overrides)
    return Shift(job_id=job.id, day=day, **fields)


class TestFormatting(unittest.TestCase):
    def test_clock_uses_a_and_p(self):
        self.assertEqual(
            [clock(time(h, m)) for h, m in [(9, 0), (17, 30), (12, 0), (0, 0), (0, 5)]],
            ["9a", "5:30p", "12p", "12a", "12:05a"],
        )

    def test_hours_drop_trailing_zeros(self):
        self.assertEqual([hours(m) for m in (450, 480, 0, 20, 1230)], ["7.5", "8", "0", "0.33", "20.5"])


class TestParsing(unittest.TestCase):
    def test_month_and_day_text(self):
        self.assertEqual(parse_month("2026-11"), date(2026, 11, 1))
        self.assertEqual(parse_day("2026-11-09"), date(2026, 11, 9))

    def test_nonsense_is_none(self):
        for text in ("", "x", "2026-13", "2026-11-31"):
            with self.subTest(text=text):
                self.assertIsNone(parse_month(text) or parse_day(text))


class TestScheduleView(unittest.TestCase):
    def setUp(self):
        self.job = _job()

    def view(self, shifts=(), month="", day=""):
        return schedule_view([self.job], list(shifts), TODAY, month, day)

    def test_with_nothing_asked_it_shows_this_month_with_today_selected(self):
        view = self.view()
        self.assertEqual((view.month, view.selected), (date(2026, 11, 1), TODAY))

    def test_weeks_run_sunday_to_saturday_and_cover_the_whole_month(self):
        view = self.view()
        days = [each.day for week in view.weeks for each in week]

        self.assertTrue(all(len(week) == 7 for week in view.weeks))
        self.assertEqual(days[0], date(2026, 11, 1))          # a Sunday
        self.assertEqual(days[0].strftime("%a"), "Sun")
        self.assertEqual(days[-1], date(2026, 12, 5))          # the Saturday after Nov 30

    def test_days_outside_the_month_are_marked(self):
        view = self.view()
        self.assertEqual(
            [each.day.day for week in view.weeks for each in week if not each.in_month],
            [1, 2, 3, 4, 5],
        )

    def test_a_day_picks_its_month_and_is_selected(self):
        view = self.view(day="2026-12-09", month="2026-01")
        self.assertEqual((view.month, view.selected), (date(2026, 12, 1), date(2026, 12, 9)))

    def test_another_month_selects_its_first_day(self):
        self.assertEqual(self.view(month="2026-12").selected, date(2026, 12, 1))

    def test_this_month_selects_today_again(self):
        self.assertEqual(self.view(month="2026-11").selected, TODAY)

    def test_previous_and_next_months(self):
        view = self.view(month="2026-01")
        self.assertEqual((view.previous_month, view.next_month), (date(2025, 12, 1), date(2026, 2, 1)))

    def test_each_day_lists_its_shifts_in_time_order(self):
        late = _shift(self.job, date(2026, 11, 9), start=time(18, 0), end=time(22, 0))
        early = _shift(self.job, date(2026, 11, 9))
        view = self.view([late, early])

        monday = next(d for w in view.weeks for d in w if d.day == date(2026, 11, 9))

        self.assertEqual(monday.shifts, (early, late))

    def test_an_overnight_shift_sits_on_the_day_it_starts(self):
        night = _shift(self.job, date(2026, 11, 9), start=time(22, 0), end=time(6, 0))
        days = {d.day: d for w in self.view([night]).weeks for d in w}

        self.assertEqual(days[date(2026, 11, 9)].shifts, (night,))
        self.assertEqual(days[date(2026, 11, 10)].shifts, ())

    def test_the_selected_days_pay_period_is_shaded(self):
        view = self.view(day="2026-11-09")
        shaded = [d.day for w in view.weeks for d in w if d.in_period]

        self.assertEqual(shaded[0], date(2026, 11, 1))
        self.assertEqual(shaded[-1], date(2026, 11, 14))
        self.assertEqual(len(shaded), 14)

    def test_the_pay_period_summary_adds_up_the_shifts(self):
        shifts = [_shift(self.job, date(2026, 11, d)) for d in (2, 3, 4)]
        pay = self.view(shifts, day="2026-11-03").periods[0].pay

        self.assertEqual(pay.check_date, date(2026, 11, 20))
        self.assertEqual(pay.paid_minutes, 3 * 450)
        self.assertEqual(pay.gross, Money.from_str("416.25"))

    def test_a_day_before_the_first_pay_period_has_no_pay(self):
        self.assertIsNone(self.view(day="2026-09-01").periods[0].pay)

    def test_no_jobs_gives_a_calendar_with_no_periods(self):
        view = schedule_view([], [], TODAY)
        self.assertEqual((view.periods, view.default_meal_minutes), ([], 0))


class TestCheckForm(unittest.TestCase):
    def setUp(self):
        self.job = _job()
        self.form = {
            "job_id": str(self.job.id), "day": "2026-11-09", "start": "09:00",
            "end": "17:00", "meal_minutes": "30",
        }

    def check(self, **overrides):
        return check_form({**self.form, **overrides}, [self.job])

    def test_a_good_form_makes_a_shift(self):
        shift, errors, _ = self.check()

        self.assertEqual(errors, {})
        self.assertEqual((shift.job_id, shift.day), (self.job.id, date(2026, 11, 9)))
        self.assertEqual((shift.start, shift.end, shift.meal_minutes), (time(9), time(17), 30))

    def test_a_blank_meal_means_no_unpaid_meal(self):
        shift, _, _ = self.check(meal_minutes="")
        self.assertEqual(shift.meal_minutes, 0)

    def test_an_overnight_shift_is_accepted(self):
        shift, errors, _ = self.check(start="22:00", end="06:00")
        self.assertEqual(errors, {})
        self.assertEqual(shift.paid_minutes, 450)

    def test_every_bad_field_is_reported_at_once(self):
        shift, errors, _ = self.check(job_id="x", day="", start="9am", end="", meal_minutes="abc")
        self.assertIsNone(shift)
        self.assertEqual(set(errors), {"job_id", "day", "start", "end", "meal_minutes"})

    def test_an_unknown_job_is_refused(self):
        _, errors, _ = self.check(job_id="99999999-9999-4999-8999-999999999999")
        self.assertEqual(set(errors), {"job_id"})

    def test_the_same_start_and_end_is_refused_on_the_end(self):
        _, errors, _ = self.check(end="09:00")
        self.assertEqual(set(errors), {"end"})

    def test_a_meal_as_long_as_the_shift_is_refused_on_the_meal(self):
        _, errors, _ = self.check(start="09:00", end="09:30", meal_minutes="30")
        self.assertEqual(set(errors), {"meal_minutes"})

    def test_a_negative_meal_is_refused(self):
        _, errors, _ = self.check(meal_minutes="-5")
        self.assertEqual(set(errors), {"meal_minutes"})

    def test_editing_keeps_the_id(self):
        existing = _shift(self.job, date(2026, 11, 9))
        shift, errors, _ = check_form({**self.form, "end": "18:00"}, [self.job], existing)

        self.assertEqual(errors, {})
        self.assertEqual((shift.id, shift.end), (existing.id, time(18)))

    def test_actual_times_and_meal_are_read(self):
        shift, errors, _ = self.check(actual_start="09:15", actual_end="16:00", actual_meal_minutes="0")

        self.assertEqual(errors, {})
        self.assertEqual((shift.actual_start, shift.actual_end, shift.actual_meal_minutes), (time(9, 15), time(16), 0))

    def test_blank_actuals_mean_as_scheduled(self):
        shift, _, _ = self.check(actual_start="", actual_end="", actual_meal_minutes="")
        self.assertEqual((shift.actual_start, shift.actual_end, shift.actual_meal_minutes), (None, None, None))
        self.assertFalse(shift.has_actuals)

    def test_clearing_the_actuals_of_a_shift_puts_it_back_to_the_schedule(self):
        existing = _shift(self.job, date(2026, 11, 9), actual_end=time(15, 0))
        shift, _, _ = check_form({**self.form, "actual_end": ""}, [self.job], existing)
        self.assertIsNone(shift.actual_end)

    def test_a_bad_actual_time_is_reported_on_its_field(self):
        _, errors, _ = self.check(actual_start="late", actual_meal_minutes="x")
        self.assertEqual(set(errors), {"actual_start", "actual_meal_minutes"})

    def test_an_actual_start_equal_to_the_end_is_refused(self):
        _, errors, _ = self.check(actual_start="17:00")
        self.assertEqual(set(errors), {"actual_end"})

    def test_an_actual_meal_as_long_as_the_shift_is_refused_on_the_actual_meal(self):
        _, errors, _ = self.check(actual_start="16:30", actual_meal_minutes="30")
        self.assertEqual(set(errors), {"actual_meal_minutes"})

    def test_leaving_so_early_that_the_scheduled_meal_no_longer_fits_is_refused(self):
        _, errors, _ = self.check(actual_end="09:20")
        self.assertEqual(set(errors), {"actual_end"})

    def test_a_negative_actual_meal_is_refused(self):
        _, errors, _ = self.check(actual_meal_minutes="-1")
        self.assertEqual(set(errors), {"actual_meal_minutes"})


class ScheduleWebTestCase(WebTestCase):
    def setUp(self):
        super().setUp()
        self.jobs_path = self.directory / "jobs.csv"
        self.shifts_path = self.directory / "shifts.csv"
        self.job = _job(unpaid_meal_minutes=30)
        add_job(self.jobs_path, self.job)

    def form(self, **overrides):
        data = {"job_id": str(self.job.id), "day": "2026-11-09", "start": "09:00",
                "end": "17:00", "meal_minutes": "30"}
        data.update(overrides)
        return data


class TestIncomePageViews(WebTestCase):
    def test_income_opens_on_paychecks(self):
        _, html = self.get_page("/income")
        self.assertIn('id="income-table"', html)

    def test_without_an_hourly_job_there_is_no_schedule_tab(self):
        _, html = self.get_page("/income")
        self.assertNotIn('aria-label="Income"', html)

    def test_the_schedule_with_no_jobs_points_to_the_jobs_page(self):
        _, html = self.get_page("/income?view=schedule")
        self.assertIn("Shifts are for hourly jobs. Add one under Manage, Jobs", visible_text(html))
        self.assertNotIn('id="calendar"', html)


class TestSchedulePage(ScheduleWebTestCase):
    def test_with_an_hourly_job_income_still_opens_on_paychecks(self):
        _, html = self.get_page("/income")
        self.assertIn('id="income-table"', html)
        self.assertNotIn('id="calendar"', html)

    def test_the_switch_offers_both_views_paychecks_first_and_marks_the_open_one(self):
        _, html = self.get_page("/income?view=schedule")
        nav = re.search(r'<nav[^>]*aria-label="Income"[^>]*>(.*?)</nav>', html, re.S).group(1)

        self.assertEqual(re.findall(r">([^<]+)</a>", nav), ["Paychecks", "Schedule"])
        self.assertEqual(re.findall(r'class="chip active"[^>]*>([^<]+)<', nav), ["Schedule"])
        self.assertIn("November 2026", visible_text(html))

    def test_paychecks_are_still_one_click_away(self):
        _, html = self.get_page("/income?view=paychecks")
        self.assertIn('id="income-table"', html)

    def test_the_calendar_shows_a_shift_on_its_day(self):
        add_shift(self.shifts_path, _shift(self.job, date(2026, 11, 9)))

        _, html = self.get_page("/income?view=schedule&month=2026-11")
        cells = [c for row in table_rows(html, "calendar") for c in row["cells"]]
        monday = next(c for c in cells if c.startswith("9 ") or c == "9")

        self.assertIn("9a–5p", monday)

    def test_the_selected_day_card_lists_its_shifts_with_paid_hours(self):
        add_shift(self.shifts_path, _shift(self.job, date(2026, 11, 9)))

        _, html = self.get_page("/income?view=schedule&day=2026-11-09")

        self.assertIn("Monday, November 9, 2026", visible_text(html))
        self.assertIn("7.5 h paid", visible_text(html))
        self.assertIn('name="start" type="time" value="09:00"', html)

    def test_a_day_with_no_shifts_says_so_and_offers_the_job_default_meal(self):
        _, html = self.get_page("/income?view=schedule&day=2026-11-10")
        self.assertIn("No shifts this day.", visible_text(html))
        self.assertRegex(html, r'id="meal-new"[^>]*value="30"')

    def test_the_pay_period_card_shows_hours_and_pay_after_tax(self):
        for day in (2, 3, 4, 5, 9, 10, 11, 12):
            add_shift(self.shifts_path, _shift(self.job, date(2026, 11, day)))

        _, html = self.get_page("/income?view=schedule&day=2026-11-09")
        text = visible_text(html)

        self.assertIn("Check date 11/20/26", text)
        self.assertIn("Hours 60 h", text)
        self.assertIn("Before tax $1,110.00", text)
        self.assertIn("Take-home (90.0%) $999.00", text)

    def test_a_day_before_the_first_pay_period_says_so(self):
        _, html = self.get_page("/income?view=schedule&day=2026-09-01")
        self.assertIn("before the first pay period of Cafe", visible_text(html))

    def test_a_nonsense_day_falls_back_to_today(self):
        response, html = self.get_page("/income?view=schedule&day=banana")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Friday, November 13, 2026", visible_text(html))

    def test_the_selected_day_is_marked_and_the_period_is_shaded(self):
        _, html = self.get_page("/income?view=schedule&day=2026-11-09")
        self.assertEqual(len(re.findall(r'class="cal-day[^"]* selected', html)), 1)
        self.assertEqual(len(re.findall(r'class="cal-day[^"]* in-period', html)), 14)

    def test_with_two_jobs_each_shift_names_its_job_and_the_form_asks_which(self):
        other = _job(name="Weekend Gig", first_check_date=date(2026, 11, 6))
        add_job(self.jobs_path, other)
        add_shift(self.shifts_path, _shift(other, date(2026, 11, 9)))

        _, html = self.get_page("/income?view=schedule&day=2026-11-09")

        self.assertIn("Weekend Gig 9a–5p", visible_text(html))
        self.assertIn('<select id="add-job" name="job_id">', html)


class TestAddShift(ScheduleWebTestCase):
    def test_a_good_form_saves_and_returns_to_that_day_with_a_notice(self):
        response, _ = self.post("/income/shifts/add", self.form())

        self.assertEqual(response.status_code, 302)
        self.assertIn("day=2026-11-09", response.headers["Location"])
        saved = load_shifts(self.shifts_path)
        self.assertEqual([(s.day, s.start, s.end) for s in saved], [(date(2026, 11, 9), time(9), time(17))])
        self.assertIn("Added shift 11/09/26 9a to 5p.", visible_text(self.follow(response)))

    def test_a_bad_form_answers_400_with_the_problem_and_keeps_what_was_typed(self):
        response, html = self.post("/income/shifts/add", self.form(end="09:00", start="09:00"))

        self.assertEqual(response.status_code, 400)
        self.assertIn("Problem: a shift cannot start and end at the same time", visible_text(html))
        self.assertRegex(html, r'id="start-new"[^>]*value="09:00"')
        self.assertEqual(load_shifts(self.shifts_path), [])

    def test_a_bad_form_still_shows_the_day_it_was_for(self):
        _, html = self.post("/income/shifts/add", self.form(start="", end=""))
        self.assertIn("Monday, November 9, 2026", visible_text(html))

    def test_without_the_token_it_is_refused(self):
        response = self.client.post("/income/shifts/add", data=self.form())
        self.assertEqual(response.status_code, 403)
        self.assertEqual(load_shifts(self.shifts_path), [])


class TestEditAndDeleteShift(ScheduleWebTestCase):
    def setUp(self):
        super().setUp()
        self.shift = _shift(self.job, date(2026, 11, 9))
        add_shift(self.shifts_path, self.shift)

    def test_saving_new_times_changes_the_shift_and_keeps_its_day_and_job(self):
        response, _ = self.post(
            f"/income/shifts/{self.shift.id}/edit",
            {"start": "10:00", "end": "18:30", "meal_minutes": "45"},
        )

        saved = load_shifts(self.shifts_path)[0]
        self.assertEqual(response.status_code, 302)
        self.assertEqual((saved.id, saved.day, saved.job_id), (self.shift.id, self.shift.day, self.job.id))
        self.assertEqual((saved.start, saved.end, saved.meal_minutes), (time(10), time(18, 30), 45))

    def test_a_refused_edit_shows_the_problem_under_that_shift_and_saves_nothing(self):
        response, html = self.post(
            f"/income/shifts/{self.shift.id}/edit",
            {"start": "10:00", "end": "10:00", "meal_minutes": "0"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Problem: a shift cannot start and end at the same time", visible_text(html))
        self.assertEqual(load_shifts(self.shifts_path)[0].start, time(9))

    def test_deleting_removes_only_that_shift(self):
        other = _shift(self.job, date(2026, 11, 10))
        add_shift(self.shifts_path, other)

        response, _ = self.post(f"/income/shifts/{self.shift.id}/delete")

        self.assertEqual(response.status_code, 302)
        self.assertEqual([s.id for s in load_shifts(self.shifts_path)], [other.id])

    def test_an_unknown_shift_is_not_found(self):
        response, _ = self.post("/income/shifts/99999999-9999-4999-8999-999999999999/delete")
        self.assertEqual(response.status_code, 404)

    def test_delete_is_post_only(self):
        response = self.client.get(f"/income/shifts/{self.shift.id}/delete")
        self.assertEqual(response.status_code, 405)


class TestActualTimes(ScheduleWebTestCase):
    def setUp(self):
        super().setUp()
        self.shift = _shift(self.job, date(2026, 11, 9))
        add_shift(self.shifts_path, self.shift)

    def edit(self, **actuals):
        data = {"start": "09:00", "end": "17:00", "meal_minutes": "30"}
        data.update(actuals)
        return self.post(f"/income/shifts/{self.shift.id}/edit", data)

    def test_leaving_early_saves_the_actual_end_and_leaves_the_schedule_alone(self):
        response, _ = self.edit(actual_end="15:00")

        saved = load_shifts(self.shifts_path)[0]
        self.assertEqual(response.status_code, 302)
        self.assertEqual((saved.end, saved.actual_end), (time(17), time(15)))

    def test_the_card_says_how_much_the_check_changes(self):
        self.edit(actual_end="15:00")

        _, html = self.get_page("/income?view=schedule&day=2026-11-09")

        self.assertIn(
            "5.5 h paid (scheduled 7.5 h, −2 h, −$37.00)", visible_text(html)
        )

    def test_staying_late_shows_a_plus(self):
        self.edit(actual_end="17:30")
        _, html = self.get_page("/income?view=schedule&day=2026-11-09")
        self.assertIn("(scheduled 7.5 h, +0.5 h, +$9.25)", visible_text(html))

    def test_a_shift_as_scheduled_shows_no_change(self):
        _, html = self.get_page("/income?view=schedule&day=2026-11-09")
        self.assertNotIn("scheduled 7.5 h", visible_text(html))

    def test_the_pay_period_card_uses_what_happened(self):
        self.edit(actual_end="15:00")
        _, html = self.get_page("/income?view=schedule&day=2026-11-09")
        self.assertIn("Hours 5.5 h", visible_text(html))
        self.assertIn("Before tax $101.75", visible_text(html))

    def test_the_calendar_shows_the_actual_times_marked_as_different(self):
        self.edit(actual_end="15:00")
        _, html = self.get_page("/income?view=schedule&day=2026-11-09")
        self.assertRegex(html, r'cal-shift hide-narrow edited"[^>]*>9a&ndash;3p<')

    def test_the_boxes_show_the_saved_actuals(self):
        self.edit(actual_end="15:00", actual_meal_minutes="0")
        _, html = self.get_page("/income?view=schedule&day=2026-11-09")
        self.assertRegex(html, r'id="actual-end-[^"]+"[^>]*value="15:00"')
        self.assertRegex(html, r'id="actual-meal-[^"]+"[^>]*value="0"')

    def test_blank_boxes_put_the_shift_back_to_the_schedule(self):
        self.edit(actual_end="15:00")
        self.edit()
        self.assertFalse(load_shifts(self.shifts_path)[0].has_actuals)

    def test_a_refused_actual_shows_the_problem_under_that_shift_and_saves_nothing(self):
        response, html = self.edit(actual_start="17:00")

        self.assertEqual(response.status_code, 400)
        self.assertIn("Problem: the actual start and end cannot be the same time", visible_text(html))
        self.assertFalse(load_shifts(self.shifts_path)[0].has_actuals)
