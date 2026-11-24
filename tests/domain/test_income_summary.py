import unittest
from datetime import date

from budget_planner.domain.income_summary import (
    known_sources,
    paychecks_in_year,
    summarize_by_source,
    summarize_income,
    years_with_paychecks,
)
from budget_planner.domain.money import Money
from budget_planner.domain.paycheck import Paycheck


def _check(day, amount="800.00", federal="", state=""):
    return Paycheck(
        source="Cafe", check_date=day, amount=Money.from_str(amount),
        federal_tax=Money.from_str(federal) if federal else Money.zero(),
        state_tax=Money.from_str(state) if state else Money.zero(),
    )


class TestPaycheckTaxes(unittest.TestCase):
    def test_taxes_default_to_zero_and_before_tax_equals_take_home(self):
        check = _check(date(2026, 1, 2))

        self.assertEqual(check.before_tax, Money.from_str("800.00"))

    def test_before_tax_adds_both_taxes_back_to_take_home(self):
        check = _check(date(2026, 1, 2), federal="70.00", state="25.50")

        self.assertEqual(check.before_tax, Money.from_str("895.50"))

    def test_entered_gross_wins_over_take_home_plus_taxes(self):
        check = Paycheck(source="Cafe", check_date=date(2026, 1, 2), amount=Money.from_str("800.00"),
                         federal_tax=Money.from_str("70.00"), gross=Money.from_str("1000.00"))

        self.assertEqual(check.before_tax, Money.from_str("1000.00"))

    def test_other_deductions_fill_the_gap_so_the_parts_add_up_to_gross(self):
        check = Paycheck(source="Cafe", check_date=date(2026, 1, 2), amount=Money.from_str("800.00"),
                         federal_tax=Money.from_str("70.00"), state_tax=Money.from_str("20.00"),
                         gross=Money.from_str("1000.00"))

        self.assertEqual(check.other_deductions, Money.from_str("110.00"))

    def test_other_deductions_are_zero_without_gross(self):
        self.assertEqual(_check(date(2026, 1, 2), federal="70.00").other_deductions, Money.zero())

    def test_gross_below_take_home_plus_taxes_is_refused(self):
        with self.assertRaises(ValueError):
            Paycheck(source="Cafe", check_date=date(2026, 1, 2), amount=Money.from_str("800.00"),
                     federal_tax=Money.from_str("70.00"), gross=Money.from_str("850.00"))

    def test_a_negative_tax_is_refused(self):
        with self.assertRaises(ValueError):
            _check(date(2026, 1, 2), federal="-1.00")


class TestSummarizeIncome(unittest.TestCase):
    def test_it_adds_up_each_column(self):
        summary = summarize_income([
            _check(date(2026, 1, 2), "800.00", "70.00", "25.00"),
            _check(date(2026, 1, 16), "700.00", "60.00", ""),
        ])

        self.assertEqual(summary.count, 2)
        self.assertEqual(summary.take_home, Money.from_str("1500.00"))
        self.assertEqual(summary.federal_tax, Money.from_str("130.00"))
        self.assertEqual(summary.state_tax, Money.from_str("25.00"))
        self.assertEqual(summary.before_tax, Money.from_str("1655.00"))
        self.assertEqual(summary.other_deductions, Money.zero())

    def test_nothing_entered_sums_to_zero(self):
        self.assertEqual(summarize_income([]).before_tax, Money.zero())


class TestYears(unittest.TestCase):
    def test_only_paychecks_of_that_calendar_year_are_kept(self):
        a, b = _check(date(2025, 12, 31)), _check(date(2026, 1, 1))

        self.assertEqual(paychecks_in_year([a, b], 2026), [b])

    def test_years_are_newest_first_and_always_include_this_year(self):
        years = years_with_paychecks([_check(date(2024, 5, 1))], date(2026, 11, 13))

        self.assertEqual(years, [2026, 2024])


class TestBySource(unittest.TestCase):
    def test_sources_are_grouped_ignoring_capitals_and_shown_as_the_newest_spelling(self):
        old = Paycheck(source="cafe", check_date=date(2026, 1, 2), amount=Money.from_str("100.00"))
        new = Paycheck(source="Cafe", check_date=date(2026, 1, 16), amount=Money.from_str("200.00"))

        [row] = summarize_by_source([old, new])

        self.assertEqual(row.source, "Cafe")
        self.assertEqual(row.totals.take_home, Money.from_str("300.00"))
        self.assertEqual(row.totals.count, 2)

    def test_the_biggest_gross_comes_first(self):
        small = _check(date(2026, 1, 2), "100.00")
        small.source = "Small"
        big = _check(date(2026, 1, 3), "900.00")

        self.assertEqual([r.source for r in summarize_by_source([small, big])], ["Cafe", "Small"])

    def test_known_sources_lists_each_once_a_to_z(self):
        a, b, c = _check(date(2026, 1, 2)), _check(date(2026, 1, 3)), _check(date(2026, 1, 4))
        a.source, b.source, c.source = "zed", "Alpha", "ZED"

        self.assertEqual(known_sources([a, b, c]), ["Alpha", "ZED"])
