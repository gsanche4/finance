import unittest
from datetime import date

from budget_planner.domain.date_range import DateRange


class TestConstruction(unittest.TestCase):
    def test_end_before_start_is_rejected(self):
        with self.assertRaises(ValueError):
            DateRange(date(2026, 11, 2), date(2026, 11, 1))

    def test_an_empty_range_is_allowed(self):
        self.assertFalse(DateRange(date(2026, 11, 1), date(2026, 11, 1)).contains(date(2026, 11, 1)))

    def test_equal_ranges_are_equal(self):
        self.assertEqual(
            DateRange(date(2026, 11, 1), date(2026, 12, 1)),
            DateRange.month(2026, 11),
        )


class TestMonth(unittest.TestCase):
    def test_covers_the_whole_calendar_month(self):
        november = DateRange.month(2026, 11)

        self.assertEqual(november.start, date(2026, 11, 1))
        self.assertEqual(november.end, date(2026, 12, 1))
        self.assertTrue(november.contains(date(2026, 11, 30)))
        self.assertFalse(november.contains(date(2026, 12, 1)))

    def test_december_ends_in_january_of_the_next_year(self):
        self.assertEqual(DateRange.month(2026, 12).end, date(2027, 1, 1))

    def test_february_length_depends_on_leap_years(self):
        self.assertEqual(DateRange.month(2026, 2).end, date(2026, 3, 1))
        self.assertEqual(DateRange.month(2028, 2).end, date(2028, 3, 1))

    def test_month_outside_1_to_12_is_rejected(self):
        for month in [0, 13]:
            with self.subTest(month=month):
                with self.assertRaises(ValueError):
                    DateRange.month(2026, month)


class TestMonthsFrom(unittest.TestCase):
    def test_one_month_from_a_check_date(self):
        window = DateRange.months_from(date(2026, 11, 5), 1)

        self.assertEqual(window, DateRange(date(2026, 11, 5), date(2026, 12, 5)))

    def test_one_month_from_the_31st_ends_on_the_last_day_of_the_short_month(self):
        window = DateRange.months_from(date(2026, 1, 31), 1)

        self.assertEqual(window.end, date(2026, 2, 28))

    def test_several_months(self):
        self.assertEqual(
            DateRange.months_from(date(2026, 11, 1), 3).end, date(2027, 2, 1)
        )


class TestContains(unittest.TestCase):
    def setUp(self):
        self.window = DateRange(date(2026, 11, 5), date(2026, 11, 19))

    def test_start_day_is_inside(self):
        self.assertTrue(self.window.contains(date(2026, 11, 5)))

    def test_end_day_is_outside(self):
        self.assertFalse(self.window.contains(date(2026, 11, 19)))

    def test_day_before_the_end_is_inside(self):
        self.assertTrue(self.window.contains(date(2026, 11, 18)))

    def test_day_before_the_start_is_outside(self):
        self.assertFalse(self.window.contains(date(2026, 11, 4)))

    def test_back_to_back_ranges_never_share_a_day(self):
        first = DateRange(date(2026, 11, 5), date(2026, 11, 19))
        second = DateRange(date(2026, 11, 19), date(2026, 12, 3))

        self.assertFalse(first.contains(date(2026, 11, 19)))
        self.assertTrue(second.contains(date(2026, 11, 19)))


class TestIsCalendarMonth(unittest.TestCase):
    def test_a_month_range_is_a_calendar_month(self):
        self.assertTrue(DateRange.month(2026, 11).is_calendar_month)

    def test_a_month_starting_mid_month_is_not(self):
        self.assertFalse(DateRange.months_from(date(2026, 11, 5), 1).is_calendar_month)

    def test_two_months_starting_on_the_first_is_not(self):
        self.assertFalse(DateRange.months_from(date(2026, 11, 1), 2).is_calendar_month)


class TestDays(unittest.TestCase):
    def test_a_fortnight_is_fourteen_days(self):
        self.assertEqual(DateRange(date(2026, 11, 6), date(2026, 11, 20)).days, 14)

    def test_months_differ_in_length(self):
        self.assertEqual(DateRange.month(2026, 11).days, 30)
        self.assertEqual(DateRange.month(2026, 2).days, 28)
        self.assertEqual(DateRange.month(2028, 2).days, 29)

    def test_an_empty_range_has_no_days(self):
        self.assertEqual(DateRange(date(2026, 11, 6), date(2026, 11, 6)).days, 0)


class TestCalendarMonths(unittest.TestCase):
    def test_a_whole_month_is_one_piece(self):
        november = DateRange.month(2026, 11)

        self.assertEqual(november.calendar_months(), [november])

    def test_a_range_inside_one_month_is_one_piece(self):
        window = DateRange(date(2026, 11, 6), date(2026, 11, 20))

        self.assertEqual(window.calendar_months(), [window])

    def test_a_range_across_a_month_end_is_cut_there(self):
        pieces = DateRange(date(2026, 11, 20), date(2026, 12, 4)).calendar_months()

        self.assertEqual(pieces, [
            DateRange(date(2026, 11, 20), date(2026, 12, 1)),
            DateRange(date(2026, 12, 1), date(2026, 12, 4)),
        ])

    def test_a_range_ending_on_a_first_has_no_empty_last_piece(self):
        pieces = DateRange(date(2026, 11, 20), date(2027, 1, 1)).calendar_months()

        self.assertEqual(pieces[-1], DateRange(date(2026, 12, 1), date(2027, 1, 1)))
        self.assertEqual(len(pieces), 2)

    def test_the_year_rolls_over(self):
        pieces = DateRange(date(2026, 12, 15), date(2027, 1, 15)).calendar_months()

        self.assertEqual(pieces, [
            DateRange(date(2026, 12, 15), date(2027, 1, 1)),
            DateRange(date(2027, 1, 1), date(2027, 1, 15)),
        ])

    def test_pieces_cover_every_day_exactly_once(self):
        whole = DateRange(date(2026, 1, 31), date(2028, 3, 5))

        pieces = whole.calendar_months()

        self.assertEqual(sum(piece.days for piece in pieces), whole.days)
        for before, after in zip(pieces, pieces[1:]):
            self.assertEqual(before.end, after.start)

    def test_an_empty_range_has_no_pieces(self):
        self.assertEqual(DateRange(date(2026, 11, 6), date(2026, 11, 6)).calendar_months(), [])


if __name__ == "__main__":
    unittest.main()
