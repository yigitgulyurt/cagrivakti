"""Province centres from GeoNames (CC BY 4.0), international locations from the shared catalogue."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from app.models import EzanVakti
from .locations import WORLD_CITIES, CITY_DISPLAY_NAME_MAPPING, COUNTRY_NAME_MAPPING
from .ramadan_service import RamadanService

PROVINCES = json.loads(Path(__file__).with_name('province_coords.json').read_text())
POINTS = {key: ('TR', 'Europe/Istanbul', *coords) for key, coords in PROVINCES.items()}
POINTS.update({key: (v.country, v.zone, v.latitude, v.longitude) for key, v in WORLD_CITIES.items()})


def sunset_rows(now=None):
    now = now or datetime.now(timezone.utc)
    day = now.date()
    rows = EzanVakti.query.with_entities(
        EzanVakti.sehir, EzanVakti.country_code, EzanVakti.tarih, EzanVakti.aksam
    ).filter(EzanVakti.tarih.between(day - timedelta(days=1), day + timedelta(days=1)))
    clocks = {(k, code, date): value for k, code, date, value in rows}
    fasting = {d: bool(RamadanService.fasting_window(d)['day'])
               for d in (day - timedelta(days=1), day, day + timedelta(days=1))}
    result = []
    for key, (code, zone, lat, lon) in POINTS.items():
        local = now.astimezone(ZoneInfo(zone))
        value = clocks.get((key, code, local.date()))
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value or ''):
            continue
        h, m = map(int, value.split(':'))
        at = local.replace(hour=h, minute=m, second=0, microsecond=0)
        result.append(dict(key=key, city=CITY_DISPLAY_NAME_MAPPING.get(key,key),
                           country=COUNTRY_NAME_MAPPING[code], code=code, lat=lat, lon=lon,
                           date=local.strftime('%d.%m'), time=value, at=int(at.timestamp())*1000,
                           ramadan=fasting[local.date()]))
    return sorted(result, key=lambda r: r['at'])
