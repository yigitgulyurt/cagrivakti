"""Şehir ve imsakiye seçim ekranlarının ortak verileri."""
from datetime import datetime, timedelta, timezone

import pytz

from app.extensions import db
from app.models import EzanVakti
from .locations import CITY_DISPLAY_NAME_MAPPING, PROVINCE_CALENDAR, calendar_location, DISTRICTS, ALL_CANONICAL_CITIES, COUNTRY_NAME_MAPPING, get_country_for_city


FEATURED = """Istanbul Ankara Izmir Adana Bursa Gaziantep Konya Kayseri Antalya Diyarbakir
Eskisehir Erzurum Mersin Kocaeli Samsun Sakarya Aydin Balikesir Denizli Hatay Malatya
Manisa Kahramanmaras Mardin Mugla Ordu Tekirdag Trabzon Sanliurfa Van""".split()

REGIONS = {
    "Marmara": "Istanbul Bursa Kocaeli Bilecik Balikesir Canakkale Edirne Kirklareli Tekirdag Yalova Sakarya".split(),
    "Ege": "Izmir Aydin Denizli Mugla Manisa Afyonkarahisar Kutahya Usak".split(),
    "Akdeniz": "Antalya Adana Mersin Hatay Osmaniye Kahramanmaras Isparta Burdur".split(),
    "İç Anadolu": "Ankara Konya Kayseri Eskisehir Sivas Yozgat Aksaray Nevsehir Kirikkale Karaman Kirsehir Nigde Cankiri".split(),
    "Karadeniz": "Trabzon Samsun Rize Ordu Giresun Sinop Amasya Tokat Artvin Gumushane Bayburt Kastamonu Bartin Karabuk Zonguldak Bolu Corum Duzce".split(),
    "Doğu Anadolu": "Erzurum Van Malatya Elazig Bingol Tunceli Erzincan Ardahan Igdir Kars Agri Mus Bitlis Hakkari".split(),
    "Güneydoğu Anadolu": "Diyarbakir Sanliurfa Mardin Batman Siirt Sirnak Adiyaman Gaziantep Kilis".split(),
}

COUNTRIES = {city: get_country_for_city(city) for city in ALL_CANONICAL_CITIES}
INTERNATIONAL = sorted(
    (city for city, code in COUNTRIES.items() if code != "TR"),
    key=lambda city: (COUNTRY_NAME_MAPPING[COUNTRIES[city]], CITY_DISPLAY_NAME_MAPPING[city]),
)


def city_groups():
    return dict(districts=DISTRICTS, featured=FEATURED, regions=REGIONS, international=INTERNATIONAL,
                countries=COUNTRIES, country_names=COUNTRY_NAME_MAPPING)


def card_times(now=None):
    """UTC gününün iki yanındaki yerel günleri ve yarınki imsağı tek sorguda al."""
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    day = now.date()
    rows = db.session.query(
        EzanVakti.sehir, EzanVakti.country_code, EzanVakti.tarih,
        EzanVakti.timezone, EzanVakti.imsak, EzanVakti.aksam, EzanVakti.yatsi,
    ).filter(EzanVakti.tarih.between(day - timedelta(days=1), day + timedelta(days=2)))
    calendar = {(r.sehir, r.country_code, r.tarih): r for r in rows}
    clocks = {}
    cards = {}
    for (city, code, local_day), row in calendar.items():
        if COUNTRIES.get(city) != code or city in cards:
            continue
        if row.timezone not in clocks:
            try:
                clocks[row.timezone] = now.astimezone(pytz.timezone(row.timezone))
            except pytz.UnknownTimeZoneError:
                clocks[row.timezone] = None
        local = clocks[row.timezone]
        if not local or local.date() != local_day or not row.imsak or not row.aksam:
            continue
        tomorrow = calendar.get((city, code, local_day + timedelta(days=1)))
        use_next = bool(row.yatsi and local.strftime("%H:%M") >= row.yatsi
                        and tomorrow and tomorrow.imsak and tomorrow.imsak != "--:--")
        cards[city] = (tomorrow.imsak if use_next else row.imsak, row.aksam, use_next)
    for district in PROVINCE_CALENDAR:
        province = calendar_location(district)
        if province in cards:
            cards[district] = cards[province]
    return cards
