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


class PrayerAtlasTests(unittest.TestCase):
    def test_transition_to_next_day_and_sunrise_exclusion(self):
        from app.services.iftar_map import prayer_rows
        app = Flask(__name__)
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        db.init_app(app)
        with app.app_context():
            EzanVakti.__table__.create(db.engine)
            db.session.add_all([
                EzanVakti(sehir='Ankara', country_code='TR', tarih=date(2027,2,8), yatsi='19:00'),
                EzanVakti(sehir='Ankara', country_code='TR', tarih=date(2027,2,9),
                          imsak='06:10', gunes='07:40', ogle='13:05')
            ])
            db.session.commit()
            def at(day, hour, minute):
                return prayer_rows(datetime(2027,2,day,hour,minute,tzinfo=timezone.utc))[0]
            self.assertEqual(at(8,16,4)['prayer'], 'Yatsı')
            self.assertEqual(at(8,16,5)['prayer'], 'İmsak')
            self.assertEqual(at(8,21,5)['date'], '09.02')
            self.assertEqual(at(9,4,40)['prayer'], 'Öğle')

    def test_names(self):
        from app.services.esma import NAMES
        self.assertEqual(len({name for name, _ in NAMES}), 99)
        self.assertTrue(all(meaning for _, meaning in NAMES))


class SkyConditionsTests(unittest.TestCase):
    def test_sunset_anchors_use_city_timezone(self):
        from app.services.sky_conditions import sunset_anchors
        app = Flask(__name__)
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        db.init_app(app)
        with app.app_context():
            EzanVakti.__table__.create(db.engine)
            for d, value in [(8, '18:22'), (9, '18:23'), (10, '25:88')]:
                db.session.add(EzanVakti(sehir='Ankara', country_code='TR',
                                         tarih=date(2027,2,d), aksam=value))
            db.session.commit()
            anchors=sunset_anchors('Ankara',datetime(2027,2,8,22,tzinfo=timezone.utc))
            self.assertEqual(anchors, [int(datetime(2027,2,d,15,m,tzinfo=timezone.utc).timestamp()*1000)
                                       for d,m in [(8,22),(9,23)]])

    def test_weather_unavailable_and_wmo(self):
        from unittest.mock import patch
        from app.services import sky_conditions as sky
        with patch.object(sky, 'cache') as cache, patch.object(sky.requests, 'get') as get:
            cache.get.return_value=None
            get.side_effect=sky.requests.Timeout()
            self.assertEqual(sky.weather_for('Ankara'), {})
            get.side_effect=None
            for code,kind in [(0,'clear'),(3,'cloud'),(45,'fog'),(61,'rain'),(75,'snow')]:
                get.return_value.json.return_value={'current':{'time':datetime.now().timestamp(),
                                                  'temperature_2m':3.4,'weather_code':code}}
                self.assertEqual(sky.weather_for('Ankara')['kind'],kind)
