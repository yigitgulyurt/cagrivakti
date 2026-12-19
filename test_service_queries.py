import unittest
from datetime import date, datetime

from flask import Flask

from app.extensions import db
from app.models import EzanVakti, Guide
from app.services import (
    PrayerService, find_closest_city, get_country_for_city, get_guide_summaries,
    get_guides, normalize_city_name,
)


class ServiceQueryTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite:///:memory:")
        db.init_app(app)
        context = app.app_context()
        context.push()
        self.addCleanup(context.pop)
        Guide.__table__.create(db.engine)
        EzanVakti.__table__.create(db.engine)

    def test_home_cards(self):
        for i in range(1, 6):
            db.session.add(Guide(slug=str(i), title=str(i), content="Metin",
                                 is_active=i != 5, updated_at=datetime(2026, 1, i)))
        db.session.commit()
        cards = get_guide_summaries(limit=3)
        self.assertEqual([card["slug"] for card in cards], ["4", "3", "2"])
        self.assertEqual(len(get_guide_summaries()), 4)
        for card, article in zip(cards, get_guides()):
            self.assertNotIn("content", card)
            self.assertEqual(card, {key: article[key] for key in
                                   ("slug", "title", "category", "description", "last_updated")})

    def test_range_preserves_fields_and_order(self):
        for city, day in [("Ankara", 3), ("Ankara", 2), ("Ankara", 1), ("Izmir", 2)]:
            db.session.add(EzanVakti(sehir=city, country_code="TR", tarih=date(2026, 1, day),
                                     imsak="05:01", gunes="06:02", ogle="12:03",
                                     ikindi="15:04", aksam="18:05", yatsi="19:06"))
        db.session.commit()
        rows = PrayerService.get_vakitler_range("Ankara", "TR", date(2026, 1, 2), date(2026, 1, 3))
        self.assertEqual(rows, [
            {"tarih": day, "imsak": "05:01", "gunes": "06:02", "ogle": "12:03",
             "ikindi": "15:04", "aksam": "18:05", "yatsi": "19:06"}
            for day in ("2026-01-02", "2026-01-03")
        ])

    def test_city_search(self):
        self.assertEqual(normalize_city_name("Ankraa"), "Ankara")
        self.assertEqual(find_closest_city("Şişli", ["Sisli"], 0), "Sisli")
        self.assertEqual(find_closest_city("ab", ["abc", "abd"]), "abc")
        self.assertIsNone(find_closest_city("a", ["Ankara"]))
        self.assertEqual(get_country_for_city("Berlin"), "DE")
        self.assertEqual(get_country_for_city("Ankara"), "TR")
