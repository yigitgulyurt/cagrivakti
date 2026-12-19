from datetime import datetime, date, timedelta
import pytz
from app.extensions import cache
from app.services.ramadan_service import RamadanService


class DiniGunlerService:
    """Dini günleri ve kandilleri yöneten servis."""
    
    @classmethod
    def get_dini_gunler(cls, current_date=None):
        if current_date is None:
            tz = pytz.timezone('Europe/Istanbul')
            current_date = datetime.now(tz).date()

        cache_key = f"dini_gunler_v2_{current_date.strftime('%Y-%m-%d')}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        h_year, h_month, h_day = RamadanService.gregorian_to_hijri(current_date)

        # Kandiller için akşamın başladığı takvim günü kullanılır.
        events = [
            ("Aşure Günü", 1, 10, "kandil", None),
            ("Mevlid Kandili", 3, 11, "kandil", None),
            ("Regaip Kandili", 7, 1, "kandil", None),
            ("Miraç Kandili", 7, 26, "kandil", None),
            ("Berat Kandili", 8, 14, "kandil", None),
            ("Kadir Gecesi", 9, 26, "kandil", None),
            ("Hicri Yılbaşı", 1, 1, "ozel", None),
            ("Üç Ayların Başlangıcı", 7, 1, "ozel", None),
            ("Ramazan Başlangıcı", 9, 1, "ozel", None),
            ("Arefe (Kurban)", 12, 9, "ozel", None),
            ("Ramazan Bayramı", 10, 1, "bayram", 3),
            ("Kurban Bayramı", 12, 10, "bayram", 4),
        ]
        gunler = []
        for name, month, day, kind, duration in events:
            for year in (h_year, h_year + 1):
                event = RamadanService.hijri_to_gregorian(year, month, day)
                if name == "Regaip Kandili":
                    event += timedelta(days=(3 - event.weekday()) % 7)
                if event >= current_date:
                    item = {"ad": name, "tarih": event, "tur": kind,
                            "kalan_gun": (event - current_date).days}
                    if duration:
                        item["gun_sayisi"] = duration
                    gunler.append(item)
                    break

        gunler_sirali = sorted(gunler, key=lambda x: x["tarih"])
        cache.set(cache_key, gunler_sirali, timeout=3600)
        return gunler_sirali
    
    @classmethod
    def format_turkish_date(cls, dt):
        """Tarihi Türkçe formatta döndürür."""
        TURKISH_MONTHS = [
            '', 'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran',
            'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'
        ]
        TURKISH_DAYS = [
            'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'
        ]
        day = dt.day
        month = TURKISH_MONTHS[dt.month]
        year = dt.year
        weekday = TURKISH_DAYS[dt.weekday()]
        return f"{day} {month} {year} {weekday}"

