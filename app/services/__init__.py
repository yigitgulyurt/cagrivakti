import time
import requests
from datetime import datetime, timedelta
import pytz
from app.extensions import db, cache
from app.models import EzanVakti
from flask import request, session
from .ramadan_service import RamadanService
from .dini_gunler_service import DiniGunlerService

from .locations import (
    ALL_CANONICAL_CITIES, DISTRICT_PARENT, calendar_location, APP_ROOT, CITY_ALIAS_MAPPING, CITY_DISPLAY_NAME_MAPPING,
    COUNTRY_NAME_MAPPING, DEFAULT_CITY, DEFAULT_COUNTRY, DEFAULT_TZ,
    build_city_alias_mapping, find_closest_city, get_country_for_city,
    get_current_date, get_timezone_for_city, levenshtein_distance, normalize_city_name,
)
from .content import get_daily_content, get_guides, get_guide_summaries, get_guide_by_slug


class UserService:
    @staticmethod
    def get_current_user_preferences(db_session=None):
        """Kullanıcının tercih ettiği şehir ve ülkeyi döndürür. (Session > Default)"""
        # Session Kontrolü
        try:
            if 'sehir' in session:
                return {
                    'sehir': session.get('sehir'),
                    'country_code': session.get('country_code', DEFAULT_COUNTRY)
                }
        except RuntimeError:
            pass
        
        # Varsayılan
        return {'sehir': DEFAULT_CITY, 'country_code': DEFAULT_COUNTRY}

    @staticmethod
    def save_user_preferences(sehir, country_code=DEFAULT_COUNTRY, db_session=None):
        try:
            session['sehir'] = sehir
            session['country_code'] = country_code
        except RuntimeError:
            pass

    @staticmethod
    def get_sehirler(country_code=DEFAULT_COUNTRY):
        # Ülkeye göre şehir listesi
        if country_code == 'TR':
            return [
                "Adana", "Adiyaman", "Afyonkarahisar", "Agri", "Aksaray", "Amasya", "Ankara", "Antalya", "Ardahan", "Artvin",
                "Aydin", "Balikesir", "Bartin", "Batman", "Bayburt", "Bilecik", "Bingol", "Bitlis", "Bolu", "Burdur", "Bursa",
                "Canakkale", "Cankiri", "Corum", "Denizli", "Diyarbakir", "Duzce", "Edirne", "Elazig", "Erzincan", "Erzurum",
                "Eskisehir", "Gaziantep", "Giresun", "Gumushane", "Hakkari", "Hatay", "Igdir", "Isparta", "Istanbul", "Izmir",
                "Kahramanmaras", "Karabuk", "Karaman", "Kars", "Kastamonu", "Kayseri", "Kirikkale", "Kirklareli", "Kirsehir",
                "Kilis", "Kocaeli", "Konya", "Kutahya", "Malatya", "Manisa", "Mardin", "Mersin", "Mugla", "Mus", "Nevsehir",
                "Nigde", "Ordu", "Osmaniye", "Rize", "Sakarya", "Samsun", "Sanliurfa", "Siirt", "Sinop", "Sirnak", "Sivas",
                "Tekirdag", "Tokat", "Trabzon", "Tunceli", "Usak", "Van", "Yalova", "Yozgat", "Zonguldak", *DISTRICT_PARENT
            ]
        elif country_code == 'INT':
            return [
                "Washington", "New-York", "Los-Angeles", "Ottawa", "Toronto", "Mexico-City", "Havana",
                "Guatemala-City", "Tegucigalpa", "Managua", "San-Jose", "Panama-City",
                "Kingston", "Santo-Domingo", "Port-au-Prince", "Nassau", "Belmopan", "Saint-Johns",
                "Bridgetown", "Roseau", "Saint-Georges", "Basseterre", "Castries", "Kingstown",
                "Port-of-Spain", "Oranjestad", "Willemstad",
                "Brasilia", "Sao-Paulo", "Rio-de-Janeiro", "Buenos-Aires", "Santiago", "Bogota", "Lima", "Caracas",
                "Quito", "Asuncion", "Montevideo", "La-Paz", "Georgetown", "Paramaribo", "Cayenne",
                "London", "Paris", "Berlin", "Rome", "Madrid", "Amsterdam", "Brussels", "Vienna", "Bern", "Lisbon",
                "Athens", "Dublin", "Luxembourg", "Monaco", "Andorra-la-Vella", "Valletta", "San-Marino", "Vaduz", "Vatican",
                "Stockholm", "Oslo", "Copenhagen", "Helsinki", "Reykjavik",
                "Moscow", "St.-Petersburg", "Kazan", "Kiev", "Warsaw", "Prague", "Budapest", "Bucharest", "Sofia",
                "Belgrade", "Sarajevo", "Skopje", "Tirana", "Pristina", "Zagreb",
                "Ljubljana", "Bratislava", "Chisinau", "Minsk", "Tallinn", "Riga", "Vilnius", "Podgorica",
                "Mecca", "Medina", "Riyadh", "Baku", "Nakhchivan", "Tbilisi", "Yerevan", "Baghdad", "Tehran",
                "Damascus", "Beirut", "Amman", "Jerusalem", "Dubai", "Kuwait", "Doha", "Muscat", "Manama",
                "Sanaa", "Nicosia",
                "Nur-Sultan", "Almaty", "Tashkent", "Ashgabat", "Bishkek", "Dushanbe", "Kabul", "Islamabad",
                "New-Delhi", "Dhaka", "Colombo", "Kathmandu", "Thimphu", "Male",
                "Tokyo", "Seoul", "Beijing", "Hong-Kong", "Ulaanbaatar", "Taipei", "Pyongyang",
                "Jakarta", "Singapore", "Kuala-Lumpur", "Bangkok", "Manila", "Hanoi", "Phnom-Penh", "Vientiane",
                "Naypyidaw", "Bandar-Seri-Begawan", "Dili",
                "Sydney", "Melbourne", "Perth", "Auckland", "Port-Moresby", "Suva", "Honiara", "Port-Vila",
                "Apia", "Nukualofa", "Palikir", "Ngerulmud",
                "Cairo", "Tripoli", "Tunis", "Algiers", "Rabat", "Casablanca", "Khartoum", "Abuja", "Lagos",
                "Dakar", "Accra", "Bamako", "Niamey", "Ouagadougou", "Conakry", "Freetown",
                "Monrovia", "Abidjan", "Lome", "Porto-Novo", "Banjul", "Bissau", "Praia", "Nouakchott",
                "Kinshasa", "Brazzaville", "Libreville", "Yaounde", "N-Djamena", "Bangui",
                "Malabo", "Sao-Tome", "Nairobi", "Addis-Ababa", "Mogadishu", "Djibouti",
                "Asmara", "Kampala", "Dodoma", "Kigali", "Bujumbura", "Juba",
                "Pretoria", "Cape-Town", "Windhoek", "Gaborone", "Harare", "Lusaka",
                "Maputo", "Lilongwe", "Mbabane", "Maseru", "Luanda", "Antananarivo",
                "Port-Louis", "Victoria", "Moroni", "Saint-Denis"
            ]
        elif country_code == 'ALL':
            return UserService.get_sehirler('TR') + UserService.get_sehirler('INT')
        return [DEFAULT_CITY]

class PrayerService:
    _CACHE_TTL = 3600  # Varsayılan 1 saat

    @staticmethod
    def _calculate_dynamic_ttl(tz_str):
        """
        Gece yarısına kadar olan süreyi saniye cinsinden hesaplar.
        En az 3600 saniye (1 saat) döner.
        """
        try:
            tz = pytz.timezone(tz_str)
            now = datetime.now(tz)
            tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            ttl = int((tomorrow - now).total_seconds())
            return max(ttl, 3600)
        except Exception:
            return 3600

    @staticmethod
    def get_vakitler(sehir, country_code=None, tarih_dt=None, db_session=None):
        """
        Merkezi vakit alma servisi. Timezone-aware çalışır.
        Sıralama: Cache -> DB -> API
        """
        sehir = calendar_location(sehir)
        if db_session is None:
            db_session = db.session

        # Eğer country_code verilmemişse veya 'TR' ise ama şehir uluslararası listedeyse düzelt
        if country_code is None or country_code == 'TR':
            detected_country = get_country_for_city(sehir)
            country_code = detected_country
        
        timezone_str = get_timezone_for_city(sehir, country_code)
        tz = pytz.timezone(timezone_str)

        # Eğer tarih verilmemişse o timezone'un "bugün"ünü al
        if tarih_dt is None:
            tarih_dt = datetime.now(tz)
        elif isinstance(tarih_dt, str):
            tarih_dt = datetime.strptime(tarih_dt, "%Y-%m-%d")
        
        # Tarihi timezone-aware yap
        if tarih_dt.tzinfo is None:
            tarih_dt = tz.localize(tarih_dt)
            
        tarih_str = tarih_dt.strftime("%Y-%m-%d")
        
        # 1. Flask-Caching Kontrolü
        cache_key = f"vakitler_{country_code}_{sehir}_{tarih_str}_{timezone_str}"
        cached_data = cache.get(cache_key)
        if cached_data:
            from flask import current_app
            current_app.logger.debug(f"Cache Hit: {cache_key}")
            return cached_data
        
        from flask import current_app
        current_app.logger.debug(f"Cache Miss: {cache_key}")
        
        # 2. DB Kontrolü
        try:
            vakit = db_session.query(EzanVakti).filter_by(
                sehir=sehir, country_code=country_code, tarih=tarih_dt.date()
            ).first()
            if vakit:
                res = {
                    "imsak": vakit.imsak, "gunes": vakit.gunes, "ogle": vakit.ogle,
                    "ikindi": vakit.ikindi, "aksam": vakit.aksam, "yatsi": vakit.yatsi,
                    "timezone": vakit.timezone
                }
                # Cache'e ekle
                cache.set(cache_key, res, timeout=PrayerService._CACHE_TTL)
                return res
        except Exception as e:
            from flask import current_app
            current_app.logger.error(f"DB query error for {sehir}: {e}")
        
        # 3. API Fallback
        if country_code == 'TR':
            diyanet_vakit = PrayerService._get_from_diyanet(sehir, tarih_dt)
            if diyanet_vakit:
                PrayerService._save_to_db(sehir, country_code, timezone_str, tarih_dt.date(), diyanet_vakit, db_session)
                res = {**diyanet_vakit, "timezone": timezone_str}
                # Dinamik TTL hesapla (Gece yarısına kadar)
                dynamic_ttl = PrayerService._calculate_dynamic_ttl(timezone_str)
                cache.set(cache_key, res, timeout=dynamic_ttl)
                return res
        else:
            # Uluslararası şehirler için Aladhan API
            aladhan_vakit = PrayerService._get_from_aladhan(sehir, country_code, tarih_dt)
            if aladhan_vakit:
                PrayerService._save_to_db(sehir, country_code, timezone_str, tarih_dt.date(), aladhan_vakit, db_session)
                res = {**aladhan_vakit, "timezone": timezone_str}
                # Dinamik TTL hesapla (Gece yarısına kadar)
                dynamic_ttl = PrayerService._calculate_dynamic_ttl(timezone_str)
                cache.set(cache_key, res, timeout=dynamic_ttl)
                return res

        # Son çare: Boş veri döndür
        return {
            "imsak": "--:--", "gunes": "--:--", "ogle": "--:--",
            "ikindi": "--:--", "aksam": "--:--", "yatsi": "--:--",
            "timezone": timezone_str
        }

    @staticmethod
    def get_next_vakit(sehir, country_code=DEFAULT_COUNTRY, simdi=None):
        """
        Bir sonraki ezan vaktini ve kalan süreyi hesaplar.
        Gece yarısı ve timezone farklarını gözetir.
        """
        timezone_str = get_timezone_for_city(sehir, country_code)
        tz = pytz.timezone(timezone_str)

        if simdi is None:
            simdi = datetime.now(tz)
        elif simdi.tzinfo is None:
            simdi = tz.localize(simdi)
            
        bugun = simdi.date()
        vakitler = PrayerService.get_vakitler(sehir, country_code, simdi)
        
        yarin = simdi + timedelta(days=1)
        yarin_vakitler = PrayerService.get_vakitler(sehir, country_code, yarin)
        
        vakit_sirasi = ["imsak", "gunes", "ogle", "ikindi", "aksam", "yatsi"]
        
        # Bugünün kalan vakitlerini kontrol et
        for vakit_adi in vakit_sirasi:
            vakit_saati_str = vakitler.get(vakit_adi)
            if not vakit_saati_str or vakit_saati_str in ["null", "--:--"]:
                continue
                
            try:
                # Vakit saatini o günün tarihiyle birleştir ve timezone-aware yap
                vakit_zamani = tz.localize(datetime.strptime(f"{bugun.strftime('%Y-%m-%d')} {vakit_saati_str}", "%Y-%m-%d %H:%M"))
                
                if vakit_zamani > simdi:
                    return {
                        "sonraki_vakit": vakit_adi,
                        "vakit": vakit_saati_str,
                        "kalan_sure": int((vakit_zamani - simdi).total_seconds()),
                        "timezone": timezone_str
                    }
            except ValueError:
                continue
        
        # Eğer bugün bittiyse yarının ilk vaktini (imsak) döndür
        yarin_imsak_str = yarin_vakitler.get("imsak")
        if yarin_imsak_str and yarin_imsak_str not in ["null", "--:--"]:
            try:
                vakit_zamani = tz.localize(datetime.strptime(f"{yarin.strftime('%Y-%m-%d')} {yarin_imsak_str}", "%Y-%m-%d %H:%M"))
                return {
                    "sonraki_vakit": "imsak",
                    "vakit": yarin_imsak_str,
                    "kalan_sure": int((vakit_zamani - simdi).total_seconds()),
                    "timezone": timezone_str
                }
            except ValueError:
                pass
                
        return None

    @staticmethod
    def get_vakitler_range(sehir, country_code, start_date, end_date, db_session=None):
        """
        Belirli bir tarih aralığındaki vakitleri döner.
        """
        sehir = calendar_location(sehir)
        if db_session is None:
            db_session = db.session
            
        try:
            vakitler = db_session.query(
                EzanVakti.tarih, EzanVakti.imsak, EzanVakti.gunes,
                EzanVakti.ogle, EzanVakti.ikindi, EzanVakti.aksam, EzanVakti.yatsi,
            ).filter(
                EzanVakti.sehir == sehir,
                EzanVakti.country_code == country_code,
                EzanVakti.tarih >= start_date,
                EzanVakti.tarih <= end_date
            ).order_by(EzanVakti.tarih).all()
            
            return [{
                "tarih": tarih.isoformat(),
                "imsak": imsak, "gunes": gunes, "ogle": ogle,
                "ikindi": ikindi, "aksam": aksam, "yatsi": yatsi
            } for tarih, imsak, gunes, ogle, ikindi, aksam, yatsi in vakitler]
        except Exception as e:
            from flask import current_app
            current_app.logger.error(f"DB range query error for {sehir}: {e}")
            return []

    @staticmethod
    def _save_to_db(sehir, country_code, timezone_str, tarih_date, vakitler, db_session=None):
        if db_session is None:
            db_session = db.session
            
        try:
            # Mevcut kaydı bul
            existing = db_session.query(EzanVakti).filter_by(
                sehir=sehir, country_code=country_code, tarih=tarih_date
            ).first()

            if existing:
                # Mevcut kaydı güncelle
                existing.timezone = timezone_str
                existing.imsak = vakitler['imsak']
                existing.gunes = vakitler['gunes']
                existing.ogle = vakitler['ogle']
                existing.ikindi = vakitler['ikindi']
                existing.aksam = vakitler['aksam']
                existing.yatsi = vakitler['yatsi']
            else:
                # Yeni kayıt ekle
                yeni_vakit = EzanVakti(
                    sehir=sehir, country_code=country_code, timezone=timezone_str, tarih=tarih_date,
                    imsak=vakitler['imsak'], gunes=vakitler['gunes'],
                    ogle=vakitler['ogle'], ikindi=vakitler['ikindi'],
                    aksam=vakitler['aksam'], yatsi=vakitler['yatsi']
                )
                db_session.add(yeni_vakit)
            db_session.commit()
        except Exception as e:
            db_session.rollback()
            from flask import current_app
            current_app.logger.error(f"DB save error for {sehir}: {e}")

    @staticmethod
    def _get_from_aladhan(sehir, country_code, tarih_dt):
        """Aladhan API'den vakitleri çeker."""
        try:
            tarih_str = tarih_dt.strftime("%d-%m-%Y")
            # Aladhan API URL (Method 13 = Diyanet)
            # Not: Bazı şehirler için ülke kodu zorunludur.
            url = f"https://api.aladhan.com/v1/timingsByCity/{tarih_str}"
            params = {
                "city": sehir,
                "country": country_code,
                "method": 13
            }
            # Debug için log eklenebilir
            # print(f"Aladhan API Request: {url} params: {params}")
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                timings = data.get("data", {}).get("timings", {})
                if timings:
                    return {
                        "imsak": timings.get("Fajr"),
                        "gunes": timings.get("Sunrise"),
                        "ogle": timings.get("Dhuhr"),
                        "ikindi": timings.get("Asr"),
                        "aksam": timings.get("Maghrib"),
                        "yatsi": timings.get("Isha")
                    }
            else:
                from flask import current_app
                current_app.logger.error(f"Aladhan API Error for {sehir}: {response.status_code} - {response.text}")
        except Exception as e:
            from flask import current_app
            current_app.logger.error(f"Aladhan API exception for {sehir}: {e}")
        return None

    @staticmethod
    def _get_from_diyanet(sehir, tarih_dt):
        """Diyanet API simülasyonu."""
        return None
