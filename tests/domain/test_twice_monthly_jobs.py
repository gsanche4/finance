import unittest
from datetime import date

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.job import Job, JobRuleError
from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import PayDay, PayFrequency


def _job(**overrides) -> Job:
    fields = {
        "name": "Office", "hourly_rate": None, "annual_salary": Money.from_str("48000"),
        "first_check_date": date(2027, 1, 15), "frequency": PayFrequency.SEMIMONTHLY,
    }
    fields.update(overrides)
    return Job(**fields)


class TestPaidOnThe15thAndTheLastDay(unittest.TestCase):
    def test_paydays_move_back_off_weekends_and_holidays(self):
        job = _job()

        self.assertEqual([job.check_date(n) for n in range(5)], [
            date(2027, 1, 15), date(2027, 1, 29), date(2027, 2, 12),
            date(2027, 2, 26), date(2027, 3, 15),
        ])

    def test_a_payroll_calendar_starting_mid_january_matches_row_for_row(self):
        job = _job(first_check_date=date(2027, 1, 29))

        rows = [(job.period(n).start, job.period(n).end, job.check_date(n)) for n in range(3)]

        self.assertEqual(rows, [      # the end day of a period is not included
            (date(2027, 1, 16), date(2027, 2, 1), date(2027, 1, 29)),
            (date(2027, 2, 1), date(2027, 2, 16), date(2027, 2, 12)),
            (date(2027, 2, 16), date(2027, 3, 1), date(2027, 2, 26)),
        ])

    def test_the_periods_are_the_two_halves_of_each_month(self):
        job = _job()

        self.assertEqual(job.period(0), DateRange(date(2027, 1, 1), date(2027, 1, 16)))
        self.assertEqual(job.period(1), DateRange(date(2027, 1, 16), date(2027, 2, 1)))
        self.assertEqual(job.period(3), DateRange(date(2027, 2, 16), date(2027, 3, 1)))

    def test_a_first_check_date_that_was_moved_still_names_the_right_payday(self):
        for typed in (date(2027, 1, 29), date(2027, 2, 1)):
            with self.subTest(typed=typed):
                self.assertEqual(
                    _job(first_check_date=typed).period(0),
                    DateRange(date(2027, 1, 16), date(2027, 2, 1)),
                )

    def test_each_day_maps_to_the_check_that_pays_for_it(self):
        job = _job()

        self.assertEqual(job.check_date_for(date(2027, 1, 31)), date(2027, 1, 29))
        self.assertEqual(job.check_date_for(date(2027, 2, 1)), date(2027, 2, 12))
        self.assertIsNone(job.check_date_for(date(2026, 12, 31)))

    def test_pay_period_is_found_from_the_day_the_check_arrives(self):
        self.assertEqual(_job().pay_period(date(2027, 2, 12)).start, date(2027, 2, 1))

    def test_a_date_with_no_check_is_refused(self):
        with self.assertRaises(ValueError):
            _job().pay_period(date(2027, 2, 15))

    def test_check_dates_between_includes_one_that_moved_into_the_range(self):
        found = _job().check_dates_between(DateRange(date(2027, 2, 1), date(2027, 2, 13)))

        self.assertEqual(found, [date(2027, 2, 12)])


class TestOtherSchedules(unittest.TestCase):
    def test_paid_on_the_1st_and_15th_a_half_month_behind(self):
        job = _job(first_check_date=date(2027, 2, 1), pay_days=(PayDay(1, 15), PayDay(15, 31)))

        self.assertEqual(job.period(0), DateRange(date(2027, 1, 1), date(2027, 1, 16)))
        self.assertEqual(job.check_date(0), date(2027, 2, 1))
        self.assertEqual(job.period(1), DateRange(date(2027, 1, 16), date(2027, 2, 1)))
        self.assertEqual(job.check_date(1), date(2027, 2, 12))

    def test_every_day_of_two_years_belongs_to_exactly_one_period(self):
        job = _job(pay_days=(PayDay(5, 31), PayDay(20, 15)), first_check_date=date(2027, 1, 5))

        for n in range(48):
            self.assertEqual(job.period(n).end, job.period(n + 1).start)

    def test_paydays_too_close_together_are_refused(self):
        with self.assertRaises(JobRuleError):
            _job(pay_days=(PayDay(31, 31), PayDay(1, 15)))

    def test_two_checks_for_the_same_stretch_are_refused(self):
        with self.assertRaises(JobRuleError):
            _job(pay_days=(PayDay(15, 15), PayDay(31, 15)))
