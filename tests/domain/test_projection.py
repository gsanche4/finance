import unittest
from datetime import date, time
from decimal import Decimal

from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.projection import (
    Basis,
    average_paid_minutes,
    expected_check,
    expected_checks,
    is_entered,
    with_expected_paychecks,
)
from budget_planner.domain.shift import Shift

# Checks: 10/23, 11/6, 11/20, 12/4, 12/18 ...  Periods (Sun-Sat): 10/4-10/17, 10/18-10/31,
# 11/1-11/14, 11/15-11/28, 11/29-12/12 ...
TODAY = date(2026, 11, 15)       # the first day of the 11/15-11/28 period (check 12/04)


def _job(**overrides) -> Job:
    fields = {
        "name": "Cafe", "hourly_rate": Money.from_str("20.00"),
        "first_check_date": date(2026, 10, 23),
    }
    fields.update(overrides)
    return Job(**fields)


def _shifts(job, *days, start=time(9), end=time(17), meal=30):
    """One 7.5 hour shift on each given day."""
    return [Shift(job_id=job.id, day=d, start=start, end=end, meal_minutes=meal) for d in days]


def _period_of_days(month, first, count):
    return [date(2026, month, first + i) for i in range(count)]


class TestAveragePaidMinutes(unittest.TestCase):
    def test_none_without_any_finished_period_with_shifts(self):
        self.assertIsNone(average_paid_minutes(_job(), [], TODAY))

    def test_none_before_the_first_pay_period(self):
        job = _job()
        self.assertIsNone(average_paid_minutes(job, _shifts(job, date(2026, 11, 2)), date(2026, 9, 1)))

    def test_averages_finished_periods(self):
        job = _job()
        # 11/1-11/14: 2 shifts (900 min); 10/18-10/31: 4 shifts (1800 min)
        shifts = _shifts(job, date(2026, 11, 2), date(2026, 11, 3)) + _shifts(job, *_period_of_days(10, 19, 4))

        self.assertEqual(average_paid_minutes(job, shifts, TODAY), 1350)

    def test_the_period_in_progress_is_not_counted(self):
        job = _job()
        shifts = _shifts(job, date(2026, 11, 2)) + _shifts(job, *_period_of_days(11, 16, 5))
        self.assertEqual(average_paid_minutes(job, shifts, TODAY), 450)

    def test_a_finished_period_with_no_shifts_does_not_pull_the_average_down(self):
        job = _job()
        shifts = _shifts(job, date(2026, 10, 5), date(2026, 11, 2))        # 10/18-10/31 is empty
        self.assertEqual(average_paid_minutes(job, shifts, TODAY), 450)

    def test_only_the_most_recent_periods_are_used(self):
        job = _job(first_check_date=date(2026, 1, 2))
        shifts = []
        for n in range(8):               # one shift in each of eight periods, but the first two are long
            start = job.pay_period(job.check_date(n)).start
            shifts += _shifts(job, start, meal=0, end=time(21) if n < 2 else time(17))
        today = job.pay_period(job.check_date(8)).start

        # periods 2..7 are the last six: 8 hours each
        self.assertEqual(average_paid_minutes(job, shifts, today, periods=6), 480)

    def test_actual_times_are_what_is_averaged(self):
        job = _job()
        shift = Shift(job_id=job.id, day=date(2026, 11, 2), start=time(9), end=time(17),
                      meal_minutes=30, actual_end=time(15))
        self.assertEqual(average_paid_minutes(job, [shift], TODAY), 330)

    def test_other_jobs_shifts_are_ignored(self):
        job, other = _job(), _job(name="Other")
        self.assertIsNone(average_paid_minutes(job, _shifts(other, date(2026, 11, 2)), TODAY))


class TestHoursSetOnTheJob(unittest.TestCase):
    """A number set on the job replaces the average (for example, after low-hour training weeks)."""

    def setUp(self):
        self.job = _job(estimated_hours=Decimal("60"))
        # two low-hour finished periods: 7.5 h each
        self.history = _shifts(self.job, date(2026, 10, 19)) + _shifts(self.job, date(2026, 11, 2))

    def test_the_set_hours_are_used_instead_of_the_average(self):
        check = expected_check(self.job, self.history, TODAY, date(2026, 12, 18))

        self.assertEqual((check.basis, check.paid_minutes), (Basis.ESTIMATED, 3600))
        self.assertEqual(check.gross, Money.from_str("1200.00"))

    def test_they_work_with_no_history_at_all(self):
        check = expected_check(self.job, [], TODAY, date(2026, 12, 18))
        self.assertEqual(check.paid_minutes, 3600)

    def test_fractions_of_an_hour_are_kept(self):
        job = _job(estimated_hours=Decimal("62.5"))
        self.assertEqual(expected_check(job, [], TODAY, date(2026, 12, 18)).paid_minutes, 3750)

    def test_scheduled_shifts_still_win(self):
        future = _shifts(self.job, date(2026, 11, 16))
        check = expected_check(self.job, self.history + future, TODAY, date(2026, 12, 4))
        self.assertEqual((check.basis, check.paid_minutes), (Basis.SCHEDULED, 450))

    def test_a_finished_period_with_no_shifts_still_expects_nothing(self):
        self.assertIsNone(expected_check(self.job, [], TODAY, date(2026, 11, 6)))

    def test_without_them_the_average_is_still_used(self):
        job = _job()
        check = expected_check(job, _shifts(job, date(2026, 10, 19)), TODAY, date(2026, 12, 18))
        self.assertEqual(check.paid_minutes, 450)

    def test_every_future_check_uses_them(self):
        found = expected_checks([self.job], [], [], TODAY, date(2027, 1, 20))
        self.assertEqual({c.paid_minutes for c in found}, {3600})
        self.assertEqual([c.check_date for c in found][:2], [date(2026, 12, 4), date(2026, 12, 18)])


class TestIsEntered(unittest.TestCase):
    def check(self, source="Cafe", day=date(2026, 11, 20)):
        paycheck = Paycheck(source=source, check_date=day, amount=Money.from_str("100.00"))
        return is_entered(_job(), date(2026, 11, 20), [paycheck])

    def test_same_name_same_day(self):
        self.assertTrue(self.check())

    def test_the_name_is_compared_ignoring_case(self):
        self.assertTrue(self.check(source="CAFE"))

    def test_a_check_a_few_days_early_still_counts(self):
        self.assertTrue(self.check(day=date(2026, 11, 18)))
        self.assertTrue(self.check(day=date(2026, 11, 23)))

    def test_a_check_far_from_the_date_does_not(self):
        self.assertFalse(self.check(day=date(2026, 11, 6)))

    def test_another_source_does_not(self):
        self.assertFalse(self.check(source="Side gig"))


class TestExpectedCheck(unittest.TestCase):
    def setUp(self):
        self.job = _job(tax_percent=Decimal("10"))

    def test_shifts_in_the_period_make_a_scheduled_check(self):
        shifts = _shifts(self.job, *_period_of_days(11, 16, 4))       # 4 x 7.5 h = 30 h

        check = expected_check(self.job, shifts, TODAY, date(2026, 12, 4))

        self.assertEqual(check.basis, Basis.SCHEDULED)
        self.assertEqual(check.paid_minutes, 1800)
        self.assertEqual(check.gross, Money.from_str("600.00"))
        self.assertEqual(check.take_home, Money.from_str("540.00"))

    def test_a_future_period_without_shifts_is_estimated_from_the_average(self):
        history = _shifts(self.job, *_period_of_days(11, 2, 4))      # 30 h in 11/1-11/14

        check = expected_check(self.job, history, TODAY, date(2026, 12, 18))

        self.assertEqual(check.basis, Basis.ESTIMATED)
        self.assertEqual(check.paid_minutes, 1800)
        self.assertEqual(check.take_home, Money.from_str("540.00"))

    def test_the_period_in_progress_with_no_shifts_is_estimated_too(self):
        history = _shifts(self.job, *_period_of_days(11, 2, 4))
        self.assertEqual(expected_check(self.job, history, TODAY, date(2026, 12, 4)).basis, Basis.ESTIMATED)

    def test_scheduled_wins_over_the_estimate(self):
        history = _shifts(self.job, *_period_of_days(11, 2, 4))
        future = _shifts(self.job, date(2026, 11, 16))
        check = expected_check(self.job, history + future, TODAY, date(2026, 12, 4))
        self.assertEqual((check.basis, check.paid_minutes), (Basis.SCHEDULED, 450))

    def test_a_finished_period_with_no_shifts_expects_nothing(self):
        history = _shifts(self.job, *_period_of_days(10, 19, 4))
        self.assertIsNone(expected_check(self.job, history, TODAY, date(2026, 11, 20)))

    def test_no_history_and_no_shifts_expects_nothing(self):
        self.assertIsNone(expected_check(self.job, [], TODAY, date(2026, 12, 18)))

    def test_the_result_is_a_paycheck_for_the_take_home_amount(self):
        shifts = _shifts(self.job, date(2026, 11, 16))
        paycheck = expected_check(self.job, shifts, TODAY, date(2026, 12, 4)).paycheck

        self.assertEqual(paycheck.source, "Cafe (scheduled)")
        self.assertEqual(paycheck.check_date, date(2026, 12, 4))
        self.assertEqual(paycheck.amount, Money.from_str("135.00"))

    def test_the_same_check_always_gets_the_same_id(self):
        shifts = _shifts(self.job, date(2026, 11, 16))
        a = expected_check(self.job, shifts, TODAY, date(2026, 12, 4)).paycheck
        b = expected_check(self.job, shifts, TODAY, date(2026, 12, 4)).paycheck
        self.assertEqual(a.id, b.id)


class TestExpectedChecks(unittest.TestCase):
    def setUp(self):
        self.job = _job()
        # 30 h in each of two finished periods; one shift scheduled in the open period
        self.shifts = (
            _shifts(self.job, *_period_of_days(11, 2, 4))
            + _shifts(self.job, *_period_of_days(10, 19, 4))
            + _shifts(self.job, date(2026, 11, 16))
        )

    def checks(self, paychecks=(), through=date(2027, 1, 1)):
        return expected_checks([self.job], self.shifts, list(paychecks), TODAY, through)

    def test_finished_periods_then_the_open_one_then_estimates(self):
        found = [(c.check_date, c.basis) for c in self.checks()]

        self.assertEqual(found, [
            (date(2026, 11, 6), Basis.SCHEDULED),    # 10/18-10/31
            (date(2026, 11, 20), Basis.SCHEDULED),   # 11/1-11/14
            (date(2026, 12, 4), Basis.SCHEDULED),    # 11/15-11/28, one shift
            (date(2026, 12, 18), Basis.ESTIMATED),
            (date(2026, 12, 31), Basis.ESTIMATED),   # 1/1/27 is a holiday, so paid the day before
        ])

    def test_through_is_not_included(self):
        found = self.checks(through=date(2026, 12, 4))
        self.assertEqual(found[-1].check_date, date(2026, 11, 20))

    def test_an_entered_paycheck_replaces_the_expected_one(self):
        entered = Paycheck(source="Cafe", check_date=date(2026, 11, 20), amount=Money.from_str("500.00"))

        found = [c.check_date for c in self.checks([entered])]

        self.assertNotIn(date(2026, 11, 20), found)
        self.assertIn(date(2026, 11, 6), found)

    def test_a_paycheck_of_another_source_does_not_replace_it(self):
        other = Paycheck(source="Side gig", check_date=date(2026, 11, 20), amount=Money.from_str("500.00"))
        self.assertIn(date(2026, 11, 20), [c.check_date for c in self.checks([other])])

    def test_two_jobs_are_each_expected(self):
        other = _job(name="Other", first_check_date=date(2026, 11, 6))
        shifts = self.shifts + _shifts(other, date(2026, 11, 16))

        found = expected_checks([self.job, other], shifts, [], TODAY, date(2026, 12, 5))

        self.assertIn(("Other", date(2026, 12, 4)), [(c.job.name, c.check_date) for c in found])

    def test_a_job_with_no_shifts_at_all_expects_nothing(self):
        self.assertEqual(expected_checks([_job()], [], [], TODAY, date(2027, 1, 1)), [])


class TestWithExpectedPaychecks(unittest.TestCase):
    def test_entered_paychecks_come_first_unchanged_then_the_expected_ones(self):
        job = _job()
        entered = Paycheck(source="Side gig", check_date=date(2026, 11, 20), amount=Money.from_str("50.00"))
        shifts = _shifts(job, date(2026, 11, 16))

        result = with_expected_paychecks([job], shifts, [entered], TODAY, date(2026, 12, 5))

        self.assertIs(result[0], entered)
        self.assertEqual([p.source for p in result[1:]], ["Cafe (scheduled)"])
