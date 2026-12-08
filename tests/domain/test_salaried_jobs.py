import unittest
from datetime import date, time
from decimal import Decimal

from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import PayFrequency
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.projection import Basis, expected_checks
from budget_planner.domain.shift import Shift
from budget_planner.domain.wages import period_pay

TODAY = date(2027, 1, 4)


def _job(**overrides) -> Job:
    fields = {
        "name": "Office", "hourly_rate": None, "annual_salary": Money.from_str("48000"),
        "first_check_date": date(2027, 1, 15), "frequency": PayFrequency.SEMIMONTHLY,
        "tax_percent": Decimal("25"),
    }
    fields.update(overrides)
    return Job(**fields)


class TestSalary(unittest.TestCase):
    def test_a_job_needs_a_rate_or_a_salary_but_not_both(self):
        for rate, salary in ((None, None), (Money.from_str("20"), Money.from_str("48000"))):
            with self.subTest(rate=rate, salary=salary):
                with self.assertRaises(ValueError):
                    _job(hourly_rate=rate, annual_salary=salary)

    def test_a_salary_of_zero_is_refused(self):
        with self.assertRaises(ValueError):
            _job(annual_salary=Money.zero())

    def test_the_salary_is_split_over_the_checks_of_a_year(self):
        for frequency, gross in (
            (PayFrequency.SEMIMONTHLY, "2000.00"),
            (PayFrequency.BIWEEKLY, "1846.15"),
            (PayFrequency.WEEKLY, "923.08"),
        ):
            with self.subTest(frequency=frequency):
                job = _job(frequency=frequency)
                self.assertEqual(period_pay(job, [], job.check_date(1)).gross, Money.from_str(gross))

    def test_tax_comes_out_of_each_check(self):
        job = _job()

        self.assertEqual(period_pay(job, [], job.check_date(0)).take_home, Money.from_str("1500.00"))

    def test_shifts_do_not_change_a_salary(self):
        job = _job()
        shift = Shift(job_id=job.id, day=date(2027, 1, 5), start=time(9), end=time(17))

        pay = period_pay(job, [shift], job.check_date(0))

        self.assertEqual((pay.paid_minutes, pay.gross), (0, Money.from_str("2000.00")))

    def test_every_check_is_expected_without_any_shifts(self):
        checks = expected_checks([_job()], [], [], TODAY, date(2027, 3, 1))

        self.assertEqual([c.check_date for c in checks], [
            date(2027, 1, 15), date(2027, 1, 29), date(2027, 2, 12), date(2027, 2, 26),
        ])
        self.assertEqual({c.basis for c in checks}, {Basis.SALARY})
        self.assertEqual(checks[0].paycheck.source, "Office (salary)")

    def test_an_entered_paycheck_replaces_the_expected_salary(self):
        entered = Paycheck(source="Office", check_date=date(2027, 2, 1), amount=Money.from_str("1490"))

        checks = expected_checks([_job()], [], [entered], TODAY, date(2027, 2, 1))

        self.assertEqual([c.check_date for c in checks], [date(2027, 1, 15)])

    def test_the_last_check_covers_only_the_days_up_to_the_last_day(self):
        job = _job(end_date=date(2027, 2, 7))      # 7 of the 15 days from 2/1

        checks = expected_checks([job], [], [], TODAY, date(2027, 12, 1))

        self.assertEqual(checks[-1].check_date, date(2027, 2, 12))
        self.assertEqual(checks[-1].gross, Money.from_str("933.33"))
