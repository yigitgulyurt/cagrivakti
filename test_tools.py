from datetime import date, datetime, timezone
import unittest

from flask import Flask

from app.extensions import db
from app.models import EzanVakti
from app.services.city_cards import REGIONS, INTERNATIONAL
from app.services.iftar_map import POINTS, PROVINCES, sunset_rows


class IftarMapTests(unittest.TestCase):
    def test_catalog(self):
        provinces = {city for region in REGIONS.values() for city in region}
        self.assertEqual(provinces, set(PROVINCES))
        self.assertEqual(provinces.union(INTERNATIONAL), set(POINTS))
        for _, _, lat, lon in POINTS.values():
            self.assertTrue(-90 <= lat <= 90 and -180 <= lon <= 180)

    def test_local_day_and_missing_times(self):
        app = Flask(__name__)
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        db.init_app(app)
        with app.app_context():
            EzanVakti.__table__.create(db.engine)
            for city, day, value in [('New-York', 7, '17:12'), ('New-York', 8, '17:13'),
                                     ('Ankara', 8, '18:22'), ('Izmir', 8, '25:88')]:
                code, zone, *_ = POINTS[city]
                db.session.add(EzanVakti(sehir=city, country_code=code, timezone=zone,
                                         tarih=date(2027, 2, day), aksam=value))
            db.session.commit()
            rows = sunset_rows(datetime(2027, 2, 8, 1, tzinfo=timezone.utc))
            self.assertEqual([(r['key'], r['date'], r['time'], r['ramadan']) for r in rows],
                             [('New-York', '07.02', '17:12', False), ('Ankara', '08.02', '18:22', True)])
            self.assertEqual(rows[1]['at'], datetime(2027, 2, 8, 15, 22, tzinfo=timezone.utc).timestamp()*1000)
