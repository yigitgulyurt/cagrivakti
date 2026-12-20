from datetime import datetime, date, timedelta
import pytz
from app.extensions import cache
from .content import select_content
from .hijri_calendar import lookup_gregorian, lookup_hijri

class RamadanService:
    # Otomatik hesaplama için yardımcı metodlar
    @staticmethod
    def _int_part(float_num):
        """Python'un int() fonksiyonu 0'a doğru yuvarlar, bu algoritma için yeterlidir."""
        return int(float_num)

    @staticmethod
    def gregorian_to_hijri(date_obj):
        """
        Gregoryen tarihi Hicri tarihe çevirir.
        Tabular Islamic Calendar (Kuwaiti Algorithm) kullanılır.
        """
        if isinstance(date_obj, datetime):
            date_obj = date_obj.date()
        official = lookup_hijri(date_obj)
        if official:
            return official
        y = date_obj.year
        m = date_obj.month
        d = date_obj.day

        if m < 3:
            y -= 1
            m += 12

        a = RamadanService._int_part(y / 100.0)
        b = 2 - a + RamadanService._int_part(a / 4.0)

        if y < 1583: b = 0
        if y == 1582:
            if m > 10: b = -10
            if m == 10:
                b = 0
                if d > 4: b = -10

        jd = RamadanService._int_part(365.25 * (y + 4716)) + \
             RamadanService._int_part(30.6001 * (m + 1)) + \
             d + b - 1524

        z = jd - 1948440 + 10632
        n = RamadanService._int_part((z - 1) / 10631.0)
        z = z - 10631 * n + 354
        j = (RamadanService._int_part((10985 - z) / 5316.0)) * (RamadanService._int_part((50 * z) / 17719.0)) + \
            (RamadanService._int_part(z / 5670.0)) * (RamadanService._int_part((43 * z) / 15238.0))
        z = z - (RamadanService._int_part((30 - j) / 15.0)) * (RamadanService._int_part((17719 * j) / 50.0)) - \
            (RamadanService._int_part(j / 16.0)) * (RamadanService._int_part((15238 * j) / 43.0)) + 29
        
        m = RamadanService._int_part((24 * z) / 709.0)
        d = z - RamadanService._int_part((709 * m) / 24.0)
        y = 30 * n + j - 30

        return y, m, d

    @staticmethod
    def hijri_to_gregorian(year, month, day):
        """
        Hicri tarihi Gregoryen tarihe çevirir.
        """
        official = lookup_gregorian(year, month, day)
        if official:
            return official
        jd = RamadanService._int_part((11 * year + 3) / 30.0) + \
             354 * year + \
             30 * month - \
             RamadanService._int_part((month - 1) / 2.0) + \
             day + 1948440 - 385

        if jd > 2299160:
            l = jd + 68569
            n = RamadanService._int_part((4 * l) / 146097.0)
            l = l - RamadanService._int_part((146097 * n + 3) / 4.0)
            i = RamadanService._int_part((4000 * (l + 1)) / 1461001.0)
            l = l - RamadanService._int_part((1461 * i) / 4.0) + 31
            j = RamadanService._int_part((80 * l) / 2447.0)
            d = l - RamadanService._int_part((2447 * j) / 80.0)
            l = RamadanService._int_part(j / 11.0)
            m = j + 2 - 12 * l
            y = 100 * (n - 49) + i + l
        else:
            j = jd + 1402
            k = RamadanService._int_part((j - 1) / 1461.0)
            l = j - 1461 * k
            n = RamadanService._int_part((l - 1) / 365.0) - RamadanService._int_part(l / 1461.0)
            i = l - 365 * n + 30
            j = RamadanService._int_part((80 * i) / 2447.0)
            d = i - RamadanService._int_part((2447 * j) / 80.0)
            i = RamadanService._int_part(j / 11.0)
            m = j + 2 - 12 * i
            y = 4 * k + n + i - 4716

        return date(y, m, d)

    @classmethod
    def ramadan_range(cls, hijri_year):
        start = cls.hijri_to_gregorian(hijri_year, 9, 1)
        end = cls.hijri_to_gregorian(hijri_year, 10, 1) - timedelta(days=1)
        return start, end

    @classmethod
    def ramadan_for_year(cls, year):
        hijri_year, month, day = cls.gregorian_to_hijri(date(year, 1, 1))
        return cls.ramadan_range(hijri_year + int(month > 9 or (month == 9 and day > 1)))

    @classmethod
    def fasting_window(cls, today):
        year, month, day = cls.gregorian_to_hijri(today)
        tomorrow = cls.gregorian_to_hijri(today + timedelta(days=1))
        total = 0
        if month == 9:
            start, end = cls.ramadan_range(year)
            total = (end - start).days + 1
        return {"day": day if month == 9 else 0, "tomorrow": tomorrow[1] == 9, "total": total}

    @classmethod
    def get_ramadan_info(cls, current_date=None):
        if current_date is None:
            # Türkiye saatine göre bugün
            tz = pytz.timezone('Europe/Istanbul')
            current_date = datetime.now(tz).date()
        
        # Cache anahtarı: ramadan_info_YYYY-MM-DD
        cache_key = f"ramadan_info_v2_{current_date.strftime('%Y-%m-%d')}"
        cached_info = cache.get(cache_key)
        if cached_info:
            return cached_info

        # Otomatik Hesaplama
        h_year, h_month, h_day = cls.gregorian_to_hijri(current_date)

        if h_month == 9:
            start_date, end_date = cls.ramadan_range(h_year)
            res = {
                "is_ramadan": True,
                "status": "active",
                "current_day": h_day,
                "total_days": (end_date - start_date).days + 1,
                "is_laylat_al_qadr_day": h_day == 26,
                "is_laylat_al_qadr_next_day": h_day == 27,
                "days_remaining": (end_date - current_date).days,
                "end_date": end_date,
                "ramadan_content": cls.get_ramadan_content(h_day, current_date),
            }
        else:
            start_date, _ = cls.ramadan_range(h_year + int(h_month > 9))
            days_left = (start_date - current_date).days
            if h_month > 9:
                res = {
                    "is_ramadan": False,
                    "status": "finished",
                    "next_ramadan_date": start_date, # Ekstra bilgi
                    "days_to_next": days_left
                }
            else:
                res = {
                    "is_ramadan": False,
                    "status": "upcoming",
                    "days_to_start": days_left,
                    "start_date": start_date
                }

        cache.set(cache_key, res, timeout=3600)
        return res

    @classmethod
    def get_ramadan_content(cls, day_number, current_date=None):
        """Ramazan gününe özel içerik döndürür (Rastgele ve Tekrarsız)."""
        from app.extensions import db
        try:
            today = current_date or datetime.now(pytz.timezone("Europe/Istanbul")).date()
            content = select_content("ramadan", today)
            if content:
                return content.text
        except Exception as e:
            db.session.rollback()
            print(f"Ramadan content error: {e}")

        # Fallback
        return "Oruç, sadece aç kalmak değil, ruhu terbiye etmektir."
