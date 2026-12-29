"""Current model conditions and local sunset anchors for the alaturka clock."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import math
import requests

from app.extensions import cache
from app.models import EzanVakti
from .iftar_map import POINTS
from .locations import CITY_DISPLAY_NAME_MAPPING


def weather_for(city):
    _, zone, lat, lon = POINTS[city]
    key = 'weather:v1:' + city
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        res = requests.get('https://api.open-meteo.com/v1/forecast', params={
            'latitude': round(lat, 3), 'longitude': round(lon, 3),
            'current': 'temperature_2m,weather_code', 'timeformat': 'unixtime'
        }, timeout=(2, 4))
        res.raise_for_status()
        data = res.json()['current']
        temp, code = float(data['temperature_2m']), int(data['weather_code'])
        at = int(data['time'])
        if not math.isfinite(temp) or abs(at - datetime.now().timestamp()) > 3600:
            raise ValueError
        if code in (0, 1):
            kind, label = 'clear', ('Açık' if code == 0 else 'Az bulutlu')
        elif code in (2, 3):
            kind, label = 'cloud', ('Parçalı bulutlu' if code == 2 else 'Bulutlu')
        elif code in (45, 48):
            kind, label = 'fog', 'Sisli'
        elif code in (71, 73, 75, 77, 85, 86):
            kind, label = 'snow', 'Karlı'
        elif code in (95, 96, 99):
            kind, label = 'rain', 'Gök gürültülü'
        elif code in (51,53,55,56,57,61,63,65,66,67,80,81,82):
            kind, label = 'rain', 'Yağmurlu'
        else:
            raise ValueError
        result = dict(kind=kind, label=label, temp=round(temp), at=at,
                      city=CITY_DISPLAY_NAME_MAPPING.get(city,city), zone=zone)
    except (requests.RequestException, ValueError, TypeError, KeyError, OverflowError):
        result = {}
    cache.set(key, result, timeout=900 if result else 120)
    return result


def sunset_anchors(city, now):
    code, zone, *_ = POINTS[city]
    tz = ZoneInfo(zone)
    today = now.astimezone(tz).date()
    rows = EzanVakti.query.filter(
        EzanVakti.sehir==city, EzanVakti.country_code==code,
        EzanVakti.tarih.between(today-timedelta(days=1),today+timedelta(days=1))
    ).order_by(EzanVakti.tarih)
    anchors = []
    for row in rows:
        try:
            wall = datetime.strptime(row.aksam, '%H:%M').time()
        except (TypeError, ValueError):
            continue
        anchors.append(int(datetime.combine(row.tarih, wall, tz).timestamp())*1000)
    return anchors
