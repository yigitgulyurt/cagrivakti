"""Diyanet ay başlangıçları. Son kayıt, önceki ayın bitiş sınırıdır.

https://vakithesaplama.diyanet.gov.tr/dinigunler.php?yil=2024
https://vakithesaplama.diyanet.gov.tr/dinigunler.php?yil=2025
https://vakithesaplama.diyanet.gov.tr/dinigunler.php?yil=2026
https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=154
https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=185
"""
from bisect import bisect_right
from datetime import date, timedelta

# 1445 Recep'ten itibaren sıralı aylar
_STARTS = tuple(map(date.fromisoformat, """
2024-01-12 2024-02-11 2024-03-11 2024-04-10 2024-05-09 2024-06-07
2024-07-07 2024-08-05 2024-09-04 2024-10-04 2024-11-03 2024-12-02
2025-01-01 2025-01-31 2025-03-01 2025-03-30 2025-04-29 2025-05-28
2025-06-26 2025-07-26 2025-08-24 2025-09-23 2025-10-23 2025-11-21
2025-12-21 2026-01-20 2026-02-19 2026-03-20 2026-04-18 2026-05-18
2026-06-16 2026-07-15 2026-08-14 2026-09-12 2026-10-12 2026-11-10
2026-12-10 2027-01-09 2027-02-08 2027-03-09 2027-04-08 2027-05-07
2027-06-06 2027-07-05 2027-08-03 2027-09-02 2027-10-01 2027-10-31
2027-11-29 2027-12-29 2028-01-28 2028-02-26 2028-03-27 2028-04-26
2028-05-25 2028-06-24 2028-07-23 2028-08-21 2028-09-20 2028-10-19
2028-11-18 2028-12-17
""".split()))
_FIRST = 1445 * 12 + 6


def lookup_hijri(day):
    index = bisect_right(_STARTS, day) - 1
    if 0 <= index < len(_STARTS) - 1:
        year, month = divmod(_FIRST + index, 12)
        return year, month + 1, (day - _STARTS[index]).days + 1


def lookup_gregorian(year, month, day):
    index = year * 12 + month - 1 - _FIRST
    if 0 <= index < len(_STARTS) - 1:
        if not 1 <= day <= (_STARTS[index + 1] - _STARTS[index]).days:
            raise ValueError("Geçersiz Hicri gün")
        return _STARTS[index] + timedelta(days=day - 1)
