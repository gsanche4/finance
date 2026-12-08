import unittest
from datetime import date
from decimal import Decimal

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.pay_calendar import PayFrequency
from budget_planner.domain.payment_frequency import PaymentFrequency


def _job(**overrides) -> Job:
    fields = {
        "name": "Cafe",
        "hourly_rate": Money.from_str("18.50"),
        "first_check_date": date(2026, 10, 23),  # a Friday
    }
    fields.update(overrides)
    return Job(**fields)


class TestJobValidation(unittest.TestCase):
    def test_blank_name_is_rejected(self):
        with self.assertRaises(ValueError):
            _job(name="  ")

    def test_name_is_trimmed(self):
        self.assertEqual(_job(name="  Cafe ").name, "Cafe")

    def test_rate_must_be_above_zero(self):
        with self.assertRaises(ValueError):
            _job(hourly_rate=Money.zero())

    def test_an_expense_frequency_is_not_a_way_to_pay_a_job(self):
        for frequency in (PaymentFrequency.MONTHLY, PaymentFrequency.WEEKLY):
            with self.subTest(frequency=frequency):
                with self.assertRaises(ValueError):
                    _job(frequency=frequency)

    def test_days_to_check_must_fit_inside_one_pay_period(self):
        with self.assertRaises(ValueError):
            _job(days_from_period_end_to_check=14)
        with self.assertRaises(ValueError):
            _job(days_from_period_end_to_check=-1)

    def test_tax_percent_must_be_from_zero_to_under_one_hundred(self):
        _job(tax_percent=Decimal("0"))
        _job(tax_percent=Decimal("99.5"))
        for bad in ("-1", "100"):
            with self.subTest(tax=bad):
                with self.assertRaises(ValueError):
                    _job(tax_percent=Decimal(bad))

    def test_take_home_percent_is_what_tax_leaves(self):
        self.assertEqual(_job(tax_percent=Decimal("10")).take_home_percent, Decimal("90"))

    def test_negative_meal_minutes_are_rejected(self):
        with self.assertRaises(ValueError):
            _job(unpaid_meal_minutes=-5)

    def test_estimated_hours_are_blank_by_default(self):
        self.assertIsNone(_job().estimated_hours)

    def test_estimated_hours_must_be_above_zero_and_fit_in_a_pay_period(self):
        _job(estimated_hours=Decimal("62.5"))
        _job(estimated_hours=Decimal("336"))                 # 14 days x 24 h
        for bad in ("0", "-5", "337"):
            with self.subTest(hours=bad):
                with self.assertRaises(ValueError):
                    _job(estimated_hours=Decimal(bad))

    def test_a_weekly_job_has_a_smaller_limit(self):
        with self.assertRaises(ValueError):
            _job(frequency=PayFrequency.WEEKLY, estimated_hours=Decimal("169"))

    def test_same_id_means_same_job_even_when_edited(self):
        job = _job()
        self.assertEqual(job, _job(id=job.id, name="Renamed"))


class TestCheckDates(unittest.TestCase):
    def test_biweekly_checks_are_fourteen_days_apart(self):
        job = _job()
        self.assertEqual(job.check_date(0), date(2026, 10, 23))
        self.assertEqual(job.check_date(1), date(2026, 11, 6))
        self.assertEqual(job.check_date(2), date(2026, 11, 20))

    def test_weekly_checks_are_seven_days_apart(self):
        job = _job(frequency=PayFrequency.WEEKLY)
        self.assertEqual(job.check_date(1), date(2026, 10, 30))

    def test_check_dates_between_lists_those_inside_the_range(self):
        job = _job()
        found = job.check_dates_between(DateRange(date(2026, 11, 1), date(2026, 12, 5)))
        self.assertEqual(found, [date(2026, 11, 6), date(2026, 11, 20), date(2026, 12, 4)])

    def test_range_end_day_is_not_included(self):
        job = _job()
        found = job.check_dates_between(DateRange(date(2026, 11, 1), date(2026, 11, 20)))
        self.assertEqual(found, [date(2026, 11, 6)])

    def test_nothing_before_the_first_check_date(self):
        job = _job()
        found = job.check_dates_between(DateRange(date(2026, 1, 1), date(2026, 10, 23)))
        self.assertEqual(found, [])

    def test_range_starting_long_before_the_first_check_still_finds_them(self):
        job = _job()
        found = job.check_dates_between(DateRange(date(2025, 1, 1), date(2026, 11, 7)))
        self.assertEqual(found, [date(2026, 10, 23), date(2026, 11, 6)])


class TestPayPeriod(unittest.TestCase):
    def test_a_friday_check_pays_the_two_weeks_ending_the_saturday_before(self):
        period = _job().pay_period(date(2026, 11, 20))

        self.assertEqual(period, DateRange(date(2026, 11, 1), date(2026, 11, 15)))
        self.assertEqual(period.start.strftime("%A"), "Sunday")
        self.assertEqual(period.days, 14)

    def test_consecutive_periods_touch_without_overlapping(self):
        job = _job()
        self.assertEqual(
            job.pay_period(job.check_date(1)).end, job.pay_period(job.check_date(2)).start
        )

    def test_a_weekly_period_is_seven_days(self):
        job = _job(frequency=PayFrequency.WEEKLY)
        self.assertEqual(job.pay_period(job.check_date(0)).days, 7)

    def test_the_lag_moves_the_period(self):
        job = _job(days_from_period_end_to_check=5)  # period ends Sunday
        self.assertEqual(job.pay_period(date(2026, 11, 20)).end, date(2026, 11, 16))


class TestCheckDateFor(unittest.TestCase):
    def test_every_day_of_a_period_maps_to_that_periods_check(self):
        job = _job()
        for day in (date(2026, 11, 1), date(2026, 11, 8), date(2026, 11, 14)):
            with self.subTest(day=day):
                self.assertEqual(job.check_date_for(day), date(2026, 11, 20))

    def test_the_first_day_of_the_next_period_belongs_to_the_next_check(self):
        self.assertEqual(_job().check_date_for(date(2026, 11, 15)), date(2026, 12, 4))

    def test_a_day_in_the_first_period_maps_to_the_first_check(self):
        self.assertEqual(_job().check_date_for(date(2026, 10, 4)), date(2026, 10, 23))

    def test_a_day_before_the_first_period_has_no_check(self):
        self.assertIsNone(_job().check_date_for(date(2026, 10, 3)))

    def test_check_date_for_agrees_with_pay_period(self):
        job = _job()
        for n in range(5):
            period = job.pay_period(job.check_date(n))
            with self.subTest(n=n):
                self.assertEqual(job.check_date_for(period.start), job.check_date(n))
                self.assertEqual(
                    job.check_date_for(date.fromordinal(period.end.toordinal() - 1)),
                    job.check_date(n),
                )
