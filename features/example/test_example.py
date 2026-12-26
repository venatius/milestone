import unittest
from make import planned_days


class Example(unittest.TestCase):
    def test_days_are_counted(self):
        self.assertEqual(planned_days(dict(start='2026-01-01', due='2026-01-31')), 30)

    def test_a_missing_date_is_not_guessed(self):
        self.assertIsNone(planned_days(dict(start='', due='2026-01-31')))

    def test_dates_the_wrong_way_round_are_not_used(self):
        self.assertIsNone(planned_days(dict(start='2026-02-01', due='2026-01-31')))


if __name__ == '__main__': unittest.main()
