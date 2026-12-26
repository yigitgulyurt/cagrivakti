import unittest
from datetime import date
from unittest.mock import patch
from zoneinfo import ZoneInfo

import requests
from flask import Flask

from app.services import PrayerService, UserService
from app.services.locations import WORLD_CITIES, COUNTRY_NAME_MAPPING, world_city


class WorldCitiesTest(unittest.TestCase):
    def test_country_lookup(self):
        self.assertGreaterEqual(len({v.country for v in WORLD_CITIES.values()}), 241)
        for key, city in WORLD_CITIES.items():
            self.assertEqual(world_city(key), city, key)
            self.assertIn(city.country, COUNTRY_NAME_MAPPING)
            self.assertIn(key, UserService.get_sehirler(city.country))
            ZoneInfo(city.zone)
        self.assertEqual(UserService.get_sehirler('XX'), [])
        self.assertEqual(world_city('Astana'), world_city('Nur-Sultan'))

    @patch('app.services.cache')
    @patch('app.services.requests.get')
    def test_coordinate_requests(self, get, cache):
        cache.get.return_value = None
        for name in ('Nur-Sultan', 'Astana', 'Bishkek'):
            city = world_city(name)
            get.return_value.json.return_value = {'data': {
                'date': {'gregorian': {'date': '26-12-2026'}},
                'meta': {'method': {'id': 13}, 'latitude': city.latitude,
                         'longitude': city.longitude, 'timezone': city.zone},
                'timings': dict(Fajr='05:40', Sunrise='07:00', Dhuhr='12:00',
                                Asr='15:00', Maghrib='17:00', Isha='18:30')}}
            result = PrayerService._get_from_aladhan(name, city.country, date(2026, 12, 26))
            self.assertEqual(result['aksam'], '17:00')
            self.assertEqual(get.call_args.kwargs['params'], dict(
                latitude=city.latitude, longitude=city.longitude, method=13, timezonestring=city.zone))

    @patch('app.services.cache')
    @patch('app.services.requests.get')
    def test_outage_cooldown(self, get, cache):
        cache.get.side_effect = [None, True]
        get.side_effect = requests.Timeout()
        with Flask(__name__).app_context():
            for _ in range(2):
                self.assertIsNone(PrayerService._get_from_aladhan('Bishkek', 'KG', date(2026, 12, 26)))
        get.assert_called_once()
        cache.set.assert_called_once_with('aladhan:pause:Bishkek:26-12-2026', True, timeout=60)
