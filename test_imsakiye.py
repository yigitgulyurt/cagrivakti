import unittest
from datetime import date, timedelta
from app.services.imsakiye import download_period, complete_schedule, TIMES
from app.services.ramadan_service import RamadanService


class PrintableCalendarTests(unittest.TestCase):
    def test_season_boundaries(self):
        start, end = date(2027, 2, 8), date(2027, 3, 8)
        self.assertIsNone(download_period(date(2026, 11, 30)))
        for day in (date(2026, 12, 1), date(2027, 1, 1), start, end):
            self.assertEqual(download_period(day), (start, end))
        self.assertIsNone(download_period(end + timedelta(days=1)))
        self.assertEqual(download_period(date(2027, 12, 1)), RamadanService.ramadan_for_year(2028))

    def test_year_crossing(self):
        period = download_period(date(2030, 12, 1))
        self.assertEqual(period, download_period(date(2031, 1, 1)))
        self.assertEqual(period[0].year, 2030)
        self.assertEqual(period[1].year, 2031)

    def test_incomplete_calendar(self):
        start, end = RamadanService.ramadan_for_year(2027)
        rows = [dict(tarih=(start+timedelta(days=i)).isoformat(), **dict.fromkeys(TIMES, '06:10'))
                for i in range((end-start).days+1)]
        self.assertTrue(complete_schedule(rows, start, end))
        self.assertFalse(complete_schedule(rows[:-1], start, end))
        self.assertFalse(complete_schedule(rows[::-1], start, end))
        rows[0]['aksam'] = '--:--'
        self.assertFalse(complete_schedule(rows, start, end))
