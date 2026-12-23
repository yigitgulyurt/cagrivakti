"""Şehrin yerel gününe göre indirilebilir Ramazan takvimi."""
import re
from datetime import date, timedelta
from .ramadan_service import RamadanService

TIMES = ('imsak', 'gunes', 'ogle', 'ikindi', 'aksam', 'yatsi')
MONTHS = 'Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık'.split()
DAYS = 'Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar'.split()


def download_period(today):
    # Aralıkta başlayan veya yılbaşını aşan Ramazanı da kapsa.
    year, month, _ = RamadanService.gregorian_to_hijri(today)
    start, end = RamadanService.ramadan_range(year + int(month > 9))
    opening = date(start.year if start.month == 12 else start.year - 1, 12, 1)
    if opening <= today <= end:
        return start, end


def complete_schedule(rows, start, end):
    return len(rows) == (end - start).days + 1 and all(
        row.get('tarih') == (start + timedelta(days=i)).isoformat()
        and all(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', row.get(k) or '') for k in TIMES)
        for i, row in enumerate(rows)
    )


def date_label(day):
    return f'{day.day} {MONTHS[day.month - 1]}'
