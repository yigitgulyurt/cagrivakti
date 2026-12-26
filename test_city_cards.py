import json
from datetime import date, datetime, timezone
from pathlib import Path
import unittest

from flask import Flask
from sqlalchemy import event

from app.extensions import db
from app.models import EzanVakti
from app.services.locations import DISTRICTS, DISTRICT_PARENT, calendar_location, normalize_city_name
from app.services.city_cards import REGIONS, INTERNATIONAL, COUNTRIES, card_times


class CityCardsTests(unittest.TestCase):
    def test_groups_cover_all_cities_once(self):
        cities = [name for region in REGIONS.values() for name in region]
        self.assertEqual(len(cities), 81)
        self.assertTrue(set(DISTRICT_PARENT.values()) <= set(cities))
        self.assertTrue(set(cities).isdisjoint(DISTRICT_PARENT))
        cities.extend(DISTRICT_PARENT)
        self.assertEqual(set(cities), {c for c, code in COUNTRIES.items() if code == "TR"})
        self.assertCountEqual(cities + INTERNATIONAL, COUNTRIES.keys())

    def test_district_aliases(self):
        for alias in ("İskilip", "İskilip (Çorum)", "çorum iskilip", "Corum Iskilip"):
            self.assertEqual(normalize_city_name(alias), "Iskilip")
        self.assertEqual(DISTRICT_PARENT["Iskilip"], "Corum")

    def test_ankara_districts(self):
        self.assertEqual(len(DISTRICTS["Ankara"]), 25)
        self.assertEqual(normalize_city_name("Ankara Çankaya"), "Cankaya")
        self.assertEqual(calendar_location("Cankaya"), "Ankara")
        self.assertEqual(calendar_location("Polatli"), "Polatli")

    def test_local_dates_and_next_imsak_in_one_query(self):
        app = Flask(__name__)
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
        db.init_app(app)
        with app.app_context():
            EzanVakti.__table__.create(db.engine)
            for city, zone, day, imsak in [
                ("New-York", "America/New_York", 1, "05:01"),
                ("New-York", "America/New_York", 2, "05:02"),
                ("Kiev", "Europe/Kiev", 2, "06:00"),
                ("Ankara", "Europe/Istanbul", 2, "06:10"),
            ]:
                db.session.add(EzanVakti(sehir=city, country_code=COUNTRIES[city],
                                         timezone=zone, tarih=date(2026, 1, day),
                                         imsak=imsak, aksam="17:20", yatsi="19:00"))
            db.session.commit()
            queries = []
            event.listen(db.engine, "before_cursor_execute", lambda *args: queries.append(args[2]))
            cards = card_times(datetime(2026, 1, 2, 1, tzinfo=timezone.utc))
            self.assertEqual(len(queries), 1)
            self.assertEqual(cards["New-York"], ("05:02", "17:20", True))
            self.assertEqual(cards["Kiev"], ("06:00", "17:20", False))
            self.assertEqual(cards["Cankaya"], cards["Ankara"])
            self.assertNotIn("Polatli", cards)
            self.assertEqual(cards["Ankara"], ("06:10", "17:20", False))

    def test_manifest_icons(self):
        root = Path(__file__).parent / "app"
        icons = json.loads((root / "static/manifest_base.json").read_text())["icons"]
        self.assertEqual({i["sizes"] for i in icons}, {"150x150", "180x180", "192x192", "512x512"})
        expected = {
            "any": {"150x150", "180x180", "192x192", "512x512"},
            "maskable": {"512x512"},
            "monochrome": {"192x192", "512x512"},
        }
        self.assertCountEqual(
            [(i["purpose"], i["sizes"]) for i in icons],
            [(purpose, size) for purpose, sizes in expected.items() for size in sizes],
        )
        for icon in icons:
            self.assertTrue((root / icon["src"].partition("?")[0].lstrip("/")).is_file())
