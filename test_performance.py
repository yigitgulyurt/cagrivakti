import re
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree

from flask import Flask
from redis.exceptions import ConnectionError

from app.routes.api import api_bp
from app.services import PrayerService
from app.services.year_cache import YearCache


class YearCacheTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True, APP_VERSION="test")
        app.register_blueprint(api_bp, url_prefix="/api")
        self.cache = YearCache("redis://localhost")
        self.cache.client = Mock()
        self.cache.client.get.return_value = None
        app.extensions["year_cache"] = self.cache
        self.http = app.test_client()
        self.url = "/api/cagri_vakitleri?sehir=Ankara&yil=2024&tip=yillik"

    @patch.object(PrayerService, "get_vakitler_range", return_value=[{}] * 366)
    def test_reuse_complete_leap_year(self, query):
        first = self.http.get(self.url)
        self.assertEqual(first.status_code, 200)
        key = "cv:year:test:TR:Ankara:2024"
        self.cache.client.setex.assert_called_once_with(key, 300, first.data)
        self.cache.client.get.return_value = first.data
        second = self.http.get(self.url)
        self.assertEqual(second.json, first.json)
        self.assertEqual(second.mimetype, "application/json")
        self.cache.client.get.assert_called_with(key)
        query.assert_called_once()

    @patch.object(PrayerService, "get_vakitler_range", return_value=[{}] * 365)
    def test_incomplete_leap_year(self, query):
        self.assertEqual(self.http.get(self.url).status_code, 200)
        self.cache.client.setex.assert_not_called()

    @patch.object(PrayerService, "get_vakitler_range", return_value=[{}] * 366)
    def test_redis_unavailable(self, query):
        self.cache.client.get.side_effect = ConnectionError()
        for _ in range(2):
            self.assertEqual(len(self.http.get(self.url).json["data"]["vakitler"]), 366)
        self.cache.client.get.assert_called_once()
        self.cache.client.setex.assert_not_called()
        self.assertEqual(query.call_count, 2)


class FrontendTests(unittest.TestCase):
    def test_sprite_references(self):
        app = Path(__file__).parent / "app"
        svg = ElementTree.parse(app / "static/icons/sprite.svg")
        symbols = [node.attrib["id"] for node in svg.getroot()]
        self.assertEqual(len(set(symbols)), len(symbols))
        for path in (app / "templates").rglob("*.html"):
            html = path.read_text()
            for name in re.findall(r"sprite_url }}#([\w-]+)", html):
                self.assertIn(name, symbols, str(path))
            self.assertNotIn('xlink:href="#', html)
