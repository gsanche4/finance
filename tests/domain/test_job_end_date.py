import unittest
from datetime import date, time
from decimal import Decimal

from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.projection import expected_check, expected_checks
from budget_planner.domain.shift import Shift
from budget_planner.domain.wages import period_pay

# Checks: 10/23, 11/6, 11/20, 12/4, 12/18 ...  Periods (Sun-Sat): 10/4-10/17, 10/18-10/31,
# 11/1-11/14, 11/15-11/28, 11/29-12/12 ...
TODAY = date(2026, 11, 15)


def _job(**overrides) -> Job:
    fields = {
        "name": "Cafe", "hourly_rate": Money.from_str("20.00"),
        "first_check_date": date(2026, 10, 23), "estimated_hours": Decimal("28"),
    }
    fields.update(overrides)
    return Job(**fields)


def _shift(job, day):
    return Shift(job_id=job.id, day=day, start=time(9), end=time(17), meal_minutes=30)


class TestJobEndDate(unittest.TestCase):
    def test_a_job_without_a_last_day_works_on_any_day(self):
        self.assertTrue(_job().works_on(date(2099, 1, 1)))

    def test_the_last_day_itself_is_still_worked(self):
        job = _job(end_date=date(2026, 11, 20))

        self.assertTrue(job.works_on(date(2026, 11, 20)))
        self.assertFalse(job.works_on(date(2026, 11, 21)))

    def test_the_last_day_may_be_the_first_day_of_the_first_pay_period(self):
        self.assertEqual(_job(end_date=date(2026, 10, 4)).end_date, date(2026, 10, 4))

    def test_a_last_day_before_the_first_pay_period_is_rejected(self):
        with self.assertRaises(ValueError):
            _job(end_date=date(2026, 10, 3))


class TestExpectedPayStopsAtTheLastDay(unittest.TestCase):
    def test_no_checks_are_expected_for_periods_after_the_last_day(self):
        job = _job(end_date=date(2026, 11, 28))      # the last day of the 11/15 period

        checks = expected_checks([job], [], [], TODAY, date(2027, 6, 1))

        self.assertEqual([c.check_date for c in checks], [date(2026, 12, 4)])
        self.assertEqual(checks[0].paid_minutes, 28 * 60)

    def test_the_estimate_for_the_last_period_covers_only_the_days_worked(self):
        job = _job(end_date=date(2026, 11, 21))      # 7 of the 14 days from 11/15

        check = expected_check(job, [], TODAY, date(2026, 12, 4))

        self.assertEqual(check.paid_minutes, 14 * 60)
        self.assertEqual(check.gross, Money.from_str("280.00"))

    def test_shifts_after_the_last_day_are_not_paid(self):
        job = _job(end_date=date(2026, 11, 17))
        shifts = [_shift(job, date(2026, 11, 16)), _shift(job, date(2026, 11, 18))]

        self.assertEqual(period_pay(job, shifts, date(2026, 12, 4)).paid_minutes, 450)

    def test_a_period_after_the_last_day_expects_nothing_even_with_shifts(self):
        job = _job(end_date=date(2026, 11, 17))

        self.assertIsNone(expected_check(job, [_shift(job, date(2026, 11, 30))], TODAY, date(2026, 12, 18)))


if __name__ == "__main__":
    unittest.main()
