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
        referenced = set()
        for path in (app / "templates").rglob("*.html"):
            html = path.read_text()
            for name in re.findall(r"sprite_url }}#([\w-]+)", html):
                referenced.add(name)
                self.assertIn(name, symbols, str(path))
            self.assertNotIn('xlink:href="#', html)
        self.assertEqual(referenced, set(symbols))

    def test_icon_files_match_manifest_and_favicon(self):
        import json
        static = Path(__file__).parent / "app/static"
        manifest = json.loads((static / "manifest_base.json").read_text())
        images = list(manifest["icons"])
        for shortcut in manifest["shortcuts"]:
            images.extend(shortcut.get("icons", []))
        paths = {item["src"] for item in images}
        worker = (static.parents[1] / "sw.js").read_text()
        for path in paths:
            self.assertIn(path, worker)
        actual = {"/static/" + p.relative_to(static).as_posix()
                  for p in (static / "icons").rglob("*.png")}
        self.assertEqual(actual, paths | {"/static/icons/ios/32.png"})


class PwaAssetTests(unittest.TestCase):
    def setUp(self):
        from app.routes.views import serve_manifest, favicon
        app = Flask("app")
        app.config.update(TESTING=True, APP_VERSION="test")
        app.add_url_rule("/manifest.json", view_func=serve_manifest)
        app.add_url_rule("/favicon.ico", view_func=favicon)
        self.http = app.test_client()

    def test_manifest_city_and_revalidation(self):
        self.http.set_cookie("user_city", "Ankara")
        fallback = self.http.get("/manifest.json")
        self.assertIn("Cookie", fallback.vary)
        self.assertEqual(fallback.json["shortcuts"][0]["url"], "/sehir/Ankara")
        url = "/manifest.json?v=test&city=Izmir"
        response = self.http.get(url)
        self.assertTrue(response.cache_control.private)
        self.assertEqual(response.json["shortcuts"][0]["url"], "/sehir/Izmir")
        headers = {"If-None-Match": response.headers["ETag"]}
        self.assertEqual(self.http.get(url, headers=headers).status_code, 304)
        default = self.http.get("/manifest.json?v=test&city=", headers=headers)
        self.assertEqual(default.json["shortcuts"][0]["url"], "/konum-bul")

    def test_local_favicon(self):
        with self.http.get("/favicon.ico") as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "image/png")
            self.assertTrue(response.data.startswith(b"\x89PNG"))

    def test_font_assets(self):
        folder = Path(__file__).parent / "app/static/fonts"
        names = {
            "Montserrat", "Cinzel", "JetBrainsMono", "CrimsonPro", "Orbitron",
            "Amiri-Regular", "Amiri-Bold", "Rajdhani-Regular", "Rajdhani-SemiBold",
            "Playfair", "Playfair-Italic",
        }
        for name in names:
            self.assertEqual((folder / f"{name}.woff2").read_bytes()[:4], b"wOF2")
            family = name.split("-")[0]
            self.assertTrue((folder / f"{family}-OFL.txt").is_file())

    def test_no_external_fonts(self):
        templates = Path(__file__).parent / "app/templates"
        for path in templates.rglob("*"):
            if path.suffix in {".html", ".css"}:
                self.assertNotRegex(path.read_text(), r"font/cssy|fonts\.(googleapis|gstatic)\.com|https?://[^\s<>]+\.(woff2?|ttf|otf)", str(path))
