import unittest

from budget_planner.storage.csv_io import parse_required_date


class TestRequiredDate(unittest.TestCase):
    def test_a_blank_date_says_it_must_not_be_blank(self):
        with self.assertRaisesRegex(ValueError, "must not be blank"):
            parse_required_date("")


if __name__ == "__main__":
    unittest.main()
