import unittest
from datetime import date, time
from decimal import Decimal

from budget_planner.domain.date_range import DateRange
from budget_planner.domain.job import Job
from budget_planner.domain.money import Money
from budget_planner.domain.shift import Shift
from budget_planner.domain.wages import (
    gross_pay,
    period_pay,
    shifts_in_period,
    take_home_pay,
)


def _job(**overrides) -> Job:
    fields = {
        "name": "Cafe",
        "hourly_rate": Money.from_str("18.50"),
        "first_check_date": date(2026, 10, 23),
    }
    fields.update(overrides)
    return Job(**fields)


def _shift(job, day, **overrides) -> Shift:
    fields = {"start": time(9, 0), "end": time(17, 0), "meal_minutes": 30}
    fields.update(overrides)
    return Shift(job_id=job.id, day=day, **fields)


class TestGrossAndTakeHome(unittest.TestCase):
    def test_gross_is_rate_times_hours(self):
        self.assertEqual(gross_pay(_job(), 450), Money.from_str("138.75"))

    def test_gross_rounds_to_the_cent_half_up(self):
        job = _job(hourly_rate=Money.from_str("10.00"))
        self.assertEqual(gross_pay(job, 1), Money.from_str("0.17"))  # 0.1666...
        self.assertEqual(gross_pay(job, 3), Money.from_str("0.50"))

    def test_no_minutes_is_zero(self):
        self.assertEqual(gross_pay(_job(), 0), Money.zero())

    def test_take_home_with_ten_percent_tax_keeps_ninety(self):
        job = _job(tax_percent=Decimal("10"))
        self.assertEqual(take_home_pay(job, Money.from_str("1000.00")), Money.from_str("900.00"))

    def test_take_home_with_no_tax_is_the_gross(self):
        self.assertEqual(take_home_pay(_job(), Money.from_str("123.45")), Money.from_str("123.45"))

    def test_take_home_rounds_to_the_cent(self):
        job = _job(tax_percent=Decimal("10"))
        self.assertEqual(take_home_pay(job, Money.from_str("0.05")), Money.from_str("0.05"))
        self.assertEqual(take_home_pay(job, Money.from_str("0.06")), Money.from_str("0.05"))


class TestShiftsInPeriod(unittest.TestCase):
    def test_only_this_jobs_shifts_inside_the_range_in_time_order(self):
        job, other = _job(), _job(name="Other")
        late = _shift(job, date(2026, 11, 3))
        early = _shift(job, date(2026, 11, 2))
        outside = _shift(job, date(2026, 11, 15))
        elsewhere = _shift(other, date(2026, 11, 2))

        found = shifts_in_period(
            job,
            [late, outside, elsewhere, early],
            DateRange(date(2026, 11, 1), date(2026, 11, 15)),
        )

        self.assertEqual(found, [early, late])


class TestPeriodPay(unittest.TestCase):
    def test_sums_the_shifts_of_the_period_a_check_pays_for(self):
        job = _job(tax_percent=Decimal("10"))
        shifts = [_shift(job, date(2026, 11, day)) for day in (2, 3, 4, 5, 9, 10, 11, 12)]

        result = period_pay(job, shifts, date(2026, 11, 20))

        self.assertEqual(result.paid_hours, Decimal("60"))
        self.assertEqual(result.gross, Money.from_str("1110.00"))
        self.assertEqual(result.take_home, Money.from_str("999.00"))
        self.assertEqual(result.date_range, DateRange(date(2026, 11, 1), date(2026, 11, 15)))

    def test_actual_times_change_the_pay(self):
        job = _job()
        shifts = [
            _shift(job, date(2026, 11, 2)),
            _shift(job, date(2026, 11, 3), actual_end=time(15, 0)),
            _shift(job, date(2026, 11, 4), actual_end=time(17, 30)),
        ]

        result = period_pay(job, shifts, date(2026, 11, 20))

        self.assertEqual(result.paid_hours, Decimal("21"))
        self.assertEqual(result.gross, Money.from_str("388.50"))

    def test_a_shift_on_the_first_day_of_the_next_period_is_not_counted(self):
        job = _job()
        result = period_pay(job, [_shift(job, date(2026, 11, 15))], date(2026, 11, 20))
        self.assertEqual(result.shifts, ())
        self.assertEqual(result.gross, Money.zero())

    def test_a_period_with_no_shifts_pays_zero(self):
        result = period_pay(_job(), [], date(2026, 11, 20))
        self.assertEqual(result.paid_minutes, 0)
        self.assertEqual(result.take_home, Money.zero())
