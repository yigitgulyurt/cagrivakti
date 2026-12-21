import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from flask import Flask

from app.extensions import cache, db
from app.models import DailyContent
from app.routes.api import api_bp
from app.services import DiniGunlerService, PrayerService, RamadanService, get_daily_content


class CalendarTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True, CACHE_TYPE="SimpleCache",
                          SQLALCHEMY_DATABASE_URI="sqlite:///:memory:")
        db.init_app(app)
        cache.init_app(app)
        app.register_blueprint(api_bp, url_prefix="/api")
        context = app.app_context()
        context.push()
        self.addCleanup(context.pop)
        DailyContent.__table__.create(db.engine)
        self.client = app.test_client()

    def test_round_trip(self):
        day = date(2024, 1, 12)
        while day < date(2028, 12, 17):
            hijri = RamadanService.gregorian_to_hijri(day)
            self.assertEqual(RamadanService.hijri_to_gregorian(*hijri), day)
            self.assertTrue(1 <= hijri[2] <= 30)
            day += timedelta(days=1)

    def test_thirty_day_ramadan(self):
        self.assertEqual(RamadanService.ramadan_for_year(2024),
                         (date(2024, 3, 11), date(2024, 4, 9)))
        info = RamadanService.get_ramadan_info(date(2024, 4, 9))
        self.assertEqual(info["current_day"], 30)
        self.assertEqual(info["total_days"], 30)

    def test_ramadan_boundaries(self):
        info = RamadanService.get_ramadan_info
        self.assertEqual(info(date(2026, 2, 18))["days_to_start"], 1)
        self.assertEqual(info(date(2026, 2, 19))["current_day"], 1)
        self.assertTrue(info(date(2026, 3, 16))["is_laylat_al_qadr_day"])
        last = info(date(2026, 3, 19))
        self.assertEqual(last["current_day"], 29)
        self.assertEqual(last["total_days"], 29)
        self.assertEqual(last["days_remaining"], 0)
        after = info(date(2026, 3, 20))
        self.assertEqual(after["status"], "finished")
        self.assertEqual(after["next_ramadan_date"], date(2027, 2, 8))

    def test_religious_days(self):
        events = DiniGunlerService.get_dini_gunler(date(2026, 1, 1))
        dates = {e["ad"]: e["tarih"].isoformat() for e in events}
        self.assertEqual(dates, {
            "Miraç Kandili": "2026-01-15", "Berat Kandili": "2026-02-02",
            "Ramazan Başlangıcı": "2026-02-19", "Kadir Gecesi": "2026-03-16",
            "Ramazan Bayramı": "2026-03-20", "Arefe (Kurban)": "2026-05-26",
            "Kurban Bayramı": "2026-05-27", "Hicri Yılbaşı": "2026-06-16",
            "Aşure Günü": "2026-06-25", "Mevlid Kandili": "2026-08-24",
            "Üç Ayların Başlangıcı": "2026-12-10", "Regaip Kandili": "2026-12-10",
        })

    @patch.object(PrayerService, "get_vakitler_range", return_value=[])
    def test_empty_imsakiye(self, query):
        response = self.client.get("/api/cagri_vakitleri?sehir=Berlin&ulke=DE&ramazan=true&yil=2027")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json["durum"], "hata")

    def test_fasting_window_2027(self):
        window = RamadanService.fasting_window
        self.assertEqual(window(date(2027,2,7)), dict(day=0,total=0,tomorrow=True))
        self.assertEqual(window(date(2027,2,8)), dict(day=1,total=29,tomorrow=True))
        self.assertEqual(window(date(2027,3,5))['day'],26)
        self.assertEqual(window(date(2027,3,8)), dict(day=29,total=29,tomorrow=False))
        self.assertEqual(window(date(2027,3,9)), dict(day=0,total=0,tomorrow=False))

    @patch.object(PrayerService, "get_vakitler_range")
    def test_imsakiye(self, query):
        query.return_value = [dict(tarih=(date(2026,2,19)+timedelta(i)).isoformat(),
                                   imsak="06:12", gunes="07:30", ogle="13:00",
                                   ikindi="16:00", aksam="18:31", yatsi="19:49") for i in range(29)]
        response = self.client.get("/api/cagri_vakitleri?sehir=Ankara&ramazan=true&yil=2026")
        self.assertEqual(response.status_code, 200)
        data = response.json["data"]
        self.assertEqual(data["start_date"], "2026-02-19")
        self.assertEqual(data["end_date"], "2026-03-19")
        query.assert_called_once_with("Ankara", "TR", date(2026, 2, 19), date(2026, 3, 19))

    def test_city_clock_inputs(self):
        url = "/api/sehir/suanki_zaman"
        for city in (None, "", "   ", "Ankara!", "xyzunknown"):
            with self.subTest(city=city):
                response = self.client.get(url, query_string={"sehir": city})
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json)
        self.assertEqual(self.client.get(url+"?sehir=İstanbul").json["sehir"], "Istanbul")
        self.assertEqual(self.client.get(url+"?sehir=london").json["timezone"], "Europe/London")

    @patch("app.routes.api.datetime")
    def test_city_clock(self, clock):
        clock.now.side_effect = [datetime(2026, 1, 1, 23, 59, 59), datetime(2026, 1, 2)]
        url = "/api/sehir/suanki_zaman?sehir=Ankara"
        self.assertEqual(self.client.get(url).json["saat"], "23:59:59")
        response = self.client.get(url)
        self.assertEqual(response.json["saat"], "00:00:00")
        self.assertTrue(response.cache_control.no_store)

    @patch("app.services.content.get_current_date")
    def test_daily_content(self, clock):
        db.session.add_all([DailyContent(content_type="soz", text=t) for t in ("A", "B")])
        db.session.commit()
        clock.return_value = datetime(2026, 1, 1, 23, 59)
        first = self.client.get("/api/daily_content").json
        self.assertIn(first["text"], ("A", "B"))
        cache.clear()
        self.assertEqual(get_daily_content(), first)
        clock.return_value = datetime(2026, 1, 2)
        self.assertNotEqual(self.client.get("/api/daily_content").json, first)


if __name__ == "__main__":
    unittest.main()
